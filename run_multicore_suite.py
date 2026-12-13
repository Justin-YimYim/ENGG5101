#!/usr/bin/env python3
"""Run 2-core shared-LLC SPEC CPU2017 multi-programmed mixes in parallel."""

import argparse
import concurrent.futures
import csv
import datetime
import json
import math
import os
from pathlib import Path
import re
import shlex
import shutil
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
GEM5 = ROOT / ".work/gem5/build/X86/gem5.opt"
SPEC_BIN = ROOT / ".work/spec2017/bin"
BENCHSPEC = ROOT / ".work/spec2017/benchspec/CPU"
PYENV_LIB = Path.home() / ".pyenv/versions/3.11.9/lib"

SPEC_DEFS = {
    "519.lbm_r": {
        "bin": SPEC_BIN / "519.lbm_r",
        "args": "20 reference.dat 0 1 100_100_130_cf_a.of",
        "input_dirs": [BENCHSPEC / "519.lbm_r/data/test/input"],
        "solo_srrip_ipc": 0.665932,
    },
    "520.omnetpp_r": {
        "bin": SPEC_BIN / "520.omnetpp_r",
        "args": "-c General -r 0",
        "input_dirs": [
            BENCHSPEC / "520.omnetpp_r/data/all/input",
            BENCHSPEC / "520.omnetpp_r/data/test/input",
        ],
        "solo_srrip_ipc": 0.921510,
    },
    "505.mcf_r": {
        "bin": SPEC_BIN / "505.mcf_r",
        "args": "inp.in",
        "input_dirs": [BENCHSPEC / "505.mcf_r/data/test/input"],
        "solo_srrip_ipc": 0.431153,
    },
    "557.xz_r": {
        "bin": SPEC_BIN / "557.xz_r",
        "args": "cpu2006docs.tar.xz 4 055ce243071129412e9dd0b3b69a21654033a9b723d874b2015c774fac1553d9713be561ca86f74e4f16f22e664fc17a79f30caa5ad2c04fbc447549c2810fae 1548636 1555348 0",
        "input_dirs": [
            BENCHSPEC / "557.xz_r/data/all/input",
            BENCHSPEC / "557.xz_r/data/test/input",
        ],
        "solo_srrip_ipc": 1.221662,
    },
}

MIXES = [
    {"name": "lbm+omnetpp", "c0": "519.lbm_r", "c1": "520.omnetpp_r", "ff": 150_000_000, "warmup": 5_000_000, "roi": 20_000_000},
    {"name": "lbm+mcf",     "c0": "519.lbm_r", "c1": "505.mcf_r",     "ff": 500_000_000, "warmup": 5_000_000, "roi": 20_000_000},
    {"name": "lbm+xz",      "c0": "519.lbm_r", "c1": "557.xz_r",      "ff": 160_000_000, "warmup": 5_000_000, "roi": 20_000_000},
]

POLICIES = [
    ("lru",             "lru",          []),
    ("bip",             "bip",          []),
    ("srrip",           "srrip",        []),
    ("ship-pc",         "ship-pc",      []),
    ("lru-stream",      "lru-stream",   []),
    ("srrip-stream",    "srrip-stream", []),
    ("srrip-stream-hf", "srrip-stream", ["--hit-feedback"]),
]


# Keep the historical default panel; the new fill-only variants are opt-in.
OPTIONAL_POLICIES = [
    ("bip-stream", "bip-stream", []),
    ("ship-pc-stream", "ship-pc-stream", []),
]


def positive_jobs(value):
    n = int(value)
    if n <= 0:
        raise argparse.ArgumentTypeError("jobs must be positive")
    return n


def prep_cwd(bench_name: str, dest: Path):
    dest.mkdir(parents=True, exist_ok=True)
    for src_dir in SPEC_DEFS[bench_name]["input_dirs"]:
        if src_dir.is_dir():
            for item in src_dir.iterdir():
                target = dest / item.name
                if target.exists():
                    continue
                if item.is_dir():
                    shutil.copytree(item, target)
                else:
                    shutil.copy2(item, target)


def parse_stats(stats_path: Path):
    text = stats_path.read_text(encoding="utf-8", errors="replace")
    # Take the last Begin/End Simulation Statistics block (ROI)
    blocks = re.split(r"-+[ \t]+Begin Simulation Statistics[ \t]+-+", text)
    if len(blocks) < 2 or not re.search(r"-+[ \t]+End Simulation Statistics[ \t]+-+", blocks[-1]):
        raise ValueError("missing or incomplete final ROI statistics block")
    roi = blocks[-1]
    vals = {}
    for line in roi.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or line.startswith("-"):
            continue
        parts = line.split()
        if len(parts) >= 2:
            try:
                vals[parts[0]] = float(parts[1])
            except ValueError:
                pass
    return vals


def validated_stats(results, mixes, policies):
    """Require complete selected ROIs and SRRIP references before summarizing."""
    cases = {(mix["name"], label): (rc, run_dir)
             for mix, label, rc, run_dir in results}
    parsed = {}
    for mix in mixes:
        for label, _, _ in policies:
            case = (mix["name"], label)
            try:
                if case not in cases:
                    raise ValueError("missing worker result")
                rc, run_dir = cases[case]
                if rc != 0:
                    raise ValueError(f"worker failed (exit {rc})")
                stats = parse_stats(run_dir / "stats.txt")
                required = {"simTicks": 0}
                for core in range(2):
                    prefix = f"system.switch_cpu{core}."
                    required.update({prefix + "commitStats0.numInsts": mix["roi"],
                                     prefix + "numCycles": 0, prefix + "ipc": 0})
                for key, minimum in required.items():
                    value = stats.get(key)
                    if (value is None or not math.isfinite(value) or
                            (value < minimum if minimum else value <= 0)):
                        constraint = f">= {minimum}" if minimum else "> 0"
                        raise ValueError(f"{key} must be finite and {constraint}; got {value!r}")
            except (OSError, ValueError) as error:
                raise ValueError(f"{case[0]} / {label}: {error}") from error
            parsed[case] = stats
        if (mix["name"], "srrip") not in parsed:
            raise ValueError(f"{mix['name']} / srrip: missing reference")
    return parsed


