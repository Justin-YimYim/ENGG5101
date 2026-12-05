"""單核心 gem5 SE：比較三個 microbenchmark 的四種 LLC 替換策略。

需先編譯現有 benchmark 為 Linux x86 ELF；本設定不會自動編譯。
WSL 範例（--outdir 是 gem5 全域選項，必須放在設定檔之前）：
  ~/gem5/build/X86/gem5.opt --outdir=m5out/mixed-srrip-stream \
    /path/Project/run_gem5.py --benchmark mixed --policy srrip-stream \
    --args 128 4096 512 1
預設統計涵蓋整個程式（包括初始化）；若編譯時啟用 GEM5_ROI，
請從 stats.txt 選取 ROI 結束時的 dump，而非最後的自動 dump。
"""

import argparse
from pathlib import Path
import shlex

import m5
from m5.objects import (
    AddrRange, Cache, DDR3_1600_8x8, L2XBar, LRURP, MemCtrl,
    Process, Root, RRIPRP, SEWorkload, SrcClockDomain, System,
    SystemXBar, VoltageDomain, X86O3CPU,
)
from m5.params import NULL


def positive_ticks(value):
    ticks = int(value)
    if not 0 < ticks <= m5.MaxTick:
        raise argparse.ArgumentTypeError(f"ticks must be in 1..{m5.MaxTick}")
    return ticks


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--benchmark", required=True, choices=("stream", "mixed", "phase"))
parser.add_argument("--policy", default="srrip",
                    choices=("lru", "srrip", "lru-stream", "srrip-stream"))
parser.add_argument("--binary", type=Path, help="override the compiled benchmark path")
parser.add_argument("--args", nargs="*", default=[], help="arguments passed to the workload")
parser.add_argument("--disable-stream", action="store_true",
                    help="disable stream insertion for an augmented policy")
parser.add_argument("--max-ticks", type=positive_ticks, default=m5.MaxTick)
args = parser.parse_args()
if args.disable_stream and not args.policy.endswith("-stream"):
    parser.error("--disable-stream requires lru-stream or srrip-stream")

binary = args.binary or Path(__file__).resolve().parent / "microbenchmarks" / args.benchmark
binary = binary.expanduser().resolve()
if not binary.is_file():
    parser.error(f"benchmark binary not found: {binary}; compile the Linux x86 ELF first")

if args.policy == "lru":
    llc_policy = LRURP()
elif args.policy == "srrip":
    llc_policy = RRIPRP(num_bits=2, hit_priority=True)
else:
    # Import only the selected registered SimObject; baselines need no custom build.
    try:
        if args.policy == "lru-stream":
            from m5.objects import StreamLRURP
            policy_class = StreamLRURP
        else:
            from m5.objects import StreamSRRIPRP
            policy_class = StreamSRRIPRP
    except ImportError as error:
        parser.error(
            f"{args.policy} is unavailable: register Project/stream-policies/"
            "StreamPolicies.py and its C++ sources in gem5's build, rebuild "
            f"build/X86/gem5.opt, then retry ({error})"
        )
    llc_policy = policy_class(stream_block_bytes=64,
                              stream_enabled=not args.disable_stream)

system = System()
system.clk_domain = SrcClockDomain(clock="2GHz", voltage_domain=VoltageDomain())
system.mem_mode = "timing"
system.mem_ranges = [AddrRange("512MiB")]
system.cache_line_size = 64
system.cpu = X86O3CPU()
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
    size="256KiB", assoc=8, tag_latency=20, data_latency=20, response_latency=20,
    mshrs=16, tgts_per_mshr=20, replacement_policy=llc_policy, prefetcher=NULL,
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
process = Process()
process.executable = str(binary)
process.cmd = [str(binary), *args.args]
system.cpu.workload = process
system.cpu.createThreads()
root = Root(full_system=False, system=system)

print(f"benchmark={args.benchmark} policy={args.policy} "
      f"disable_stream={args.disable_stream}", flush=True)
print(f"command: {shlex.join(process.cmd)}", flush=True)
m5.instantiate()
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
