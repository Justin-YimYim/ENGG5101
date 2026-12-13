"""Two-core shared-LLC gem5 SE runner for multi-programmed SPEC CPU2017 mixes.

Supports eight LLC replacement policies:
  lru, bip, srrip, ship-pc, lru-stream, srrip-stream, bip-stream, ship-pc-stream
plus optional --hit-feedback, --ignore-clean-evict, and --disable-stream flags.

Synchronization protocol (standard multi-programmed ROI methodology):
  1. Fast-forward both cores on X86AtomicSimpleCPU until core 0 reaches
     --fast-forward instructions (both cores advance in lockstep in atomic mode).
  2. Switch both cores to X86O3CPU and warm up until BOTH cores have executed
     at least --warmup-insts instructions, then reset stats.
  3. Run detailed ROI until BOTH cores have executed at least --max-insts
     instructions (faster core keeps executing to maintain realistic shared-LLC
     interference until the slower core completes its ROI quota), then dump stats.
"""

import argparse
import json
from pathlib import Path
import shlex
import sys

import m5
from m5.objects import (
    AddrRange, BIPRP, Cache, DDR3_1600_8x8, L2XBar, LRURP, MemCtrl,
    Process, Root, RRIPRP, SEWorkload, SHiPPCRP, SrcClockDomain, System,
    SystemXBar, VoltageDomain, X86AtomicSimpleCPU, X86O3CPU,
)
from m5.params import NULL

ALL_POLICIES = (
    "lru", "bip", "srrip", "ship-pc", "lru-stream", "srrip-stream",
    "bip-stream", "ship-pc-stream",
)


def non_negative_int(value):
    n = int(value)
    if n < 0:
        raise argparse.ArgumentTypeError("value must be >= 0")
    return n


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--mix-name", required=True, help="workload mix label")
parser.add_argument("--policy", default="srrip", choices=ALL_POLICIES)
parser.add_argument("--bin0", type=Path, required=True, help="Core 0 binary")
parser.add_argument("--args0", default="", help="Core 0 args (shell-quoted string)")
parser.add_argument("--cwd0", type=Path, required=True, help="Core 0 working dir")
parser.add_argument("--bin1", type=Path, required=True, help="Core 1 binary")
parser.add_argument("--args1", default="", help="Core 1 args (shell-quoted string)")
parser.add_argument("--cwd1", type=Path, required=True, help="Core 1 working dir")
parser.add_argument("--mem-size", default="4GiB", help="DRAM size (default: 4GiB)")
parser.add_argument("--llc-size", default="256KiB", help="shared LLC capacity")
parser.add_argument("--llc-assoc", type=int, default=8, help="shared LLC associativity")
parser.add_argument("--llc-mshrs", type=int, default=32, help="shared LLC MSHRs")
parser.add_argument("--seed", type=int, default=1, help="global RNG seed")
parser.add_argument("--fast-forward", type=non_negative_int, default=150_000_000)
parser.add_argument("--warmup-insts", type=non_negative_int, default=5_000_000)
parser.add_argument("--max-insts", type=non_negative_int, default=20_000_000)
parser.add_argument("--stream-entries", type=int, default=256)
parser.add_argument("--stream-confidence", type=int, default=2)
parser.add_argument("--hit-feedback", action="store_true")
parser.add_argument("--ignore-clean-evict", action="store_true")
parser.add_argument("--disable-stream", action="store_true")
parser.add_argument("--work-begin-roi", action="store_true")
parser.add_argument("--max-ticks", type=non_negative_int, default=m5.MaxTick)
args = parser.parse_args()

if args.work_begin_roi and (args.fast_forward != 0 or
        not any(a == "--fast-forward" or a.startswith("--fast-forward=") for a in sys.argv) or
        args.warmup_insts <= 0 or args.max_insts <= 0 or args.max_ticks <= 0):
    parser.error("--work-begin-roi requires explicit --fast-forward 0 and positive warmup/ROI/tick quotas")

if args.policy in ("bip-stream", "ship-pc-stream") and (
        args.hit_feedback or args.ignore_clean_evict):
    parser.error(f"{args.policy} supports baseline fill guidance only; "
                 "--hit-feedback and --ignore-clean-evict are unsupported")

if args.disable_stream and not args.policy.endswith("-stream"):
    parser.error("--disable-stream requires a *-stream policy")

bin0 = args.bin0.expanduser().resolve()
bin1 = args.bin1.expanduser().resolve()
cwd0 = args.cwd0.expanduser().resolve()
cwd1 = args.cwd1.expanduser().resolve()
for p, label in ((bin0, "bin0"), (bin1, "bin1")):
    if not p.is_file():
        parser.error(f"{label} not found: {p}")