def run_one(mix, pol_label, pol_name, extra_flags, out_root: Path, cwd_root: Path):
    run_dir = out_root / f"{mix['name']}-{pol_label}"
    run_dir.mkdir(parents=True, exist_ok=True)
    cwd0 = cwd_root / f"{mix['name']}-{pol_label}-c0"
    cwd1 = cwd_root / f"{mix['name']}-{pol_label}-c1"
    prep_cwd(mix["c0"], cwd0)
    prep_cwd(mix["c1"], cwd1)

    b0 = SPEC_DEFS[mix["c0"]]
    b1 = SPEC_DEFS[mix["c1"]]
    cmd = [
        str(GEM5),
        f"--outdir={run_dir}",
        str(ROOT / "run_gem5_multicore.py"),
        "--mix-name", mix["name"],
        "--policy", pol_name,
        "--bin0", str(b0["bin"]),
        "--args0", b0["args"],
        "--cwd0", str(cwd0),
        "--bin1", str(b1["bin"]),
        "--args1", b1["args"],
        "--cwd1", str(cwd1),
        "--llc-size", "256KiB",
        "--llc-assoc", "8",
        "--llc-mshrs", "32",
        "--mem-size", "4GiB",
        "--seed", "1",
        "--fast-forward", str(mix["ff"]),
        "--warmup-insts", str(mix["warmup"]),
        "--max-insts", str(mix["roi"]),
        *extra_flags,
    ]
    env = os.environ.copy()
    env["LD_LIBRARY_PATH"] = f"{PYENV_LIB}:{env.get('LD_LIBRARY_PATH', '')}"
    log_path = run_dir / "run.log"
    with log_path.open("w", encoding="utf-8") as lf:
        proc = subprocess.run(cmd, cwd=ROOT, env=env, stdout=lf, stderr=subprocess.STDOUT)

    # Clean up temporary CWDs immediately to save disk space
    shutil.rmtree(cwd0, ignore_errors=True)
    shutil.rmtree(cwd1, ignore_errors=True)

    status = "OK" if proc.returncode == 0 else f"FAIL({proc.returncode})"
    print(f"[{status}] {mix['name']} / {pol_label}", flush=True)
    return (mix, pol_label, proc.returncode, run_dir)


# Opt-in micro study. Keep the historical SPEC registry and worker above intact.
MICRO_DEFS = {
    "stream": ["4096", "100000"],
    "mixed": ["128", "4096", "512", "100000"],
    "cyclic": ["512", "192", "100000"],
}
MICRO_MIXES = [("stream", "mixed"), ("stream", "cyclic"), ("mixed", "mixed")]
MICRO_BIN = ROOT / ".work/bin/multicore"
MICRO_OPS = ROOT / ".work/publish/non-spec"
MICRO_SOURCES = ["run_multicore_suite.py", "run_gem5.py", "run_gem5_multicore.py",
                 *[f"microbenchmarks/{w}.c" for w in MICRO_DEFS]]
MICRO_WARM = 1_000_000
MICRO_ROI = 5_000_000


def micro_plan():
    """Finite seed-major inventory: 51 policy cells, 3 solos, 3 diagnostics."""
    plan = []
    for seed in range(5):
        if seed == 0:
            for workload in MICRO_DEFS:
                plan.append(dict(id=f"solo-{workload}-srrip-seed0", kind="solo",
                                 workloads=[workload], policy="srrip", seed=0))
        for workloads in MICRO_MIXES:
            for label, _, _ in POLICIES + OPTIONAL_POLICIES:
                if seed and label not in ("bip", "bip-stream"):
                    if not (seed == 1 and label == "srrip"):
                        continue
                plan.append(dict(id=f"dual-{'+'.join(workloads)}-{label}-seed{seed}",
                                 kind="diagnostic" if seed == 1 and label == "srrip" else "paired",
                                 workloads=list(workloads), policy=label, seed=seed))
    return plan


def micro_preflight(case):
    return case["kind"] in ("solo", "diagnostic") or (
        case["policy"] == "srrip" and case["seed"] == 0)


def micro_command(case, output):
    run_dir = output / case["id"]
    solo = case["kind"] == "solo"
    label, policy, flags = next(p for p in POLICIES + OPTIONAL_POLICIES
                               if p[0] == case["policy"])
    cmd = [str(GEM5), f"--outdir={run_dir}", str(ROOT / (
        "run_gem5.py" if solo else "run_gem5_multicore.py")),
        "--policy", policy, "--work-begin-roi", "--fast-forward", "0",
        "--warmup-insts", str(MICRO_WARM), "--max-insts", str(MICRO_ROI),
        "--llc-size", "256KiB", "--llc-mshrs", "32", "--mem-size", "4GiB",
        "--seed", str(case["seed"]), *flags]
    if solo:
        w = case["workloads"][0]
        cmd += ["--benchmark", w, "--binary", str(MICRO_BIN / (w + "-work")),
                "--cwd", str(run_dir), "--args", *MICRO_DEFS[w]]
    else:
        cmd += ["--mix-name", "+".join(case["workloads"]), "--llc-assoc", "8"]
        for i, w in enumerate(case["workloads"]):
            cmd += [f"--bin{i}", str(MICRO_BIN / (w + "-work")),
                    f"--args{i}", shlex.join(MICRO_DEFS[w]), f"--cwd{i}", str(run_dir)]
    return cmd


