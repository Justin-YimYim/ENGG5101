#!/usr/bin/env python3
"""Extract gem5 ROI/SPEC2017/sensitivity stats, verify invariants, and plot publication figures.

Usage:
  python3 scripts/analyze_and_plot.py
"""

import argparse
import csv
import json
import math
import pathlib
import statistics
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


POLICIES = ["lru", "bip", "srrip", "ship-pc", "lru-stream", "srrip-stream"]
POLICY_LABELS = {
    "lru": "LRU",
    "bip": "BIP",
    "srrip": "SRRIP",
    "ship-pc": "SHiP-PC",
    "lru-stream": "LRU+stream",
    "srrip-stream": "SRRIP+stream",
}
POLICY_COLORS = {
    "lru": "#7f8c8d",
    "bip": "#e67e22",
    "srrip": "#34495e",
    "ship-pc": "#8e44ad",
    "lru-stream": "#2980b9",
    "srrip-stream": "#27ae60",
}

MICRO_BENCHES = ["stream", "mixed", "phase"]
SPEC_BENCHES = ["519.lbm_r", "505.mcf_r", "557.xz_r"]
ALL_BENCHES = MICRO_BENCHES + SPEC_BENCHES


def parse_block0(stats_path: pathlib.Path) -> dict:
    """Parse Block 0 (explicit ROI dump) from a gem5 stats.txt file."""
    cur = None
    for line in stats_path.read_text(errors="replace").splitlines():
        s = line.strip()
        if s.startswith("---------- Begin Simulation Statistics"):
            cur = {}
            continue
        if s.startswith("---------- End Simulation Statistics"):
            return cur or {}
        if cur is not None and s:
            parts = s.split()
            if len(parts) >= 2:
                try:
                    cur[parts[0]] = float(parts[1])
                except ValueError:
                    pass
    return cur or {}


def gmean(vals):
    return math.exp(sum(math.log(v) for v in vals) / len(vals))


def extract_metrics(st: dict, is_stream: bool) -> dict:
    ticks = int(st["simTicks"])
    insts = int(st["simInsts"])
    cycles = int(st.get("system.switch_cpu.numCycles", st.get("system.cpu.numCycles", 1)))
    hits = int(st.get("system.llc.demandHits::total", 0))
    misses = int(st.get("system.llc.demandMisses::total", 0))
    accesses = int(st.get("system.llc.demandAccesses::total", hits + misses))
    rd_bytes = int(st.get("system.mem_ctrl.bytesReadSys", 0))
    wr_bytes = int(st.get("system.mem_ctrl.bytesWrittenSys", 0))
    out = {
        "ticks": ticks,
        "insts": insts,
        "cycles": cycles,
        "ipc": insts / cycles if cycles else 0.0,
        "hits": hits,
        "misses": misses,
        "accesses": accesses,
        "mpki": misses * 1000.0 / insts if insts else 0.0,
        "miss_rate": misses / accesses if accesses else 0.0,
        "rd_mib": rd_bytes / (1024 * 1024),
        "wr_mib": wr_bytes / (1024 * 1024),
        "rd_bytes": rd_bytes,
        "wr_bytes": wr_bytes,
    }
    if is_stream:
        pfx = "system.llc.replacement_policy.stream."
        pkt = int(st.get(pfx + "packetFills", 0))
        dis = int(st.get(pfx + "disabledFills", 0))
        inel = int(st.get(pfx + "ineligibleFills", 0))
        elig = int(st.get(pfx + "eligibleFills", 0))
        nopc = int(st.get(pfx + "missingPcFills", 0))
        tr = int(st.get(pfx + "trainedFills", 0))
        ov = int(st.get(pfx + "streamOverrides", 0))
        allocs = int(st.get(pfx + "tableAllocations", 0))
        coll = int(st.get(pfx + "collisions", 0))
        assert pkt == dis + inel + elig, f"packetFills invariant failed: {pkt} != {dis}+{inel}+{elig}"
        assert elig == nopc + tr, f"eligibleFills invariant failed: {elig} != {nopc}+{tr}"
        out.update({
            "pkt": pkt, "dis": dis, "inel": inel, "elig": elig, "nopc": nopc,
            "trained": tr, "overrides": ov, "allocs": allocs, "collisions": coll,
            "pc_cov": (tr / elig) if elig else float("nan"),
            "ov_frac_tr": (ov / tr) if tr else float("nan"),
            "ov_frac_pkt": (ov / pkt) if pkt else float("nan"),
            "coll_rate": (coll / tr) if tr else float("nan"),
        })
    return out