for p, label in ((cwd0, "cwd0"), (cwd1, "cwd1")):
    if not p.is_dir():
        parser.error(f"{label} not found: {p}")

if args.policy == "lru":
    llc_policy = LRURP()
elif args.policy == "bip":
    llc_policy = BIPRP()
elif args.policy == "srrip":
    llc_policy = RRIPRP(num_bits=2, hit_priority=True)
elif args.policy == "ship-pc":
    llc_policy = SHiPPCRP()
else:
    if args.policy == "lru-stream":
        from m5.objects import StreamLRURP
        policy_class = StreamLRURP
    elif args.policy == "srrip-stream":
        from m5.objects import StreamSRRIPRP
        policy_class = StreamSRRIPRP
    elif args.policy == "bip-stream":
        from m5.objects import StreamBIPRP
        policy_class = StreamBIPRP
    else:
        from m5.objects import StreamSHiPPCRP
        policy_class = StreamSHiPPCRP
    policy_options = dict(
        stream_block_bytes=64,
        stream_entries=args.stream_entries,
        stream_confidence=args.stream_confidence,
        stream_enabled=not args.disable_stream,
    )
    if args.policy in ("lru-stream", "srrip-stream"):
        policy_options.update(
            stream_hit_feedback=args.hit_feedback,
            stream_ignore_clean_evict=args.ignore_clean_evict,
        )
    llc_policy = policy_class(**policy_options)

use_ff = args.fast_forward > 0 or args.work_begin_roi

system = System()
if args.work_begin_roi:
    system.exit_on_work_items = True
system.clk_domain = SrcClockDomain(clock="2GHz", voltage_domain=VoltageDomain())
system.mem_mode = "atomic" if use_ff else "timing"
system.mem_ranges = [AddrRange(args.mem_size)]
system.cache_line_size = 64

system.l2bus = L2XBar()
system.membus = SystemXBar()

system.cpu = [
    X86AtomicSimpleCPU(cpu_id=i) if use_ff else X86O3CPU(cpu_id=i)
    for i in range(2)
]

for cpu in system.cpu:
    cpu.icache = Cache(
        size="32KiB", assoc=8, tag_latency=2, data_latency=2, response_latency=2,
        mshrs=4, tgts_per_mshr=20, replacement_policy=LRURP(), prefetcher=NULL,
    )
    cpu.dcache = Cache(
        size="32KiB", assoc=8, tag_latency=2, data_latency=2, response_latency=2,
        mshrs=4, tgts_per_mshr=20, replacement_policy=LRURP(), prefetcher=NULL,
    )
    cpu.icache_port = cpu.icache.cpu_side
    cpu.dcache_port = cpu.dcache.cpu_side
    cpu.icache.mem_side = system.l2bus.cpu_side_ports
    cpu.dcache.mem_side = system.l2bus.cpu_side_ports
    cpu.mmu.connectWalkerPorts(system.l2bus.cpu_side_ports,
                               system.l2bus.cpu_side_ports)
    cpu.createInterruptController()
    cpu.interrupts[0].pio = system.membus.mem_side_ports
    cpu.interrupts[0].int_requestor = system.membus.cpu_side_ports
    cpu.interrupts[0].int_responder = system.membus.mem_side_ports

system.llc = Cache(
    size=args.llc_size,
    assoc=args.llc_assoc,
    tag_latency=20,
    data_latency=20,
    response_latency=20,
    mshrs=args.llc_mshrs,
    tgts_per_mshr=20,
    replacement_policy=llc_policy,
    prefetcher=NULL,
)
system.llc.cpu_side = system.l2bus.mem_side_ports
system.llc.mem_side = system.membus.cpu_side_ports

system.system_port = system.membus.cpu_side_ports
system.mem_ctrl = MemCtrl()
system.mem_ctrl.dram = DDR3_1600_8x8()
system.mem_ctrl.dram.range = system.mem_ranges[0]
system.mem_ctrl.port = system.membus.mem_side_ports

system.workload = SEWorkload.init_compatible(str(bin0))

procs = []
for idx, (b, a, c) in enumerate(((bin0, args.args0, cwd0), (bin1, args.args1, cwd1))):
    proc = Process(pid=100 + idx)
    proc.executable = str(b)
    proc.cmd = [str(b), *shlex.split(a)]
    proc.cwd = str(c)
    procs.append(proc)
    system.cpu[idx].workload = proc
    system.cpu[idx].createThreads()

if use_ff:
    if not args.work_begin_roi:
        system.cpu[0].max_insts_any_thread = args.fast_forward
    system.switch_cpu = [
        X86O3CPU(switched_out=True, cpu_id=i) for i in range(2)
    ]
    for i in range(2):
        system.switch_cpu[i].workload = procs[i]
        system.switch_cpu[i].clk_domain = system.clk_domain
        system.switch_cpu[i].createThreads()