def write_new(path, content):
    with path.open("x", encoding="utf-8") as stream:
        stream.write(content)


def json_new(path, value):
    write_new(path, json.dumps(value, indent=2, allow_nan=False) + "\n")


def micro_build():
    """One explicit build, with immutable source/binary receipts; never on resume."""
    MICRO_BIN.mkdir(parents=True, exist_ok=False)
    receipt_dir = MICRO_OPS / ("build-" + datetime.datetime.now(
        datetime.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    receipt_dir.mkdir(parents=True, exist_ok=False)
    include = ROOT / ".work/gem5/include"
    asm = ROOT / ".work/gem5/util/m5/src/abi/x86/m5op.S"
    for source in [f"microbenchmarks/{w}.c" for w in MICRO_DEFS]:
        target = receipt_dir / source
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / source, target)
    shutil.copytree(include / "gem5", receipt_dir / "include/gem5")
    shutil.copyfile(asm, receipt_dir / "m5op.S")
    compiler = shutil.which("gcc-13")
    if not compiler:
        raise ValueError("gcc-13 unavailable; build directory preserved")
    version = subprocess.check_output([compiler, "--version"], text=True)
    commands, checks = [], []
    small = {"stream": ["64", "3"], "mixed": ["64", "256", "128", "3"],
             "cyclic": ["512", "192", "3"]}
    with (receipt_dir / "build.log").open("x") as log:
        for w in MICRO_DEFS:
            for marker in (False, True):
                name = w + ("-work" if marker else "-native")
                cmd = [compiler, "-std=c11", "-O2", "-fno-unroll-loops",
                       "-fno-tree-vectorize", "-static", str(ROOT / f"microbenchmarks/{w}.c")]
                if marker:
                    cmd += ["-DGEM5_WORK_ROI", "-I" + str(include), str(asm)]
                cmd += ["-o", str(MICRO_BIN / name)]
                commands.append(cmd)
                subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, check=True)
                shutil.copyfile(MICRO_BIN / name, receipt_dir / name)
            for argv, expected in ((small[w], 0), (["0"], 1), (["-1"], 1),
                                   (["bogus"], 1), (["1"] * 6, 1)):
                cmd = [str(MICRO_BIN / (w + "-native")), *argv]
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
                checks.append(dict(command=cmd, rc=proc.returncode,
                                   stdout=proc.stdout, stderr=proc.stderr))
                if (proc.returncode != 0) != bool(expected):
                    raise ValueError(f"native smoke failed: {cmd}: {proc}")
                if not expected:
                    match = re.search(r"checksum=(\d+) expected=(\d+)", proc.stdout)
                    if not match or match[1] != match[2]:
                        raise ValueError(f"native checksum failed: {cmd}: {proc.stdout}")
    receipt = dict(compiler=version, commands=commands, checks=checks,
                   snapshot=str(receipt_dir))
    json_new(receipt_dir / "build.json", receipt)
    json_new(MICRO_BIN / "build-receipt.json", receipt)
    print(f"Built six binaries; source, commands and smoke checks: {receipt_dir}")


def micro_check_build():
    receipt = json.loads((MICRO_BIN / "build-receipt.json").read_text())
    snapshot = Path(receipt["snapshot"])
    if json.loads((snapshot / "build.json").read_text()) != receipt:
        raise ValueError("build receipt differs from preserved build snapshot")
    for w in MICRO_DEFS:
        source = f"microbenchmarks/{w}.c"
        if (ROOT / source).read_bytes() != (snapshot / source).read_bytes():
            raise ValueError(f"build source differs: {source}; no automatic rebuild")
        for suffix in ("-work", "-native"):
            name = w + suffix
            if (MICRO_BIN / name).read_bytes() != (snapshot / name).read_bytes():
                raise ValueError(f"binary differs from build receipt: {name}")
    return receipt


