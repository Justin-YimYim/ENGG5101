"""單核心 gem5 SE：比較 microbenchmark 與 SPEC 等應用在多種 LLC 替換策略下的表現。

支援策略：lru, bip, srrip, ship-pc, lru-stream, srrip-stream, bip-stream, ship-pc-stream。
支援模式：
  1. Whole-program 或內建 GEM5_ROI（預設：--fast-forward 0 --warmup-insts 0 --max-insts 0）。
  2. Fast-forward (X86AtomicSimpleCPU) + Warmup (X86O3CPU) + 固定指令數 ROI 視窗，
     適用於 SPEC CPU2017 等大型應用程式。

WSL 範例（--outdir 是 gem5 全域選項，必須放在設定檔之前）：
  .work/gem5/build/X86/gem5.opt --outdir=m5out/mixed-srrip-stream \
    run_gem5.py --benchmark mixed --policy srrip-stream --binary .work/bin-roi/mixed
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


def positive_ticks(value):
    ticks = int(value)
    if not 0 < ticks <= m5.MaxTick:
        raise argparse.ArgumentTypeError(f"ticks must be in 1..{m5.MaxTick}")
    return ticks


def non_negative_int(value):
    n = int(value)
    if n < 0:
        raise argparse.ArgumentTypeError("value must be >= 0")
    return n


ALL_POLICIES = (
    "lru", "bip", "srrip", "ship-pc", "lru-stream", "srrip-stream",
    "bip-stream", "ship-pc-stream",
)

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--benchmark", required=True,
                    help="workload label (e.g. stream, mixed, phase, 519.lbm_r)")
parser.add_argument("--policy", default="srrip", choices=ALL_POLICIES)
parser.add_argument("--binary", type=Path, help="override the compiled benchmark path")
parser.add_argument("--args", nargs=argparse.REMAINDER, default=[], help="arguments passed to the workload (must be last)")
parser.add_argument("--cwd", type=Path, help="working directory for the simulated process")
parser.add_argument("--stdin", type=Path, help="redirect file to simulated process stdin")
parser.add_argument("--stdout", type=Path, help="redirect simulated process stdout to file")
parser.add_argument("--mem-size", default="512MiB",
                    help="DRAM address range (default: 512MiB; use 2GiB+ for SPEC2017)")
parser.add_argument("--seed", type=int, default=None,
                    help="explicit global RNG seed (gem5 default is 5489 if omitted)")
parser.add_argument("--fast-forward", type=non_negative_int, default=0,
                    help="instructions to fast-forward with X86AtomicSimpleCPU before switching to O3")
parser.add_argument("--warmup-insts", type=non_negative_int, default=0,
                    help="O3 instructions to warm up caches/predictors before resetting stats")
parser.add_argument("--max-insts", type=non_negative_int, default=0,
                    help="detailed O3 instructions to simulate in ROI (0 = run to completion)")
parser.add_argument("--llc-size", default="256KiB",
                    help="unified LLC capacity (default: 256KiB)")
parser.add_argument("--llc-mshrs", type=int, default=16)
parser.add_argument("--work-begin-roi", action="store_true")
parser.add_argument("--stream-entries", type=int, default=256,
                    help="detector table entries for *-stream policies (default: 256)")
parser.add_argument("--stream-confidence", type=int, default=2,
                    help="stream confidence threshold in 1..3 (default: 2)")
parser.add_argument("--hit-feedback", action="store_true",
                    help="enable 4-bit hit-feedback reuse veto for *-stream policies")
parser.add_argument("--ignore-clean-evict", action="store_true",
                    help="do not promote LLC blocks on CleanEvict hits for *-stream policies")
parser.add_argument("--disable-stream", action="store_true",
                    help="disable stream insertion for an augmented policy")
parser.add_argument("--max-ticks", type=positive_ticks, default=m5.MaxTick)
args = parser.parse_args()

if args.work_begin_roi and (args.fast_forward != 0 or
        not any(a == "--fast-forward" or a.startswith("--fast-forward=") for a in sys.argv) or
        args.warmup_insts <= 0 or args.max_insts <= 0):
    parser.error("--work-begin-roi requires explicit --fast-forward 0 and positive warmup/ROI quotas")

if args.policy in ("bip-stream", "ship-pc-stream") and (
        args.hit_feedback or args.ignore_clean_evict):
    parser.error(f"{args.policy} supports baseline fill guidance only; "
                 "--hit-feedback and --ignore-clean-evict are unsupported")

if args.disable_stream and not args.policy.endswith("-stream"):
    parser.error("--disable-stream requires a *-stream policy")

binary = args.binary or Path(__file__).resolve().parent / "microbenchmarks" / args.benchmark
binary = binary.expanduser().resolve()
if not binary.is_file():
    parser.error(f"benchmark binary not found: {binary}; compile the Linux x86 ELF first")

if args.policy == "lru":
    llc_policy = LRURP()
elif args.policy == "bip":
    llc_policy = BIPRP()
elif args.policy == "srrip":
    llc_policy = RRIPRP(num_bits=2, hit_priority=True)
elif args.policy == "ship-pc":
    llc_policy = SHiPPCRP()
else:
    # Import only the selected registered SimObject; baselines need no custom build.
    try:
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
    except ImportError as error:
        parser.error(
            f"{args.policy} is unavailable: register stream-policies/"
            "StreamPolicies.py and its C++ sources in gem5's build, rebuild "
            f"build/X86/gem5.opt, then retry ({error})"
        )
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
system.cpu = X86AtomicSimpleCPU(cpu_id=0) if use_ff else X86O3CPU(cpu_id=0)
system.l2bus = L2XBar()
system.membus = SystemXBar()

# Each L1 retains LRU; only the unified LLC's replacement policy varies.
system.cpu.icache = Cache(
    size="32KiB", assoc=8, tag_latency=2, data_latency=2, response_latency=2,
    mshrs=4, tgts_per_mshr=20, replacement_policy=LRURP(), prefetcher=NULL,
)
system.cpu.dcache = Cache(
    size="32KiB", assoc=8, tag_latency=2, data_latency=2, response_latency=2,
    mshrs=4, tgts_per_mshr=20, replacement_policy=LRURP(), prefetcher=NULL,
)
system.llc = Cache(
    size=args.llc_size, assoc=8, tag_latency=20, data_latency=20, response_latency=20,
    mshrs=args.llc_mshrs, tgts_per_mshr=20, replacement_policy=llc_policy, prefetcher=NULL,
)
system.cpu.icache_port = system.cpu.icache.cpu_side
system.cpu.dcache_port = system.cpu.dcache.cpu_side
system.cpu.icache.mem_side = system.l2bus.cpu_side_ports
system.cpu.dcache.mem_side = system.l2bus.cpu_side_ports
system.cpu.mmu.connectWalkerPorts(system.l2bus.cpu_side_ports,
                                  system.l2bus.cpu_side_ports)
system.l2bus.mem_side_ports = system.llc.cpu_side
system.llc.mem_side = system.membus.cpu_side_ports
system.system_port = system.membus.cpu_side_ports

system.cpu.createInterruptController()
system.cpu.interrupts[0].pio = system.membus.mem_side_ports
system.cpu.interrupts[0].int_requestor = system.membus.cpu_side_ports
system.cpu.interrupts[0].int_responder = system.membus.mem_side_ports

system.mem_ctrl = MemCtrl()
system.mem_ctrl.dram = DDR3_1600_8x8()
system.mem_ctrl.dram.range = system.mem_ranges[0]
system.mem_ctrl.port = system.membus.mem_side_ports

system.workload = SEWorkload.init_compatible(str(binary))
process = Process(pid=100) if args.work_begin_roi else Process()
process.executable = str(binary)
process.cmd = [str(binary), *args.args]
if args.cwd is not None:
    cwd = args.cwd.expanduser().resolve()
    if not cwd.is_dir():
        parser.error(f"working directory not found: {cwd}")
    process.cwd = str(cwd)
if args.stdin is not None:
    stdin_path = args.stdin.expanduser().resolve()
    if not stdin_path.is_file():
        parser.error(f"stdin file not found: {stdin_path}")
    process.input = str(stdin_path)
if args.stdout is not None:
    process.output = str(args.stdout.expanduser().resolve())

system.cpu.workload = process
system.cpu.createThreads()

if use_ff:
    if not args.work_begin_roi:
        system.cpu.max_insts_any_thread = args.fast_forward
    system.switch_cpu = X86O3CPU(switched_out=True, cpu_id=0)
    system.switch_cpu.workload = process
    system.switch_cpu.clk_domain = system.clk_domain
    system.switch_cpu.createThreads()

root = Root(full_system=False, system=system)

print(
    f"benchmark={args.benchmark} policy={args.policy} "
    f"disable_stream={args.disable_stream} mem_size={args.mem_size} "
    f"seed={args.seed if args.seed is not None else 'default(5489)'} "
    f"ff={args.fast_forward} warmup={args.warmup_insts} max_insts={args.max_insts}",
    flush=True,
)
print(f"command: {shlex.join(process.cmd)}", flush=True)

m5.instantiate()
if args.seed is not None:
    m5.core.seedRandom(args.seed)

active_cpu = system.cpu

if args.work_begin_roi:
    # Both runners deliberately use the same strict protocol. No guest stats ops.
    def work_log(event, **fields):
        print("[WORK_ROI] " + json.dumps(dict(event=event, tick=int(m5.curTick()),
              counts=[int(active_cpu.totalInsts())], counter="totalInsts", **fields)), flush=True)

    ev = m5.simulate(args.max_ticks)
    work_log("gate", cause=ev.getCause(), workid=int(ev.getCode()))
    if ev.getCause() != "workbegin" or ev.getCode() != 0:
        raise RuntimeError("INCOMPLETE: expected own workbegin before gate")
    work_log("both_ready")
    m5.switchCpus(system, [(system.cpu, system.switch_cpu)])
    active_cpu = system.switch_cpu
    work_log("switch")
    for tag, quota in (("warmup", args.warmup_insts), ("roi", args.max_insts)):
        active_cpu.scheduleInstStop(0, quota, tag + "_c0")
        ev = m5.simulate(args.max_ticks)
        work_log(tag, cause=ev.getCause(), workid=int(ev.getCode()))
        if ev.getCause() != tag + "_c0":
            raise RuntimeError("INCOMPLETE: unexpected event during " + tag)
        if tag == "warmup":
            m5.stats.reset()
            work_log("reset")
    m5.stats.dump()
    work_log("done")
    raise SystemExit(0)

if use_ff:
    print(f"[Phase 1] Fast-forwarding {args.fast_forward} insts on AtomicSimpleCPU...", flush=True)
    exit_event = m5.simulate()
    cause = exit_event.getCause()
    code = exit_event.getCode()
    print(f"[Phase 1] Stopped at tick {m5.curTick()}: {cause} (code={code})", flush=True)
    if cause == "exiting with last active thread context":
        print("Workload exited during fast-forward.", flush=True)
        raise SystemExit(code)
    m5.switchCpus(system, [(system.cpu, system.switch_cpu)])
    active_cpu = system.switch_cpu
    print(f"[Switch] Switched to X86O3CPU at tick {m5.curTick()}", flush=True)

if args.warmup_insts > 0:
    print(f"[Phase 2] Warming up {args.warmup_insts} insts on X86O3CPU...", flush=True)
    active_cpu.scheduleInstStop(0, args.warmup_insts, "warmup complete")
    exit_event = m5.simulate()
    cause = exit_event.getCause()
    code = exit_event.getCode()
    print(f"[Phase 2] Stopped at tick {m5.curTick()}: {cause} (code={code})", flush=True)
    if cause == "exiting with last active thread context":
        print("Workload exited during warmup.", flush=True)
        raise SystemExit(code)
    m5.stats.reset()
    print(f"[ROI] Reset stats after warmup at tick {m5.curTick()}", flush=True)
elif use_ff:
    m5.stats.reset()
    print(f"[ROI] Reset stats after fast-forward at tick {m5.curTick()}", flush=True)

if args.max_insts > 0:
    print(f"[Phase 3] Simulating {args.max_insts} detailed insts on X86O3CPU...", flush=True)
    active_cpu.scheduleInstStop(0, args.max_insts, "roi inst limit reached")
    exit_event = m5.simulate(args.max_ticks)
    cause = exit_event.getCause()
    code = exit_event.getCode()
    m5.stats.dump()
    print(f"Exiting at tick {m5.curTick()}: {cause} (code={code})", flush=True)
    if cause in ("roi inst limit reached", "exiting with last active thread context"):
        raise SystemExit(code)
    print("INCOMPLETE: simulation stopped unexpectedly before ROI limit", flush=True)
    raise SystemExit(code or 1)

exit_event = m5.simulate(args.max_ticks)
cause = exit_event.getCause()
code = exit_event.getCode()
print(f"Exiting at tick {m5.curTick()}: {cause} (code={code})", flush=True)
if cause == "simulate() limit reached":
    print("INCOMPLETE: tick limit reached before workload exit", flush=True)
    raise SystemExit(1)
if cause != "exiting with last active thread context":
    print("INCOMPLETE: simulation stopped before normal workload exit", flush=True)
    raise SystemExit(code or 1)
raise SystemExit(code)