root = Root(full_system=False, system=system)

print(
    f"mix={args.mix_name} policy={args.policy} llc={args.llc_size}/{args.llc_assoc}w "
    f"hf={args.hit_feedback} ice={args.ignore_clean_evict} "
    f"ff={args.fast_forward} warmup={args.warmup_insts} roi={args.max_insts}",
    flush=True,
)
print(f"  core0: {shlex.join(procs[0].cmd)} (cwd={cwd0})", flush=True)
print(f"  core1: {shlex.join(procs[1].cmd)} (cwd={cwd1})", flush=True)

m5.instantiate()
if args.seed is not None:
    m5.core.seedRandom(args.seed)

active_cpus = system.cpu

if args.work_begin_roi:
    def work_log(event, **fields):
        print("[WORK_ROI] " + json.dumps(dict(event=event, tick=int(m5.curTick()),
              counts=[int(cpu.totalInsts()) for cpu in active_cpus], counter="totalInsts", **fields)), flush=True)

    ready = set()
    while len(ready) < 2:
        ev = m5.simulate(args.max_ticks)
        workid = int(ev.getCode())
        work_log("gate", cause=ev.getCause(), workid=workid)
        if ev.getCause() != "workbegin" or workid not in (0, 1) or workid in ready:
            raise RuntimeError("INCOMPLETE: unexpected/duplicate event before both-ready gate")
        ready.add(workid)
    # The first core remains active while waiting; this is not a guest barrier.
    work_log("both_ready")
    m5.switchCpus(system, list(zip(system.cpu, system.switch_cpu)))
    active_cpus = system.switch_cpu
    work_log("switch")
    for tag, quota in (("warmup", args.warmup_insts), ("roi", args.max_insts)):
        done = set()
        for i, cpu in enumerate(active_cpus):
            cpu.scheduleInstStop(0, quota, f"{tag}_c{i}")
        while len(done) < 2:
            ev = m5.simulate(args.max_ticks)
            cause = ev.getCause()
            work_log(tag, cause=cause, workid=int(ev.getCode()))
            if cause not in (f"{tag}_c0", f"{tag}_c1") or cause in done:
                raise RuntimeError("INCOMPLETE: unexpected/duplicate event during " + tag)
            done.add(cause)
        if tag == "warmup":
            m5.stats.reset()
            work_log("reset")
    m5.stats.dump()
    work_log("done")
    raise SystemExit(0)

if use_ff:
    print(f"[Phase 1] Atomic fast-forward {args.fast_forward} insts...", flush=True)
    ev = m5.simulate()
    print(f"[Phase 1] Stopped at tick {m5.curTick()}: {ev.getCause()}", flush=True)
    if ev.getCause() == "exiting with last active thread context":
        raise SystemExit(ev.getCode() or 1)
    m5.switchCpus(system, [(system.cpu[0], system.switch_cpu[0]),
                           (system.cpu[1], system.switch_cpu[1])])
    active_cpus = system.switch_cpu
    print(f"[Switch] Switched both cores to X86O3CPU at tick {m5.curTick()}", flush=True)


def run_until_both(target_insts, tag):
    done = set()
    active_cpus[0].scheduleInstStop(0, target_insts, f"{tag}_c0")
    active_cpus[1].scheduleInstStop(0, target_insts, f"{tag}_c1")
    while len(done) < 2:
        ev = m5.simulate()
        cause = ev.getCause()
        print(f"[{tag}] tick={m5.curTick()} cause={cause}", flush=True)
        if cause in (f"{tag}_c0", f"{tag}_c1"):
            done.add(cause)
        elif cause == "exiting with last active thread context":
            print(f"INCOMPLETE: workload exited during {tag}", flush=True)
            raise SystemExit(ev.getCode() or 1)
        else:
            print(f"INCOMPLETE: unexpected stop during {tag}: {cause}", flush=True)
            raise SystemExit(ev.getCode() or 1)


if args.warmup_insts > 0:
    print(f"[Phase 2] O3 warmup {args.warmup_insts} insts/core...", flush=True)
    run_until_both(args.warmup_insts, "warmup")
    m5.stats.reset()
    print(f"[ROI] Stats reset at tick {m5.curTick()}", flush=True)
elif use_ff:
    m5.stats.reset()
    print(f"[ROI] Stats reset at tick {m5.curTick()}", flush=True)

if args.max_insts > 0:
    print(f"[Phase 3] O3 detailed ROI >= {args.max_insts} insts/core...", flush=True)
    run_until_both(args.max_insts, "roi")
    m5.stats.dump()
    print(f"[DONE] Dumped ROI stats at tick {m5.curTick()}", flush=True)
    raise SystemExit(0)