def micro_config(case, directory):
    """Check gem5's actual serialized hardware/workloads, not command text alone."""
    system = json.loads((directory / "config.json").read_text())["system"]
    def require(ok, field):
        if not ok:
            raise ValueError("config mismatch: " + field)
    require(system["cache_line_size"] == 64 and system["exit_on_work_items"] is True,
            "cache lines/work items")
    require(system["mem_ranges"] == ["0:4294967296"] and system["mem_mode"] == "atomic",
            "4GiB/initial atomic mode")
    require(system["clk_domain"]["clock"] == [500], "2GHz")
    cpus = system["cpu"]
    switches = system["switch_cpu"]
    cpus = cpus if isinstance(cpus, list) else [cpus]
    switches = switches if isinstance(switches, list) else [switches]
    require(len(cpus) == len(switches) == len(case["workloads"]), "core count")
    for i, (cpu, detailed, w) in enumerate(zip(cpus, switches, case["workloads"])):
        require(cpu["type"] == "BaseAtomicSimpleCPU" and detailed["type"] == "BaseO3CPU"
                and cpu["cpu_id"] == detailed["cpu_id"] == i
                and cpu["max_insts_any_thread"] == 0
                and cpu["clk_domain"] == "system.clk_domain"
                and detailed["clk_domain"] == "system.clk_domain", "CPU/switch")
        proc = cpu["workload"][0]
        binary = str(MICRO_BIN / (w + "-work"))
        require(proc["pid"] == 100 + i and proc["executable"] == binary
                and proc["cmd"] == [binary, *MICRO_DEFS[w]]
                and proc["cwd"] == str(directory), "process")
        for name in ("icache", "dcache"):
            cache = cpu[name]
            require(cache["size"] == 32768 and cache["assoc"] == 8
                    and cache["replacement_policy"]["type"] == "LRURP"
                    and cache["prefetcher"] is None
                    and all(cache[k] == 2 for k in ("tag_latency", "data_latency", "response_latency"))
                    and cache["mshrs"] == 4 and cache["tgts_per_mshr"] == 20, "L1")
    llc = system["llc"]
    require(llc["size"] == 262144 and llc["assoc"] == 8 and llc["mshrs"] == 32
            and llc["tgts_per_mshr"] == 20 and llc["prefetcher"] is None and all(llc[k] == 20 for k in
            ("tag_latency", "data_latency", "response_latency")), "LLC")
    types = dict(zip((p[0] for p in POLICIES + OPTIONAL_POLICIES),
                    ("LRURP", "BIPRP", "BRRIPRP", "SHiPPCRP", "StreamLRURP",
                     "StreamSRRIPRP", "StreamSRRIPRP", "StreamBIPRP", "StreamSHiPPCRP")))
    rp = llc["replacement_policy"]
    require(rp["type"] == types[case["policy"]], "policy type")
    if "stream" in case["policy"]:
        require(rp["stream_entries"] == 256 and rp["stream_confidence"] == 2
                and rp["stream_block_bytes"] == 64 and rp["stream_enabled"] is True, "stream settings")
        if case["policy"] not in ("bip-stream", "ship-pc-stream"):
            require(rp["stream_hit_feedback"] == (case["policy"] == "srrip-stream-hf")
                    and rp["stream_ignore_clean_evict"] is False, "stream feedback")
    if case["policy"] == "srrip":
        # RRIPRP inherits BRRIPRP's serialized type and sets btp=100.
        require(rp["btp"] == 100 and rp["num_bits"] == 2 and rp["hit_priority"] is True, "SRRIP")
    dram = system["mem_ctrl"]["dram"]
    # DDR3_1600_8x8 serializes as its base DRAMInterface type.
    require(dram["type"] == "DRAMInterface" and dram["tCK"] == 1250
            and dram["device_bus_width"] == 8 and dram["devices_per_rank"] == 8
            and dram["burst_length"] == 8 and dram["banks_per_rank"] == 8
            and dram["ranks_per_channel"] == 2 and dram["tRCD"] == 13750
            and dram["tCL"] == 13750 and dram["tRP"] == 13750, "DDR3_1600_8x8")


def micro_events(directory, cores):
    events = [json.loads(line[len("[WORK_ROI] "):])
              for line in (directory / "run.log").read_text().splitlines()
              if line.startswith("[WORK_ROI] ")]
    expected = (["gate"] * cores + ["both_ready", "switch"] +
                ["warmup"] * cores + ["reset"] + ["roi"] * cores + ["done"])
    if [e["event"] for e in events] != expected:
        raise ValueError("invalid both-ready/warmup/ROI event sequence")
    for e in events:
        if (not isinstance(e["tick"], int) or e["tick"] <= 0 or
                len(e["counts"]) != cores or any(type(n) is not int or n < 0 for n in e["counts"])):
            raise ValueError("invalid event tick/counts")
    if any(a["tick"] > b["tick"] for a, b in zip(events, events[1:])):
        raise ValueError("event ticks went backwards")
    gates = events[:cores]
    if ({e.get("workid") for e in gates} != set(range(cores)) or
            any(e.get("cause") != "workbegin" or type(e.get("workid")) is not int for e in gates)):
        raise ValueError("unexpected/duplicate/early marker")
    if (events[cores]["counts"] != gates[-1]["counts"] or
            events[cores]["tick"] != gates[-1]["tick"] or
            any(any(y < x for x, y in zip(a["counts"], b["counts"]))
                for a, b in zip(gates, gates[1:]))):
        raise ValueError("both-ready counts disagree")
    switched = events[cores + 1]
    reset = events[2 * cores + 2]
    done = events[-1]
    for tag, before, quota in (("warmup", switched, MICRO_WARM), ("roi", reset, MICRO_ROI)):
        stops = [e for e in events if e["event"] == tag]
        if ({e.get("cause") for e in stops} != {f"{tag}_c{i}" for i in range(cores)} or
                any(e.get("workid") != 0 for e in stops)):
            raise ValueError("unexpected/duplicate/early " + tag + " event")
        previous = before
        for e in stops:
            if any(b < a for a, b in zip(previous["counts"], e["counts"])):
                raise ValueError("committed counts went backwards")
            core = int(e["cause"][-1])
            if e["counts"][core] - before["counts"][core] < quota:
                raise ValueError("early " + tag + " quota")
            previous = e
        after = reset if tag == "warmup" else done
        if after["counts"] != stops[-1]["counts"] or after["tick"] != stops[-1]["tick"]:
            raise ValueError("phase boundary mismatch")
    return reset, done