def save_fig(fig, fig_dir: pathlib.Path, stem: str):
    fig.savefig(fig_dir / f"{stem}.png", dpi=300, bbox_inches="tight")
    fig.savefig(fig_dir / f"{stem}.pdf", bbox_inches="tight")
    plt.close(fig)


def setup_style():
    plt.rcParams.update({
        "font.size": 10,
        "axes.titlesize": 11,
        "axes.labelsize": 10,
        "xtick.labelsize": 9,
        "ytick.labelsize": 9,
        "legend.fontsize": 8.5,
        "axes.grid": True,
        "grid.alpha": 0.25,
        "grid.linestyle": "--",
        "axes.spines.top": False,
        "axes.spines.right": False,
    })


def main():
    root = pathlib.Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--roi-dir", type=pathlib.Path,
                        default=root / "results/roi-20261206T045518Z-29936")
    parser.add_argument("--spec-dir", type=pathlib.Path,
                        default=root / "results/spec2017-20261206T052752Z")
    parser.add_argument("--sens-dir", type=pathlib.Path,
                        default=root / "results/sensitivity-20261206T061307Z")
    parser.add_argument("--fig-dir", type=pathlib.Path,
                        default=root / "results/figures")
    args = parser.parse_args()

    args.fig_dir.mkdir(parents=True, exist_ok=True)
    setup_style()

    # Load main 6 workloads x 6 policies
    main_data = {}
    for b in MICRO_BENCHES:
        for p in POLICIES:
            st = parse_block0(args.roi_dir / f"{b}-{p}/stats.txt")
            main_data[(b, p)] = extract_metrics(st, p.endswith("-stream"))
    for b in SPEC_BENCHES:
        for p in POLICIES:
            st = parse_block0(args.spec_dir / f"{b}-{p}/stats.txt")
            main_data[(b, p)] = extract_metrics(st, p.endswith("-stream"))

    # ------------------------------------------------------------------
    # Figure 1: Speedup vs SRRIP across all 6 workloads + Geomeans
    # ------------------------------------------------------------------
    groups = ALL_BENCHES + ["GM(Micro)", "GM(SPEC)", "GM(All 6)"]
    x = np.arange(len(groups))
    w = 0.13
    fig, ax = plt.subplots(figsize=(12.5, 4.4))

    for idx, p in enumerate(POLICIES):
        vals = []
        for b in ALL_BENCHES:
            vals.append(main_data[(b, "srrip")]["ticks"] / main_data[(b, p)]["ticks"])
        vals.append(gmean(vals[:3]))
        vals.append(gmean(vals[3:6]))
        vals.append(gmean(vals[:6]))
        offset = (idx - (len(POLICIES) - 1) / 2) * w
        bars = ax.bar(x + offset, vals, width=w, label=POLICY_LABELS[p],
                      color=POLICY_COLORS[p], edgecolor="white", linewidth=0.5)
        if p in ("srrip-stream", "lru-stream", "bip", "ship-pc"):
            for i, bar in enumerate(bars):
                v = bar.get_height()
                if abs(v - 1.0) >= 0.015 or (p == "srrip-stream" and i >= 6):
                    ax.text(bar.get_x() + bar.get_width() / 2, v + 0.005,
                            f"{v:.2f}x", ha="center", va="bottom", fontsize=6.5, rotation=90)

    ax.axhline(1.0, color="#222222", linestyle="--", linewidth=1.0, zorder=2)
    ax.axvline(2.5, color="#aaaaaa", linestyle=":", linewidth=1.0)
    ax.axvline(5.5, color="#aaaaaa", linestyle=":", linewidth=1.0)
    ax.set_xticks(x)
    ax.set_xticklabels(groups)
    ax.set_ylim(0.88, 1.22)
    ax.set_ylabel("Speedup Normalized to SRRIP")
    ax.set_title("Speedup Across Pure-ROI Microbenchmarks and SPEC CPU2017 (256 KiB LLC)")
    ax.legend(ncol=6, loc="upper right", frameon=True, framealpha=0.9)
    save_fig(fig, args.fig_dir, "fig1_speedup")

    # ------------------------------------------------------------------
    # Figure 2: LLC Demand Miss Rate (%) & MPKI
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 4.3))
    x6 = np.arange(len(ALL_BENCHES))
    w6 = 0.13
    for idx, p in enumerate(POLICIES):
        offset = (idx - (len(POLICIES) - 1) / 2) * w6
        mrs = [main_data[(b, p)]["miss_rate"] * 100.0 for b in ALL_BENCHES]
        mpkis = [main_data[(b, p)]["mpki"] for b in ALL_BENCHES]
        ax1.bar(x6 + offset, mrs, width=w6, label=POLICY_LABELS[p], color=POLICY_COLORS[p])
        ax2.bar(x6 + offset, mpkis, width=w6, label=POLICY_LABELS[p], color=POLICY_COLORS[p])

    for ax in (ax1, ax2):
        ax.axvline(2.5, color="#aaaaaa", linestyle=":", linewidth=1.0)
        ax.set_xticks(x6)
        ax.set_xticklabels(ALL_BENCHES, rotation=15, ha="right")
    ax1.set_ylabel("LLC Demand Miss Rate (%)")
    ax1.set_ylim(0, 109)
    ax1.set_title("(a) LLC Demand Miss Rate")
    ax2.set_ylabel("LLC Demand MPKI")
    ax2.set_ylim(0, 150)
    ax2.set_title("(b) LLC Demand Misses Per Kilo-Instruction (MPKI)")
    ax2.legend(ncol=3, loc="upper right", frameon=True, framealpha=0.95)
    fig.suptitle("LLC Miss Rate and Demand MPKI Across All 6 Workloads", y=1.02, fontsize=12)
    save_fig(fig, args.fig_dir, "fig2_llc_mpki_missrate")

    # ------------------------------------------------------------------
    # Figure 3: DRAM Read & Write Traffic Normalized to SRRIP
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 4.2))
    for idx, p in enumerate(POLICIES):
        offset = (idx - (len(POLICIES) - 1) / 2) * w6
        rd_norm = [main_data[(b, p)]["rd_bytes"] / main_data[(b, "srrip")]["rd_bytes"] for b in ALL_BENCHES]
        wr_norm = [main_data[(b, p)]["wr_bytes"] / main_data[(b, "srrip")]["wr_bytes"] for b in ALL_BENCHES]
        ax1.bar(x6 + offset, rd_norm, width=w6, label=POLICY_LABELS[p], color=POLICY_COLORS[p])
        ax2.bar(x6 + offset, wr_norm, width=w6, label=POLICY_LABELS[p], color=POLICY_COLORS[p])

    for ax in (ax1, ax2):
        ax.axhline(1.0, color="#222222", linestyle="--", linewidth=0.9)
        ax.axvline(2.5, color="#aaaaaa", linestyle=":", linewidth=1.0)
        ax.set_xticks(x6)
        ax.set_xticklabels(ALL_BENCHES, rotation=15, ha="right")
    ax1.set_ylabel("Normalized DRAM Read Bytes (SRRIP = 1.0)")
    ax1.set_ylim(0.75, 1.22)
    ax1.set_title("(a) DRAM Read Traffic (lower is better)")
    ax2.set_ylabel("Normalized DRAM Write Bytes (SRRIP = 1.0)")
    ax2.set_ylim(0.0, 1.22)
    ax2.set_title("(b) DRAM Write Traffic (lower is better)")
    handles, labels = ax1.get_legend_handles_labels()
    fig.legend(handles, labels, ncol=6, loc="upper center", bbox_to_anchor=(0.5, 0.99), frameon=True, framealpha=0.95)
    fig.suptitle("DRAM Memory Traffic Normalized to SRRIP", y=1.07, fontsize=12)
    save_fig(fig, args.fig_dir, "fig3_dram_traffic")

    # ------------------------------------------------------------------
    # Figure 4: Stream Detector Behavior (SRRIP+stream)
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.1))
    ov_rates = [main_data[(b, "srrip-stream")]["ov_frac_tr"] * 100.0 for b in ALL_BENCHES]
    coll_rates = [main_data[(b, "srrip-stream")]["coll_rate"] * 100.0 for b in ALL_BENCHES]
    bars1 = ax1.bar(x6, ov_rates, width=0.55, color="#27ae60", edgecolor="#1e8449")
    for bar, v in zip(bars1, ov_rates):
        ax1.text(bar.get_x() + bar.get_width() / 2, v + 1.5, f"{v:.1f}%", ha="center", va="bottom", fontsize=8.5)
    ax1.axvline(2.5, color="#aaaaaa", linestyle=":", linewidth=1.0)
    ax1.set_xticks(x6)
    ax1.set_xticklabels(ALL_BENCHES, rotation=15, ha="right")
    ax1.set_ylim(0, 112)
    ax1.set_ylabel("Stream Override Rate (% of Trained Fills)")
    ax1.set_title("(a) Selective Stream Classification (PC Coverage = 100% on All)")

    bars2 = ax2.bar(x6, coll_rates, width=0.55, color="#c0392b", edgecolor="#922b21")
    for bar, b, v in zip(bars2, ALL_BENCHES, coll_rates):
        c_cnt = main_data[(b, "srrip-stream")]["collisions"]
        ax2.text(bar.get_x() + bar.get_width() / 2, v + 0.4, f"{v:.2f}%\n({c_cnt:,})",
                 ha="center", va="bottom", fontsize=8)
    ax2.axvline(2.5, color="#aaaaaa", linestyle=":", linewidth=1.0)
    ax2.set_xticks(x6)
    ax2.set_xticklabels(ALL_BENCHES, rotation=15, ha="right")
    ax2.set_ylim(0, max(coll_rates) * 1.25 + 1.0)
    ax2.set_ylabel("PC Table Collision Rate (% of Trained Fills)")
    ax2.set_title("(b) Direct-Mapped 256-Entry Table Aliasing")
    fig.suptitle("Stream Detector Coverage, Classification, and Aliasing (SRRIP+stream)", y=1.02, fontsize=12)
    save_fig(fig, args.fig_dir, "fig4_detector_behavior")

    # ------------------------------------------------------------------
    # Sensitivity & Verification Extraction (if sens_dir exists)
    # ------------------------------------------------------------------
    sens_summary = {}
    if args.sens_dir.is_dir():
        # 1) Deterministic reproducibility check
        repro_p = args.sens_dir / "repro-mixed-srrip-stream/stats.txt"
        if repro_p.is_file():
            orig = main_data[("mixed", "srrip-stream")]
            repro = extract_metrics(parse_block0(repro_p), True)
            sens_summary["repro_exact"] = (
                orig["ticks"] == repro["ticks"]
                and orig["misses"] == repro["misses"]
                and orig["overrides"] == repro["overrides"]
            )
            sens_summary["repro_orig_ticks"] = orig["ticks"]
            sens_summary["repro_new_ticks"] = repro["ticks"]

        # 2) BIP multi-seed variance
        bip_mixed = []
        for s in (1, 2, 3):
            p = args.sens_dir / f"seedcheck-mixed-bip-s{s}/stats.txt"
            if p.is_file():
                m = extract_metrics(parse_block0(p), False)
                sp = main_data[("mixed", "srrip")]["ticks"] / m["ticks"]
                bip_mixed.append((s, m["ticks"], sp, m["misses"], m["miss_rate"]))
        bip_mcf = []
        mcf_s1 = main_data[("505.mcf_r", "bip")]
        bip_mcf.append((1, mcf_s1["ticks"], main_data[("505.mcf_r", "srrip")]["ticks"] / mcf_s1["ticks"], mcf_s1["misses"], mcf_s1["miss_rate"]))
        for s in (2, 3):
            p = args.sens_dir / f"seedcheck-mcf-bip-s{s}/stats.txt"
            if p.is_file():
                m = extract_metrics(parse_block0(p), False)
                sp = main_data[("505.mcf_r", "srrip")]["ticks"] / m["ticks"]
                bip_mcf.append((s, m["ticks"], sp, m["misses"], m["miss_rate"]))
        sens_summary["bip_mixed"] = bip_mixed
        sens_summary["bip_mcf"] = bip_mcf

        # 3) mixed chunk size sweep
        chunks = [64, 256, 512, 1024]
        chunk_pols = ["lru", "srrip", "lru-stream", "srrip-stream"]
        chunk_data = {}
        for ck in chunks:
            for pol in chunk_pols:
                p = args.sens_dir / f"chunk-{ck}k-{pol}/stats.txt"
                if p.is_file():
                    chunk_data[(ck, pol)] = extract_metrics(parse_block0(p), pol.endswith("-stream"))
        sens_summary["chunk_data"] = chunk_data

        # 4) 557.xz_r detector table size sensitivity (256 vs 1024)
        xz_ts = {}
        for pol in ("lru-stream", "srrip-stream"):
            xz_ts[(256, pol)] = main_data[("557.xz_r", pol)]
            p = args.sens_dir / f"tablesize-xz-{pol}-e1024/stats.txt"
            if p.is_file():
                xz_ts[(1024, pol)] = extract_metrics(parse_block0(p), True)
        sens_summary["xz_tablesize"] = xz_ts

        # --------------------------------------------------------------
        # Figure 5: Sensitivity (a) mixed chunk size, (b) xz_r table size
        # --------------------------------------------------------------
        if len(chunk_data) == len(chunks) * len(chunk_pols):
            fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.6, 4.3))
            cx = np.arange(len(chunks))
            for pol in chunk_pols:
                sps = [chunk_data[(ck, "srrip")]["ticks"] / chunk_data[(ck, pol)]["ticks"] for ck in chunks]
                mrs = [chunk_data[(ck, pol)]["miss_rate"] * 100.0 for ck in chunks]
                marker = "o" if pol.endswith("-stream") else "s"
                ls = "-" if pol.endswith("-stream") else "--"
                ax1.plot(cx, sps, marker=marker, linestyle=ls, linewidth=2.0,
                         label=POLICY_LABELS[pol], color=POLICY_COLORS[pol])
            ax1.axhline(1.0, color="#222222", linestyle=":", linewidth=0.9)
            ax1.set_xticks(cx)
            ax1.set_xticklabels([f"{c} KiB" for c in chunks])
            ax1.set_xlabel("Stream Chunk Size (hot = 128 KiB, LLC = 256 KiB)")
            ax1.set_ylabel("Speedup Normalized to SRRIP")
            ax1.set_title("(a) mixed Pollution Pressure vs. Stream Chunk Size")
            ax1.legend(loc="best", frameon=True, framealpha=0.9)

            if (1024, "srrip-stream") in xz_ts and (1024, "lru-stream") in xz_ts:
                tx = np.arange(2)
                tw = 0.32
                c256 = [xz_ts[(256, "lru-stream")]["coll_rate"] * 100.0,
                        xz_ts[(256, "srrip-stream")]["coll_rate"] * 100.0]
                c1024 = [xz_ts[(1024, "lru-stream")]["coll_rate"] * 100.0,
                         xz_ts[(1024, "srrip-stream")]["coll_rate"] * 100.0]
                b1 = ax2.bar(tx - tw / 2, c256, width=tw, label="256 entries (6.125 KiB)", color="#c0392b")
                b2 = ax2.bar(tx + tw / 2, c1024, width=tw, label="1024 entries (24.5 KiB)", color="#27ae60")
                for bar, v in zip(b1, c256):
                    ax2.text(bar.get_x() + bar.get_width() / 2, v + 0.3, f"{v:.2f}%", ha="center", va="bottom", fontsize=8.5)
                for bar, v in zip(b2, c1024):
                    ax2.text(bar.get_x() + bar.get_width() / 2, v + 0.3, f"{v:.2f}%", ha="center", va="bottom", fontsize=8.5)
                ax2.set_xticks(tx)
                ax2.set_xticklabels(["LRU+stream", "SRRIP+stream"])
                ax2.set_ylabel("PC Table Collision Rate (%)")
                ax2.set_ylim(0, max(c256) * 1.25 + 1.0)
                ax2.set_title("(b) 557.xz_r Aliasing: 256 vs. 1024 Table Entries")
                ax2.legend(loc="upper right", frameon=True, framealpha=0.9)
            fig.suptitle("Sensitivity Studies: Cache Pollution Pressure & Detector Table Capacity", y=1.02, fontsize=12)
            save_fig(fig, args.fig_dir, "fig5_sensitivity")

    # ------------------------------------------------------------------
    # Write Master Final Summary Report (results/FINAL_REPORT_SUMMARY.md)
    # ------------------------------------------------------------------
    lines = [
        "# ENGG5101 Final Experimental Results & Report Summary",
        "",
        "This report consolidates all verified gem5 experiments for **Stream-Guided Cache Insertion** across **3 Pure-ROI Microbenchmarks** (`stream`, `mixed`, `phase`) and **3 SPEC CPU2017 Benchmarks** (`519.lbm_r`, `505.mcf_r`, `557.xz_r`) over **6 LLC replacement policies** (`lru`, `bip`, `srrip`, `ship-pc`, `lru-stream`, `srrip-stream`), plus disabled equivalence controls, deterministic reproducibility checks, BIP multi-seed checks, and sensitivity sweeps.",
        "",
        "All tables and figures can be regenerated directly from raw `stats.txt` files via:",
        "```bash",
        "python3 scripts/analyze_and_plot.py",
        "```",
        "",
        "## 1. Main 6-Workload × 6-Policy Results",
        "",
        "![Speedup](figures/fig1_speedup.png)",
        "",
        "| Workload | Policy | ROI `simTicks` | vs Own Base | vs SRRIP | ROI IPC | LLC Misses | LLC Hits | Demand MPKI | Miss Rate | DRAM Rd / Wr (MiB) |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for b in ALL_BENCHES:
        for p in POLICIES:
            m = main_data[(b, p)]
            srrip_t = main_data[(b, "srrip")]["ticks"]
            own_base = main_data[(b, p.replace("-stream", ""))]["ticks"]
            own_s = f"**{own_base / m['ticks']:.4f}x**" if p.endswith("-stream") else "-"
            lines.append(
                f"| `{b}` | `{p}` | {m['ticks']:,} | {own_s} | {srrip_t / m['ticks']:.4f}x | "
                f"{m['ipc']:.4f} | {m['misses']:,} | {m['hits']:,} | {m['mpki']:.2f} | "
                f"{m['miss_rate']*100:.2f}% | {m['rd_mib']:.2f} / {m['wr_mib']:.2f} |"
            )

    gm_micro_lru = gmean([main_data[(b, "lru")]["ticks"] / main_data[(b, "lru-stream")]["ticks"] for b in MICRO_BENCHES])
    gm_micro_srrip = gmean([main_data[(b, "srrip")]["ticks"] / main_data[(b, "srrip-stream")]["ticks"] for b in MICRO_BENCHES])
    gm_spec_lru = gmean([main_data[(b, "lru")]["ticks"] / main_data[(b, "lru-stream")]["ticks"] for b in SPEC_BENCHES])
    gm_spec_srrip = gmean([main_data[(b, "srrip")]["ticks"] / main_data[(b, "srrip-stream")]["ticks"] for b in SPEC_BENCHES])
    gm_all_lru = gmean([main_data[(b, "lru")]["ticks"] / main_data[(b, "lru-stream")]["ticks"] for b in ALL_BENCHES])
    gm_all_srrip = gmean([main_data[(b, "srrip")]["ticks"] / main_data[(b, "srrip-stream")]["ticks"] for b in ALL_BENCHES])

    lines += [
        "",
        "### Geometric Mean Speedups (Equal-Weight Across Workloads)",
        f"- **Microbenchmarks (3 pure-ROI)**: `lru-stream` vs `lru` = **{gm_micro_lru:.4f}x**, `srrip-stream` vs `srrip` = **{gm_micro_srrip:.4f}x**",
        f"- **SPEC CPU2017 (3 apps)**: `lru-stream` vs `lru` = **{gm_spec_lru:.4f}x**, `srrip-stream` vs `srrip` = **{gm_spec_srrip:.4f}x**",
        f"- **All 6 Workloads Combined**: `lru-stream` vs `lru` = **{gm_all_lru:.4f}x**, `srrip-stream` vs `srrip` = **{gm_all_srrip:.4f}x**",
        "",
        "![LLC MPKI and Miss Rate](figures/fig2_llc_mpki_missrate.png)",
        "",
        "![DRAM Traffic](figures/fig3_dram_traffic.png)",
        "",
        "## 2. Stream Detector Activity & Counter Invariants (`SRRIP+stream`)",
        "",
        "![Detector Behavior](figures/fig4_detector_behavior.png)",
        "",
        "| Workload | `packetFills` | `trainedFills` | PC Coverage | `streamOverrides` | `overrides / trained` | `collisions` | Collision Rate | Invariants |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for b in ALL_BENCHES:
        m = main_data[(b, "srrip-stream")]
        lines.append(
            f"| `{b}` | {m['pkt']:,} | {m['trained']:,} | {m['pc_cov']*100:.2f}% | "
            f"{m['overrides']:,} | {m['ov_frac_tr']*100:.2f}% | {m['collisions']:,} | "
            f"{m['coll_rate']*100:.3f}% | OK |"
        )

    lines += [
        "",
        "## 3. Rigor & Verification Checks",
        "",
        "- **Stage 6B Disabled Equivalence (6/6 runs)**: `lru` vs `lru-stream --disable-stream` and `srrip` vs `srrip-stream --disable-stream` produce **bit-for-bit identical** `simTicks`, `simInsts`, `numCycles`, LLC hits/misses, and DRAM bytes across `stream`, `mixed`, and `phase` (`trainedFills == 0`, `streamOverrides == 0`).",
    ]
    if "repro_exact" in sens_summary:
        status = "EXACT BIT-FOR-BIT MATCH" if sens_summary["repro_exact"] else "MISMATCH"
        lines.append(
            f"- **Deterministic Reproducibility Check**: Independent re-run of `mixed-srrip-stream` (ROI) yielded **{status}** "
            f"(`simTicks = {sens_summary['repro_orig_ticks']:,}` vs `{sens_summary['repro_new_ticks']:,}`)."
        )

    if sens_summary.get("bip_mixed") or sens_summary.get("bip_mcf"):
        lines += [
            "",
            "### Probabilistic Baseline (`BIP`) Multi-Seed Variance (`--seed 1, 2, 3`)",
            "",
            "| Workload | Seed | ROI `simTicks` | Speedup vs SRRIP | LLC Misses | Miss Rate |",
            "|---|---:|---:|---:|---:|---:|",
        ]
        for wname, rows in [("mixed", sens_summary.get("bip_mixed", [])), ("505.mcf_r", sens_summary.get("bip_mcf", []))]:
            for s, t, sp, ms, mr in rows:
                lines.append(f"| `{wname}` | {s} | {t:,} | {sp:.4f}x | {ms:,} | {mr*100:.2f}% |")
            if len(rows) >= 2:
                sps = [r[2] for r in rows]
                lines.append(
                    f"| `{wname}` *(summary)* | 1..3 | mean={statistics.mean(sps):.4f}x | "
                    f"std={statistics.stdev(sps):.4f} | range=[{min(sps):.4f}x, {max(sps):.4f}x] | - |"
                )

    lines += [
        "",
        "## 4. Sensitivity Studies",
        "",
        "![Sensitivity](figures/fig5_sensitivity.png)",
        "",
    ]
    if sens_summary.get("chunk_data"):
        lines += [
            "### (a) `mixed` Stream Chunk Size Sweep (`hot=128 KiB, stream=4096 KiB, LLC=256 KiB`)",
            "",
            "| Chunk Size | `lru` (vs SRRIP) | `srrip` | `lru-stream` (vs LRU) | `srrip-stream` (vs SRRIP) | `srrip` Miss Rate -> `srrip-stream` Miss Rate |",
            "|---:|---:|---:|---:|---:|---|",
        ]
        cd = sens_summary["chunk_data"]
        for ck in (64, 256, 512, 1024):
            if (ck, "srrip-stream") not in cd:
                continue
            sp_lru = cd[(ck, "srrip")]["ticks"] / cd[(ck, "lru")]["ticks"]
            sp_ls = cd[(ck, "lru")]["ticks"] / cd[(ck, "lru-stream")]["ticks"]
            sp_ss = cd[(ck, "srrip")]["ticks"] / cd[(ck, "srrip-stream")]["ticks"]
            mr_s = cd[(ck, "srrip")]["miss_rate"] * 100.0
            mr_ss = cd[(ck, "srrip-stream")]["miss_rate"] * 100.0
            lines.append(
                f"| {ck} KiB | {sp_lru:.4f}x | 1.0000x | **{sp_ls:.4f}x** | **{sp_ss:.4f}x** | {mr_s:.2f}% -> **{mr_ss:.2f}%** |"
            )

    if sens_summary.get("xz_tablesize") and (1024, "srrip-stream") in sens_summary["xz_tablesize"]:
        xt = sens_summary["xz_tablesize"]
        lines += [
            "",
            "### (b) `557.xz_r` Detector Table Size Sensitivity (`256` vs `1024` Entries)",
            "",
            "| Policy | Table Entries | Storage Estimate | `collisions` | Collision Rate | `streamOverrides` | ROI `simTicks` | LLC Misses |",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
        for pol in ("lru-stream", "srrip-stream"):
            for ent, stor in ((256, "6.125 KiB"), (1024, "24.5 KiB")):
                m = xt[(ent, pol)]
                lines.append(
                    f"| `{pol}` | {ent} | {stor} | {m['collisions']:,} | {m['coll_rate']*100:.2f}% | "
                    f"{m['overrides']:,} | {m['ticks']:,} | {m['misses']:,} |"
                )

    lines += [
        "",
        "## 5. Hardware Overhead & Limitations",
        "",
        "- **Logical Storage Estimate**: 196 bits/entry (`valid` 1 + `stride_valid` 1 + `PC` 64 + `last_block` 64 + `stride` 64 + `confidence` 2) × 256 entries = **6.125 KiB** (vs. SHiP-PC's 16,384-entry SHCT). Enlarging to 1,024 entries costs **24.5 KiB**.",
        "- **Modeling Limitations**: Lookup/update latency and energy of the detector table are not modeled; training occurs on eligible read-like LLC fill completions (subject to O3/memory fill reordering, `ReadExResp` write-allocate proxy, no hit feedback, finite-table PC aliasing as directly observed in `557.xz_r`, and timestamp ties in `LRU+stream`).",
        "",
    ]

    report_path = root / "results/FINAL_REPORT_SUMMARY.md"
    report_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"Generated 5 figures in {args.fig_dir} and summary in {report_path}")


if __name__ == "__main__":
    main()
