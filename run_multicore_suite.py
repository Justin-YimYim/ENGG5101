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
import shutil
import subprocess
import sys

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
    {"name": "lbm+xz",      "c0": "519.lbm_r", "c1": "557.xz_r",      "ff": 150_000_000, "warmup": 5_000_000, "roi": 20_000_000},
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    choices = {p[0]: p for p in POLICIES + OPTIONAL_POLICIES}
    parser.add_argument("--policies", nargs="+", choices=choices,
                        default=[p[0] for p in POLICIES],
                        help="selected policy labels (default: original seven-policy panel)")
    parser.add_argument("--jobs", type=positive_jobs, default=12)
    parser.add_argument("--dry-run", action="store_true",
                        help="print selected cases without creating output or running gem5")
    args = parser.parse_args()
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