def micro_validate(case, output, receipt=None):
    directory = output / case["id"]
    try:
        if receipt is None:
            receipt = json.loads((directory / "receipt.json").read_text())
        if (receipt["status"] != "complete" or receipt["rc"] != 0 or
                receipt["command"] != micro_command(case, output)):
            raise ValueError("failed receipt or command mismatch")
        elapsed = receipt["elapsed_seconds"]
        if not math.isfinite(elapsed) or elapsed < 0 or receipt["timeout_seconds"] <= 0:
            raise ValueError("invalid receipt time")
        datetime.datetime.fromisoformat(receipt["started"])
        cores = len(case["workloads"])
        reset, done = micro_events(directory, cores)
        stats = parse_stats(directory / "stats.txt")
        required = {"simTicks": 1, "finalTick": 1}
        for i in range(cores):
            prefix = "system.switch_cpu" + (str(i) if cores == 2 else "") + "."
            required.update({prefix + "commitStats0.numInsts": MICRO_ROI,
                             prefix + "commitStats0.numInstsNotNOP": MICRO_ROI,
                             prefix + "numCycles": 1})
        for key, minimum in required.items():
            value = stats.get(key)
            if value is None or not math.isfinite(value) or value < minimum:
                raise ValueError(f"invalid {key}: {value!r}")
        if stats["finalTick"] != done["tick"] or stats["simTicks"] != done["tick"] - reset["tick"]:
            raise ValueError("final statistics are not the logged ROI (including atexit dump)")
        for i in range(cores):
            prefix = "system.switch_cpu" + (str(i) if cores == 2 else "") + "."
            insts, cycles = stats[prefix + "commitStats0.numInsts"], stats[prefix + "numCycles"]
            # gem5 O3 totalInsts()/scheduleInstStop count committed non-NOP,
            # non-prefetch instructions; IPC uses the inclusive raw counter.
            stop_insts = stats[prefix + "commitStats0.numInstsNotNOP"]
            if (stop_insts != done["counts"][i] - reset["counts"][i] or insts < stop_insts
                    or not math.isfinite(insts / cycles) or insts / cycles <= 0):
                raise ValueError("raw ROI committed counts/IPC disagree with event log")
        micro_config(case, directory)
        return stats
    except (OSError, ValueError, KeyError, TypeError, IndexError) as error:
        raise ValueError(f"{case['id']}: {error}") from error


def micro_run_one(case, output, timeout):
    directory = output / case["id"]
    directory.mkdir(exist_ok=False)
    cmd = micro_command(case, output)
    started = datetime.datetime.now(datetime.timezone.utc).isoformat()
    start = time.monotonic()
    rc, status, error = None, "failed", ""
    try:
        with (directory / "run.log").open("x") as log:
            proc = subprocess.Popen(cmd, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
                                    start_new_session=True)
            try:
                rc = proc.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                error = "cell timeout"
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                rc = proc.wait()
        if rc == 0 and not error:
            status = "complete"
    except OSError as exc:
        error = str(exc)
    receipt = dict(command=cmd, rc=rc, status=status, started=started,
                   elapsed_seconds=time.monotonic() - start, timeout_seconds=timeout, error=error)
    # Validate the in-memory candidate; receipt.json is written exactly once.
    if status == "complete":
        try:
            micro_validate(case, output, receipt)
        except ValueError as exc:
            receipt.update(status="failed", error=str(exc))
    json_new(directory / "receipt.json", receipt)
    try:
        micro_validate(case, output)
        print(f"[OK] {case['id']}", flush=True)
        return True
    except ValueError as exc:
        print(f"[FAIL] {exc}", flush=True)
        return False


def micro_queue(cases, worker, jobs):
    """Bound submissions, stop admission on first failure, drain active workers."""
    pending = iter(cases)
    failed = False
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as executor:
        running = set()
        def admit():
            while not failed and len(running) < jobs:
                case = next(pending, None)
                if case is None:
                    break
                running.add(executor.submit(worker, case))
        admit()
        while running:
            completed, running = concurrent.futures.wait(running, return_when=concurrent.futures.FIRST_COMPLETED)
            for future in completed:
                try:
                    ok = future.result()
                except Exception as exc:
                    print(f"[FAIL] worker: {exc}", flush=True)
                    ok = False
                failed |= not ok
            admit()
    return not failed


