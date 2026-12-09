#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Build per-folder Pareto fronts and plot LLVM pass-presence histograms.

Counting rule
-------------
- A pass contributes at most once per selected solution.
- Pass ID 87 is ignored.
- Length groups are 10-19, 20-29, and >=30 passes.

Common usage
------------
Legacy single-benchmark plot:

  python analysis/plot_pass_histograms.py \
      --roots results/pareto_fronts/eembc/MNSGA-II \
              results/pareto_fronts/eembc/MMOCell \
              results/pareto_fronts/eembc/MGA \
              results/pareto_fronts/eembc/1-Pass_2-PBC \
              results/pareto_fronts/eembc/1-Pass_SBX \
              results/pareto_fronts/eembc/5-Pass_SBX \
              results/pareto_fronts/eembc/5-Pass_2-PBC \
      --out outputs/figures/pass_histograms/eembc.pdf \
      --csv outputs/figures/pass_histograms/eembc_lenbins.csv

Paper-oriented visibility variants for EEMBC + PolyBench (Fig. 8 of the paper is
paper_pass_hist_ranked_combined.pdf; PolyBench bars are hatched so that both
benchmarks can be told apart in black and white):

  python analysis/plot_pass_histograms.py --paper-variants
"""

from __future__ import annotations

import argparse
import ast
import os
import sys
from collections import Counter, OrderedDict
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Tuple

os.environ.setdefault("XDG_CACHE_HOME", "/tmp")
os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib")

try:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    import pandas as pd
except ModuleNotFoundError as exc:
    print(
        "ERROR: missing Python plotting/data dependency "
        f"'{exc.name}'. Activate an environment with matplotlib, numpy and pandas "
        "(for example: conda activate tfm).",
        file=sys.stderr,
    )
    raise SystemExit(1) from exc


# ---------------------- Pass dictionary ------------------------------------
ALL_PASSES = [
    "-tti", "-tbaa", "-scoped-noalias", "-assumption-cache-tracker", "-targetlibinfo", "-verify",
    "-ee-instrument", "-simplifycfg", "-domtree", "-sroa", "-early-cse", "-lower-expect",
    "-profile-summary-info", "-forceattrs", "-inferattrs", "-callsite-splitting", "-ipsccp",
    "-called-value-propagation", "-attributor", "-globalopt", "-mem2reg", "-deadargelim",
    "-basicaa", "-aa", "-loops", "-lazy-branch-prob", "-lazy-block-freq", "-opt-remark-emitter",
    "-instcombine", "-basiccg", "-globals-aa", "-prune-eh", "-inline", "-functionattrs",
    "-argpromotion", "-memoryssa", "-early-cse-memssa", "-speculative-execution", "-lazy-value-info",
    "-jump-threading", "-correlated-propagation", "-aggressive-instcombine", "-libcalls-shrinkwrap",
    "-branch-prob", "-block-freq", "-pgo-memop-opt", "-tailcallelim", "-reassociate",
    "-loop-simplify", "-lcssa-verification", "-lcssa", "-scalar-evolution", "-loop-rotate", "-licm",
    "-loop-unswitch", "-indvars", "-loop-idiom", "-loop-deletion", "-loop-unroll", "-mldst-motion",
    "-phi-values", "-memdep", "-gvn", "-memcpyopt", "-sccp", "-demanded-bits", "-bdce", "-dse",
    "-postdomtree", "-adce", "-barrier", "-elim-avail-extern", "-rpo-functionattrs", "-globaldce",
    "-float2int", "-loop-accesses", "-loop-distribute", "-loop-vectorize", "-loop-load-elim",
    "-slp-vectorizer", "-transform-warning", "-alignment-from-assumptions", "-strip-dead-prototypes",
    "-constmerge", "-loop-sink", "-instsimplify", "-div-rem-pairs", "",
]

IGNORE_IDS = {87}

LEN_BINS = OrderedDict([
    ("10-19", lambda n: 10 <= n <= 19),
    ("20-29", lambda n: 20 <= n <= 29),
    (">=30", lambda n: n >= 30),
])
BIN_LABELS = list(LEN_BINS.keys())
BIN_DISPLAY = {"10-19": "10-19", "20-29": "20-29", ">=30": ">=30"}

EEMBC_ROOTS = [
    "results/pareto_fronts/eembc/MNSGA-II",
    "results/pareto_fronts/eembc/MMOCell",
    "results/pareto_fronts/eembc/MGA",
    "results/pareto_fronts/eembc/1-Pass_2-PBC",
    "results/pareto_fronts/eembc/1-Pass_SBX",
    "results/pareto_fronts/eembc/5-Pass_SBX",
    "results/pareto_fronts/eembc/5-Pass_2-PBC",
]

POLYBENCH_ROOTS = [
    "results/pareto_fronts/polybench/MNSGA-II",
    "results/pareto_fronts/polybench/MMOCell",
    "results/pareto_fronts/polybench/MGA",
    "results/pareto_fronts/polybench/1-Pass_2-PBC",
    "results/pareto_fronts/polybench/1-Pass_SBX",
    "results/pareto_fronts/polybench/5-Pass_SBX",
    "results/pareto_fronts/polybench/5-Pass_2-PBC",
]

EEMBC_COLORS = ["#006D2C", "#31A354", "#A1D99B"]
POLYBENCH_COLORS = ["#08519C", "#3182BD", "#9ECAE1"]
POLYBENCH_HATCH = "//////"


@dataclass
class PresenceSummary:
    name: str
    presence: dict[str, Counter]
    bin_solution_counts: dict[str, int]
    total_seen: Counter
    total_selected: int
    out_of_bin: int


# ---------------------- Helpers --------------------------------------------
def pass_name(idx: int) -> str:
    if 0 <= idx < len(ALL_PASSES):
        nm = ALL_PASSES[idx].strip()
        return nm if nm else "NONE"
    return f"UNKNOWN_{idx}"


def parse_pass_tuple(line: str) -> list[int]:
    line = line.strip()
    if not line:
        return []
    obj = ast.literal_eval(line)
    if isinstance(obj, (list, tuple)):
        return [int(x) for x in obj]
    return [int(obj)]


def load_metrics_mean(path: Path) -> Optional[Tuple[float, int]]:
    try:
        with path.open("r", encoding="utf-8", errors="ignore") as f:
            lines = [ln.strip() for ln in f if ln.strip() != ""]
        if len(lines) < 2:
            return None

        first = lines[0]
        try:
            length = int(first)
        except ValueError:
            try:
                seq = ast.literal_eval(first)
            except Exception:
                return None
            if not isinstance(seq, (list, tuple)):
                return None
            length = len(seq)

        fits = np.array([float(x) for x in lines[1:]], dtype=float)
        if fits.size == 0 or np.any(~np.isfinite(fits)):
            return None

        return float(fits.mean()), int(length)
    except Exception:
        return None


def length_bin(length: int) -> Optional[str]:
    for label, predicate in LEN_BINS.items():
        if predicate(length):
            return label
    return None


def llvm_order() -> list[str]:
    order = []
    seen = set()
    for idx in range(len(ALL_PASSES)):
        name = pass_name(idx)
        if name not in seen:
            order.append(name)
            seen.add(name)
    return order


def bin_display(bin_label: str) -> str:
    return BIN_DISPLAY.get(bin_label, bin_label)


def pareto_front_indices(F: np.ndarray) -> np.ndarray:
    if F.size == 0:
        return np.array([], dtype=int)
    P = np.asarray(F, float).reshape(-1, 2).copy()
    P[:, 1] = np.rint(P[:, 1])
    idx = np.lexsort((P[:, 1], P[:, 0]))
    sorted_points = P[idx]
    keep = np.zeros(len(sorted_points), dtype=bool)
    best_len = np.inf
    for i, (_, length) in enumerate(sorted_points):
        if length < best_len:
            keep[i] = True
            best_len = length
    return idx[keep]


def configure_plot_style() -> None:
    plt.rcParams.update({
        "font.family": "serif",
        "font.serif": ["Times New Roman", "Nimbus Roman", "Times", "TeX Gyre Termes", "DejaVu Serif"],
        "font.size": 7,
        "axes.linewidth": 0.6,
        "axes.labelsize": 7,
        "legend.fontsize": 5.5,
        "legend.title_fontsize": 5.8,
        "xtick.labelsize": 5.6,
        "ytick.labelsize": 6,
        "xtick.major.width": 0.5,
        "ytick.major.width": 0.5,
        "pdf.use14corefonts": True,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "ps.useafm": True,
        "savefig.dpi": 300,
        "hatch.linewidth": 0.3,
    })


def ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


# ---------------------- Core pipeline ---------------------------------------
def collect_selected_solutions(roots: list[Path]) -> list[tuple[list[int], int]]:
    selected: list[tuple[list[int], int]] = []
    for root in roots:
        lfile = root / "l_passes_pareto.out"
        if not lfile.is_file():
            print(f"[WARN] Missing {lfile}, skipping folder.", file=sys.stderr)
            continue

        pass_lines: list[list[int]] = []
        with lfile.open("r", encoding="utf-8") as f:
            for line in f:
                pass_lines.append(parse_pass_tuple(line) if line.strip() else [])

        metrics: list[tuple[float, int]] = []
        have: list[bool] = []
        for i in range(len(pass_lines)):
            metrics_file = None
            for ext in (".out", ".data"):
                candidate = root / f"m_{i}{ext}"
                if candidate.is_file():
                    metrics_file = candidate
                    break
            if metrics_file is None:
                metrics.append((np.inf, 0))
                have.append(False)
                continue

            rec = load_metrics_mean(metrics_file)
            if rec is None:
                metrics.append((np.inf, 0))
                have.append(False)
                continue
            metrics.append(rec)
            have.append(True)

        rows = [(i, mean_fit, length) for i, (mean_fit, length) in enumerate(metrics) if have[i]]
        if not rows:
            print(f"[WARN] No valid m_i files in {root}", file=sys.stderr)
            continue

        idxs, fit, leng = zip(*rows)
        objective_matrix = np.column_stack([np.array(fit, float), np.array(leng, float)])

        for j in pareto_front_indices(objective_matrix):
            line_idx = idxs[j]
            selected.append((pass_lines[line_idx], int(round(leng[j]))))
    return selected


def build_presence_summary(name: str, selected: list[tuple[list[int], int]]) -> PresenceSummary:
    presence = {label: Counter() for label in BIN_LABELS}
    bin_solution_counts = {label: 0 for label in BIN_LABELS}
    total_seen = Counter()
    out_of_bin = 0

    for passes_vec, length in selected:
        bin_label = length_bin(length)
        if bin_label is None:
            out_of_bin += 1
            continue

        bin_solution_counts[bin_label] += 1
        for pid in set(pid for pid in passes_vec if pid not in IGNORE_IDS):
            pname = pass_name(pid)
            presence[bin_label][pname] += 1
            total_seen[pname] += 1

    if not selected or not total_seen:
        raise RuntimeError(f"No selected solutions to plot for {name} after filtering/bins.")

    return PresenceSummary(
        name=name,
        presence=presence,
        bin_solution_counts=bin_solution_counts,
        total_seen=total_seen,
        total_selected=len(selected),
        out_of_bin=out_of_bin,
    )


def dataframe_for_passes(summary: PresenceSummary, pass_order: list[str]) -> pd.DataFrame:
    df = pd.DataFrame(0, index=pass_order, columns=BIN_LABELS, dtype=int)
    for bin_label in BIN_LABELS:
        for pname, count in summary.presence[bin_label].items():
            if pname in df.index:
                df.loc[pname, bin_label] = count
    return df


def union_llvm_pass_order(summaries: list[PresenceSummary]) -> list[str]:
    seen = set()
    for summary in summaries:
        seen.update(summary.total_seen.keys())

    ordered = [name for name in llvm_order() if name in seen]
    extras = sorted(seen.difference(ordered))
    return ordered + extras


def ranked_pass_order(
    summaries: list[PresenceSummary],
    min_total: int = 0,
    top: int = 0,
) -> tuple[list[str], Counter]:
    totals = Counter()
    for summary in summaries:
        totals.update(summary.total_seen)

    llvm_pos = {name: i for i, name in enumerate(llvm_order())}
    ordered = sorted(
        totals.keys(),
        key=lambda name: (-totals[name], llvm_pos.get(name, 10_000), name),
    )
    if min_total > 0:
        ordered = [name for name in ordered if totals[name] >= min_total]
    if top > 0:
        ordered = ordered[:top]
    return ordered, totals


def write_combined_csv(
    summaries: list[PresenceSummary],
    pass_order: list[str],
    csv_path: Path,
) -> None:
    combined = pd.DataFrame(index=pass_order)
    for summary in summaries:
        df = dataframe_for_passes(summary, pass_order)
        for bin_label in BIN_LABELS:
            combined[f"{summary.name}_{bin_label}"] = df[bin_label]
        combined[f"{summary.name}_total"] = df.sum(axis=1)
    combined["combined_total"] = combined[
        [f"{summary.name}_total" for summary in summaries]
    ].sum(axis=1)
    ensure_parent(csv_path)
    combined.to_csv(csv_path)
    print(f"Saved CSV: {csv_path}")


# ---------------------- Reporting ------------------------------------------
def print_summary_table(summary: PresenceSummary, pass_order: list[str]) -> None:
    df = dataframe_for_passes(summary, pass_order)

    print(f"\n=== {summary.name} ===")
    print(f"Total selected PF solutions: {summary.total_selected}")
    if summary.out_of_bin:
        print(f"Solutions outside configured length bins: {summary.out_of_bin}")

    print("Solutions per length group:")
    for bin_label in BIN_LABELS:
        count = summary.bin_solution_counts[bin_label]
        share = 100.0 * count / summary.total_selected if summary.total_selected else 0.0
        print(f"  {bin_label:>5s}: {count:6d} ({share:6.2f}%)")

    print("Pass presence by group (count and % within group):")
    header = (
        f"{'Pass':35s} "
        f"{'10-19':>8s} {'%':>7s} "
        f"{'20-29':>8s} {'%':>7s} "
        f"{'>=30':>8s} {'%':>7s} "
        f"{'total':>8s}"
    )
    print(header)
    for pname in pass_order:
        counts = [int(df.at[pname, bin_label]) for bin_label in BIN_LABELS]
        pcts = []
        for count, bin_label in zip(counts, BIN_LABELS):
            denom = summary.bin_solution_counts[bin_label]
            pcts.append(100.0 * count / denom if denom else 0.0)
        print(
            f"{pname:35s} "
            f"{counts[0]:8d} {pcts[0]:7.2f} "
            f"{counts[1]:8d} {pcts[1]:7.2f} "
            f"{counts[2]:8d} {pcts[2]:7.2f} "
            f"{sum(counts):8d}"
        )


def print_ranked_report(pass_order: list[str], totals: Counter, summaries: list[PresenceSummary]) -> None:
    all_passes = set()
    for summary in summaries:
        all_passes.update(summary.total_seen.keys())
    removed = len(all_passes.difference(pass_order))

    print("\n=== Ranked/filtering criterion ===")
    print(f"Passes kept: {len(pass_order)}")
    print(f"Passes removed from the ranked figure: {removed}")
    print("Ranking criterion: descending total pass presence across benchmarks and length groups.")
    print(f"{'rank':>4s} {'Pass':35s} {'combined total':>15s}")
    for rank, pname in enumerate(pass_order, start=1):
        print(f"{rank:4d} {pname:35s} {int(totals[pname]):15d}")


# ---------------------- Plotting -------------------------------------------
def draw_stacked_bars(
    ax: plt.Axes,
    df: pd.DataFrame,
    x_positions: np.ndarray,
    width: float,
    colors: list[str],
    label_prefix: Optional[str] = None,
    hatch: Optional[str] = None,
) -> None:
    bottoms = np.zeros(len(df), dtype=float)
    for color, bin_label in zip(colors, BIN_LABELS):
        values = df[bin_label].to_numpy(dtype=float)
        display = bin_display(bin_label)
        label = f"{label_prefix} {display}" if label_prefix else display
        ax.bar(
            x_positions,
            values,
            width=width,
            bottom=bottoms,
            color=color,
            edgecolor="0.15" if hatch else "white",
            linewidth=0.15,
            hatch=hatch,
            label=label,
        )
        bottoms += values


def format_count_axis(ax: plt.Axes) -> None:
    ax.set_axisbelow(True)
    ax.grid(axis="y", linestyle="--", linewidth=0.35, alpha=0.55)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.tick_params(axis="both", length=2.5, pad=1.5)


def academic_legend(ax: plt.Axes, *args, **kwargs):
    kwargs.setdefault("frameon", True)
    kwargs.setdefault("fancybox", False)
    kwargs.setdefault("framealpha", 0.95)
    kwargs.setdefault("facecolor", "white")
    kwargs.setdefault("edgecolor", "0.35")
    legend = ax.legend(*args, **kwargs)
    legend.get_frame().set_linewidth(0.45)
    return legend


def ordered_combined_legend(ax: plt.Axes):
    handles, labels = ax.get_legend_handles_labels()
    by_label = dict(zip(labels, handles))
    ordered_labels = []
    for bin_label in BIN_LABELS:
        ordered_labels.append(f"EEMBC {bin_display(bin_label)}")
        ordered_labels.append(f"PolyBench {bin_display(bin_label)}")
    ordered_labels = [label for label in ordered_labels if label in by_label]
    ordered_handles = [by_label[label] for label in ordered_labels]

    # Matplotlib fills multi-column legends by column. This interleaved order
    # renders visually as one EEMBC row followed by one PolyBench row.
    return academic_legend(
        ax,
        ordered_handles,
        ordered_labels,
        title="Benchmark and solution length",
        ncol=3,
        loc="upper right",
        columnspacing=0.9,
        handlelength=1.2,
        borderpad=0.35,
        labelspacing=0.45,
    )


def save_figure(fig: plt.Figure, out_path: Path) -> None:
    ensure_parent(out_path)
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved figure: {out_path}")


def plot_single_histogram(
    summary: PresenceSummary,
    pass_order: list[str],
    out_path: Optional[Path],
    csv_path: Optional[Path],
) -> None:
    df = dataframe_for_passes(summary, pass_order)
    if csv_path:
        ensure_parent(csv_path)
        df.to_csv(csv_path)
        print(f"Saved CSV: {csv_path}")

    fig_w = max(7.16, min(18.0, 0.18 * len(pass_order)))
    fig, ax = plt.subplots(figsize=(fig_w, 3.2))
    x = np.arange(len(pass_order))
    draw_stacked_bars(ax, df, x, 0.82, EEMBC_COLORS)
    format_count_axis(ax)
    ax.set_ylabel("# PF solutions")
    ax.set_xlabel("")
    ax.set_xticks(x)
    ax.set_xticklabels(pass_order, rotation=68, ha="right", rotation_mode="anchor")
    academic_legend(
        ax,
        title="Solution length",
        ncol=3,
        loc="upper right",
        borderpad=0.35,
        columnspacing=0.9,
    )
    fig.subplots_adjust(left=0.07, right=0.995, top=0.95, bottom=0.42)

    if out_path:
        save_figure(fig, out_path)
    else:
        plt.show()
        plt.close(fig)


def plot_stacked_subfigures(
    eembc: PresenceSummary,
    polybench: PresenceSummary,
    pass_order: list[str],
    out_path: Path,
) -> None:
    summaries = [eembc, polybench]
    colors = [EEMBC_COLORS, POLYBENCH_COLORS]
    labels = [
        f"(a) EEMBC, {eembc.total_selected} PF solutions",
        f"(b) PolyBench, {polybench.total_selected} PF solutions",
    ]
    dfs = [dataframe_for_passes(summary, pass_order) for summary in summaries]
    ymax = max(float(df.sum(axis=1).max()) for df in dfs)

    fig, axes = plt.subplots(2, 1, figsize=(7.16, 4.0), sharex=True)
    x = np.arange(len(pass_order))
    for ax, df, color_set, panel_label in zip(axes, dfs, colors, labels):
        draw_stacked_bars(ax, df, x, 0.82, color_set)
        format_count_axis(ax)
        ax.set_ylim(0, ymax * 1.12)
        ax.set_ylabel("# PF sol.")
        ax.text(
            0.01,
            0.91,
            panel_label,
            transform=ax.transAxes,
            ha="left",
            va="top",
            fontsize=7,
            fontweight="bold",
        )

    axes[0].tick_params(axis="x", which="both", bottom=False, labelbottom=False)
    academic_legend(
        axes[0],
        title="Solution length",
        ncol=3,
        loc="upper right",
        borderpad=0.35,
        columnspacing=0.9,
    )
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(
        pass_order,
        rotation=68,
        ha="right",
        rotation_mode="anchor",
        fontsize=5.8,
    )
    axes[1].set_xlabel("")
    fig.subplots_adjust(left=0.075, right=0.995, top=0.98, bottom=0.43, hspace=0.07)
    save_figure(fig, out_path)


def plot_combined_grouped(
    eembc: PresenceSummary,
    polybench: PresenceSummary,
    pass_order: list[str],
    out_path: Path,
    ranked: bool = False,
) -> None:
    eembc_df = dataframe_for_passes(eembc, pass_order)
    poly_df = dataframe_for_passes(polybench, pass_order)
    ymax = max(float(eembc_df.sum(axis=1).max()), float(poly_df.sum(axis=1).max()))

    height = 3.25 if not ranked else 3.15
    bottom = 0.42 if not ranked else 0.36
    fig, ax = plt.subplots(figsize=(7.16, 1))

    x = np.arange(len(pass_order))
    width = 0.38 if len(pass_order) > 50 else 0.34

    draw_stacked_bars(ax, eembc_df, x - width / 2, width, EEMBC_COLORS, "EEMBC")
    draw_stacked_bars(ax, poly_df, x + width / 2, width, POLYBENCH_COLORS, "PolyBench", POLYBENCH_HATCH)
    format_count_axis(ax)
    ax.set_ylim(0, ymax * 1.18)
    ax.set_ylabel("# PF solutions")
    ax.set_xlabel("")
    ax.set_xticks(x)
    ax.set_xticklabels(
        pass_order,
        rotation=68,
        ha="right",
        rotation_mode="anchor",
        fontsize=6.2 if ranked else 5.5,
    )
    ordered_combined_legend(ax)
    # fig.tight_layout()
    fig.subplots_adjust(left=0.075, right=0.995, top=0.96, bottom=bottom)
    save_figure(fig, out_path)


def run_paper_variants(args: argparse.Namespace) -> None:
    out_dir = Path(args.out_dir)
    eembc_roots = [Path(p) for p in args.eembc_roots]
    poly_roots = [Path(p) for p in args.polybench_roots]

    print("Collecting EEMBC Pareto-front solutions...")
    eembc = build_presence_summary("EEMBC", collect_selected_solutions(eembc_roots))
    print("Collecting PolyBench Pareto-front solutions...")
    polybench = build_presence_summary("PolyBench", collect_selected_solutions(poly_roots))

    full_order = union_llvm_pass_order([eembc, polybench])
    ranked_order, ranked_totals = ranked_pass_order(
        [eembc, polybench],
        min_total=args.ranked_min_total,
        top=args.ranked_top,
    )

    print_summary_table(eembc, full_order)
    print_summary_table(polybench, full_order)
    print_ranked_report(ranked_order, ranked_totals, [eembc, polybench])

    write_combined_csv([eembc, polybench], full_order, out_dir / "paper_pass_presence_full.csv")
    write_combined_csv([eembc, polybench], ranked_order, out_dir / "paper_pass_presence_ranked.csv")

    plot_stacked_subfigures(
        eembc,
        polybench,
        full_order,
        out_dir / "paper_pass_hist_subfigures.pdf",
    )
    plot_combined_grouped(
        eembc,
        polybench,
        full_order,
        out_dir / "paper_pass_hist_combined.pdf",
    )
    plot_stacked_subfigures(
        eembc,
        polybench,
        ranked_order,
        out_dir / "paper_pass_hist_ranked_subfigures.pdf",
    )
    plot_combined_grouped(
        eembc,
        polybench,
        ranked_order,
        out_dir / "paper_pass_hist_ranked_combined.pdf",
        ranked=True,
    )


# ---------------------- CLI -------------------------------------------------
def main() -> None:
    configure_plot_style()

    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--roots",
        nargs="+",
        default=None,
        help="One or more folders, each with l_passes_pareto.out and m_<i>.(out|data).",
    )
    ap.add_argument("--out", default="fig_pass_lenbins.pdf", help="Output figure path for legacy mode.")
    ap.add_argument("--csv", default="pass_presence_lenbins.csv", help="Output CSV path for legacy mode.")
    ap.add_argument("--top", type=int, default=0, help="Legacy mode: plot only the first K passes in LLVM order.")
    ap.add_argument(
        "--paper-variants",
        action="store_true",
        help="Generate the EEMBC/PolyBench paper visibility variants.",
    )
    ap.add_argument("--out-dir", default="outputs/figures/pass_histograms", help="Output directory for --paper-variants.")
    ap.add_argument("--eembc-roots", nargs="+", default=EEMBC_ROOTS, help="EEMBC roots for --paper-variants.")
    ap.add_argument(
        "--polybench-roots",
        nargs="+",
        default=POLYBENCH_ROOTS,
        help="PolyBench roots for --paper-variants.",
    )
    ap.add_argument(
        "--ranked-top",
        type=int,
        default=35,
        help="Ranked variants: keep at most this many passes after frequency sorting (0 = no top limit).",
    )
    ap.add_argument(
        "--ranked-min-total",
        type=int,
        default=5,
        help="Ranked variants: discard passes whose combined total presence is below this count.",
    )
    args = ap.parse_args()

    if args.paper_variants:
        run_paper_variants(args)
        return

    if not args.roots:
        ap.error("--roots is required unless --paper-variants is set.")

    selected = collect_selected_solutions([Path(p) for p in args.roots])
    summary = build_presence_summary("Benchmark", selected)
    pass_order = union_llvm_pass_order([summary])
    if args.top and args.top > 0:
        pass_order = pass_order[:args.top]

    plot_single_histogram(
        summary,
        pass_order,
        Path(args.out) if args.out else None,
        Path(args.csv) if args.csv else None,
    )
    print_summary_table(summary, pass_order)


if __name__ == "__main__":
    main()