def micro_rows(plan, accepted):
    """Only accepted full inventory; micro solos never use SPEC IPC constants."""
    missing = [c["id"] for c in plan if c["id"] not in accepted]
    if missing:
        raise ValueError("missing accepted cells/references: " + ", ".join(missing))
    def ipc(case, core):
        prefix = "system.switch_cpu" + (str(core) if len(case["workloads"]) == 2 else "") + "."
        s = accepted[case["id"]]
        return s[prefix + "commitStats0.numInsts"] / s[prefix + "numCycles"]
    solos = {c["workloads"][0]: ipc(c, 0) for c in plan if c["kind"] == "solo"}
    if set(solos) != set(MICRO_DEFS):
        raise ValueError("missing solo SRRIP references")
    rows, lookup = [], {}
    for c in plan:
        s = accepted[c["id"]]
        row = dict(case=c["id"], kind=c["kind"], mix="+".join(c["workloads"]),
                   policy=c["policy"], seed=c["seed"], simTicks=s["simTicks"])
        ipcs = [ipc(c, i) for i in range(len(c["workloads"]))]
        for i in range(2):
            prefix = f"system.switch_cpu{i if len(ipcs) == 2 else ''}."
            row.update({f"c{i}_ipc": ipcs[i] if i < len(ipcs) else "",
                        f"c{i}_insts": s[prefix + "commitStats0.numInsts"] if i < len(ipcs) else "",
                        f"c{i}_cycles": s[prefix + "numCycles"] if i < len(ipcs) else ""})
            row[f"c{i}_stop_insts"] = s[prefix + "commitStats0.numInstsNotNOP"] if i < len(ipcs) else ""
            miss_keys = [f"system.llc.demandMisses::switch_cpu{i if len(ipcs) == 2 else ''}.{kind}"
                         for kind in ("data", "inst")]
            misses = sum(s.get(k, 0) for k in miss_keys) if any(k in s for k in miss_keys) else ""
            row[f"c{i}_llc_misses"] = misses if i < len(ipcs) else ""
            row[f"c{i}_llc_mpki"] = misses * 1000 / row[f"c{i}_insts"] if misses != "" and i < len(ipcs) else ""
        row["sumIPC"] = sum(ipcs)
        row["WS"] = sum(v / solos[w] for v, w in zip(ipcs, c["workloads"]))
        for field, key in (("total_llc_hits", "system.llc.demandHits::total"),
                           ("total_llc_misses", "system.llc.demandMisses::total"),
                           ("mem_bytes_read", "system.mem_ctrl.dram.bytesRead::total"),
                           ("mem_bytes_written", "system.mem_ctrl.dram.bytesWritten::total"),
                           ("actualInsertionChanges", "system.llc.replacement_policy.stream.actualInsertionChanges"),
                           ("streamOverrides", "system.llc.replacement_policy.stream.streamOverrides")):
            row[field] = s.get(key, "")
        rows.append(row)
        lookup[(row["mix"], row["policy"], row["seed"])] = row
    baselines = {"lru-stream": "lru", "srrip-stream": "srrip", "bip-stream": "bip",
                 "ship-pc-stream": "ship-pc", "srrip-stream-hf": "srrip"}
    for row in rows:
        if row["kind"] == "solo":
            row.update(ws_vs_shared_srrip="", ws_vs_own_baseline="")
            continue
        ref = lookup[(row["mix"], "srrip", 0)]
        base = baselines.get(row["policy"], row["policy"])
        seed = row["seed"] if base == "bip" else 0
        own = lookup[(row["mix"], base, seed)]
        row.update(ws_vs_shared_srrip=row["WS"] / ref["WS"],
                   ws_vs_own_baseline=row["WS"] / own["WS"])
    return rows


def micro_report(output, plan, accepted):
    rows = micro_rows(plan, accepted)
    import io
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    lines = ["# Two-core micro study", "", "57 validated cells; raw per-seed values in summary.csv.", "",
             "Sampled steady-workload windows: both-ready gating, then >=1M warm and >=5M measured instructions per core. Faster cores stay active; entry is not simultaneous. IPC = inclusive committed instructions / cycles. Stop counters (totalInsts/numInstsNotNOP) exclude NOP/prefetch, so quotas also guarantee the inclusive minimum. WS uses matching measured solo SRRIP IPC. Shared SRRIP normalization uses the same mix, seed 0.", "",
             "## Paired WS ratios by mix", "", "BIP uses matched seeds 0–4; all other primary comparisons use seed 0. GM/min/max describe seed variation, not independent workloads or significance. HF is a separate comparator. No averages across incompatible cohorts.", "",
             "| Mix | Pair | Seeds | GM ratio | Min | Max |", "|---|---|---|---:|---:|---:|"]
    for mix in MICRO_MIXES:
        for policy in ("lru-stream", "srrip-stream", "bip-stream", "ship-pc-stream"):
            selected = [r for r in rows if r["mix"] == "+".join(mix) and r["policy"] == policy]
            ratios = [r["ws_vs_own_baseline"] for r in selected]
            gm = math.exp(sum(math.log(v) for v in ratios) / len(ratios))
            lines.append(f"| {'+'.join(mix)} | {policy} / baseline | {','.join(str(r['seed']) for r in selected)} | {gm:.8g} | {min(ratios):.8g} | {max(ratios):.8g} |")
    lines += ["", "## HF comparator (seed 0)", "", "| Mix | HF / fill-only SRRIP-stream WS |", "|---|---:|"]
    for mix in MICRO_MIXES:
        selected = {r["policy"]: r for r in rows if r["mix"] == "+".join(mix) and r["seed"] == 0}
        ratio = selected["srrip-stream-hf"]["WS"] / selected["srrip-stream"]["WS"]
        lines.append(f"| {'+'.join(mix)} | {ratio:.12g} |")
    lines += ["", "## SRRIP determinism diagnostics", "", "| Mix | seed 1 / seed 0 WS | Raw counters equal |", "|---|---:|---|"]
    for r in rows:
        if r["kind"] == "diagnostic":
            ref = next(v for v in rows if v["mix"] == r["mix"] and v["policy"] == "srrip" and v["seed"] == 0)
            keys = [k for k in r if k.startswith(("c0_", "c1_", "total_llc_", "mem_bytes_"))] + ["simTicks"]
            equal = all(r[k] == ref[k] for k in keys)
            lines.append(f"| {r['mix']} | {r['ws_vs_shared_srrip']:.12g} | {equal} |")
    for name, content in (("summary.csv", buffer.getvalue()), ("REPORT.md", "\n".join(lines) + "\n")):
        path = output / name
        if path.exists():
            if path.read_bytes() != content.encode("utf-8"):
                raise ValueError(f"refusing to overwrite differing {path}")
        else:
            write_new(path, content)


def micro_main(args):
    if args.policies is not None:
        raise ValueError("micro has a fixed nine-policy inventory; omit --policies")
    if args.build_micro:
        if args.dry_run or args.resume or args.stage != "full":
            raise ValueError("--build-micro is a separate explicit build operation")
        micro_build()
        return
    timestamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output = (args.output or ROOT / "results" / ("multicore-micro-" + timestamp)).resolve()
    plan = micro_plan()
    selected = [c for c in plan if args.stage != "preflight" or micro_preflight(c)]
    if args.dry_run:
        for c in selected:
            print(c["id"] + ": " + shlex.join(micro_command(c, output)))
        print(f"Selected {len(selected)} of {len(plan)} planned cells; jobs={args.jobs}; timeout={args.timeout_seconds}s; dry run only.")
        return
    build = micro_check_build()
    identity = dict(protocol="micro-workbegin-v1", plan=plan,
                    commands={c["id"]: micro_command(c, output) for c in plan},
                    warmup=MICRO_WARM, roi=MICRO_ROI, workloads=MICRO_DEFS,
                    timeout_seconds=args.timeout_seconds, build=build)
    if args.resume or args.stage == "report":
        if json.loads((output / "metadata.json").read_text()) != identity:
            raise ValueError("resume metadata/commands/settings differ")
        for source in MICRO_SOURCES:
            if (ROOT / source).read_bytes() != (output / "source" / source).read_bytes():
                raise ValueError("resume source bytes differ: " + source)
    else:
        output.mkdir(parents=True, exist_ok=False)
        for source in MICRO_SOURCES:
            target = output / "source" / source
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / source, target)
        # Always the full scientific plan, including during preflight.
        json_new(output / "metadata.json", identity)
    known = {c["id"] for c in plan}
    unexpected = [p.name for p in output.iterdir() if p.is_dir() and p.name not in known | {"source"}]
    if unexpected:
        raise ValueError("unknown output directories: " + ", ".join(unexpected))
    accepted = {}
    for c in plan:
        if (output / c["id"]).exists():
            accepted[c["id"]] = micro_validate(c, output)
    if args.stage != "report":
        pending = [c for c in selected if c["id"] not in accepted]
        if not micro_queue(pending, lambda c: micro_run_one(c, output, args.timeout_seconds), args.jobs):
            raise ValueError(f"cell failed; stopped admission and drained active cells; raw outputs preserved in {output}")
        for c in selected:
            accepted[c["id"]] = micro_validate(c, output)
    if args.stage != "preflight":
        micro_report(output, plan, accepted)
    print(f"Validated {len(accepted)}/{len(plan)} planned cells in {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    choices = {p[0]: p for p in POLICIES + OPTIONAL_POLICIES}
    parser.add_argument("--policies", nargs="+", choices=choices,
                        default=None,
                        help="selected policy labels (default: original seven-policy panel)")
    parser.add_argument("--suite", choices=("spec", "micro"), default="spec")
    parser.add_argument("--jobs", type=positive_jobs)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--timeout-seconds", type=positive_jobs, default=1800)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--stage", choices=("preflight", "full", "report"), default="full")
    parser.add_argument("--build-micro", action="store_true")
    parser.add_argument("--dry-run", action="store_true",
                        help="print selected cases without creating output or running gem5")
    args = parser.parse_args()
    args.jobs = args.jobs or (3 if args.suite == "micro" else 12)
    if args.suite == "micro":
        if args.jobs > 3:
            parser.error("micro --jobs must be <= 3")
        if (args.resume or args.stage == "report") and args.output is None:
            parser.error("micro resume/report requires --output")
        try:
            return micro_main(args)
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            parser.exit(1, f"error: {error}\n")
    if args.output or args.resume or args.stage != "full" or args.build_micro:
        parser.error("--output/--resume/--stage/--build-micro apply to --suite micro")
    args.policies = args.policies or [p[0] for p in POLICIES]
    policies = [choices[label] for label in dict.fromkeys(args.policies)]
    tasks = [(m, pl, pn, ef) for m in MIXES for (pl, pn, ef) in policies]
    if args.dry_run:
        for mix, label, name, flags in tasks:
            print(f"{mix['name']} / {label}: --policy {name} {' '.join(flags)} "
                  f"--fast-forward {mix['ff']} --warmup-insts {mix['warmup']} "
                  f"--max-insts {mix['roi']} --seed 1")
        print(f"Selected {len(tasks)} cases; jobs={args.jobs}; dry run only.")
        return
    if "srrip" not in args.policies:
        parser.error("non-dry-run --policies must include srrip for normalized summaries")
    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_root = ROOT / "results" / f"multicore-2c-{ts}"
    cwd_root = ROOT / ".work/spec2017/mc_cwds"
    out_root.mkdir(parents=True, exist_ok=True)
    cwd_root.mkdir(parents=True, exist_ok=True)

    meta = {
        "run_id": out_root.name,
        "architecture": "2-core X86O3CPU @ 2GHz, private 32KiB 8-way L1I/L1D (LRU), shared 256KiB 8-way L2 LLC (20-cyc, 32 MSHRs), 4GiB DDR3_1600_8x8, seed=1",
        "mixes": MIXES,
        "policies": [p[0] for p in policies],
    }
    (out_root / "metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    print(f"Launching {len(tasks)} 2-core shared-LLC SPEC2017 runs in {out_root} (max_workers={args.jobs})...", flush=True)

    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as ex:
        futs = [ex.submit(run_one, m, pl, pn, ef, out_root, cwd_root) for (m, pl, pn, ef) in tasks]
        for fut in concurrent.futures.as_completed(futs):
            results.append(fut.result())

    shutil.rmtree(cwd_root, ignore_errors=True)

    # Parse and summarize all runs
    try:
        parsed = validated_stats(results, MIXES, policies)
    except ValueError as error:
        parser.exit(1, f"error: cannot summarize: {error}; raw outputs preserved in {out_root}\n")
    rows = []

    for mix in MIXES:
        mname = mix["name"]
        b0_solo = SPEC_DEFS[mix["c0"]]["solo_srrip_ipc"]
        b1_solo = SPEC_DEFS[mix["c1"]]["solo_srrip_ipc"]
        ref = parsed[(mname, "srrip")]
        ref_ipc0 = ref["system.switch_cpu0.ipc"]
        ref_ipc1 = ref["system.switch_cpu1.ipc"]
        ref_ws = ref_ipc0 / b0_solo + ref_ipc1 / b1_solo
        ref_sum = ref_ipc0 + ref_ipc1

        for pol_label, _, _ in policies:
            s = parsed[(mname, pol_label)]
            ipc0 = s.get("system.switch_cpu0.ipc", 0.0)
            ipc1 = s.get("system.switch_cpu1.ipc", 0.0)
            insts0 = s.get("system.switch_cpu0.commitStats0.numInsts", 0.0)
            insts1 = s.get("system.switch_cpu1.commitStats0.numInsts", 0.0)
            ws = ipc0 / b0_solo + ipc1 / b1_solo
            sum_ipc = ipc0 + ipc1
            ws_norm = ws / ref_ws
            sum_norm = sum_ipc / ref_sum
            c0_norm = ipc0 / ref_ipc0
            c1_norm = ipc1 / ref_ipc1

            c0_hits = s.get("system.llc.demandHits::switch_cpu0.data", 0.0) + s.get("system.llc.demandHits::switch_cpu0.inst", 0.0)
            c0_miss = s.get("system.llc.demandMisses::switch_cpu0.data", 0.0) + s.get("system.llc.demandMisses::switch_cpu0.inst", 0.0)
            c1_hits = s.get("system.llc.demandHits::switch_cpu1.data", 0.0) + s.get("system.llc.demandHits::switch_cpu1.inst", 0.0)
            c1_miss = s.get("system.llc.demandMisses::switch_cpu1.data", 0.0) + s.get("system.llc.demandMisses::switch_cpu1.inst", 0.0)
            c1_mpki = (c1_miss * 1000.0 / insts1) if insts1 else 0.0
            c1_mr = (c1_miss / (c1_hits + c1_miss)) if (c1_hits + c1_miss) else 0.0
            tot_miss = s.get("system.llc.demandMisses::total", 0.0)
            tot_hits = s.get("system.llc.demandHits::total", 0.0)
            mem_r = s.get("system.mem_ctrl.bytesRead::total", 0.0)
            mem_w = s.get("system.mem_ctrl.bytesWritten::total", 0.0)

            # Stream detector stats
            rp_prefix = "system.llc.replacement_policy.stream."
            trained = s.get(rp_prefix + "trainedFills", "")
            overrides = s.get(rp_prefix + "streamOverrides", "")
            changes = s.get(rp_prefix + "actualInsertionChanges", "")
            collisions = s.get(rp_prefix + "collisions", "")
            vetoed = s.get(rp_prefix + "hitVetoedFills", "")

            rows.append({
                "mix": mname,
                "core0": mix["c0"],
                "core1": mix["c1"],
                "policy": pol_label,
                "simTicks": int(s.get("simTicks", 0)),
                "c0_insts": int(insts0),
                "c1_insts": int(insts1),
                "c0_ipc": round(ipc0, 6),
                "c1_ipc": round(ipc1, 6),
                "c0_vs_srrip": round(c0_norm, 6),
                "c1_vs_srrip": round(c1_norm, 6),
                "sum_ipc": round(sum_ipc, 6),
                "sum_vs_srrip": round(sum_norm, 6),
                "weighted_speedup": round(ws, 6),
                "ws_vs_srrip": round(ws_norm, 6),
                "c0_llc_misses": int(c0_miss),
                "c1_llc_hits": int(c1_hits),
                "c1_llc_misses": int(c1_miss),
                "c1_llc_mpki": round(c1_mpki, 4),
                "c1_llc_miss_rate": round(c1_mr, 6),
                "total_llc_hits": int(tot_hits),
                "total_llc_misses": int(tot_miss),
                "mem_bytes_read": int(mem_r),
                "mem_bytes_written": int(mem_w),
                "trainedFills": int(trained) if trained != "" else "",
                "streamOverrides": int(overrides) if overrides != "" else "",
                "actualInsertionChanges": int(changes) if changes != "" else "",
                "collisions": int(collisions) if collisions != "" else "",
                "hitFeedbackVetoed": int(vetoed) if vetoed != "" else "",
            })

    if rows:
        csv_path = out_root / "summary.csv"
        with csv_path.open("w", newline="", encoding="utf-8") as cf:
            writer = csv.DictWriter(cf, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        print(f"\nWrote {csv_path} ({len(rows)} rows).", flush=True)
        print("\n=== SUMMARY TABLE ===", flush=True)
        for r in rows:
            print(
                f"{r['mix']:12s} | {r['policy']:15s} | WS={r['weighted_speedup']:.4f} ({r['ws_vs_srrip']:.4f}x) | "
                f"C0={r['c0_ipc']:.4f} ({r['c0_vs_srrip']:.4f}x) | C1={r['c1_ipc']:.4f} ({r['c1_vs_srrip']:.4f}x) | "
                f"C1_MPKI={r['c1_llc_mpki']:.2f} C1_MR={r['c1_llc_miss_rate']*100:.2f}%",
                flush=True,
            )


if __name__ == "__main__":
    main()
