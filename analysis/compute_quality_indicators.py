#!/usr/bin/env python3
"""Per-run quality indicators (HV, additive epsilon) and Friedman/Nemenyi tests.

Reads the per-run optimisation logs (solutions_*.data) of every algorithm, builds the
non-dominated front of each run in the (runtime, number of passes) space, computes the
hypervolume and the unary additive epsilon indicator, and compares the algorithms with
the Friedman test (blocks = random seeds shared by all algorithms) followed by the
Nemenyi post-hoc test.

Usage (from the repository root, after extracting the raw-output archive into it so that
the solutions_*.data files sit in the experiments/*/*/output* folders):
    python analysis/compute_quality_indicators.py --out results/statistics

Requirements: numpy, pandas, scipy, scikit-posthocs.

Front of a run: every evaluated solution with a valid fitness (<= FITNESS_MAX) and, when the
log has a pass-count column, 10 <= passes <= 100; for each length the fastest solution is
kept, then the strict 2-D non-dominated set (minimisation of runtime and length).
Reference front for epsilon: non-dominated union of all run fronts of the benchmark.
"""
import argparse
import re
from pathlib import Path

import numpy as np
import pandas as pd
import scikit_posthocs as sp
from scipy.stats import friedmanchisquare

FITNESS_MAX, PASSES_MIN, PASSES_MAX = 20.0, 10, 100
MO_COLUMNS, GE_COLUMNS = (2, 3), (2, 4)          # (fitness column, length column) in solutions_*.data

# benchmark -> algorithm -> (run folder, file-name regex whose group 1 is the seed, columns)
RUNS = {
    "EEMBC": {
        "MNSGA-II":     ("experiments/eembc/mnsgaii/output", r"solutions_50_50_(\d+)\.data", MO_COLUMNS),
        "MMOCell":      ("experiments/eembc/mmocell/output", r"solutions_50_(\d+)\.data", MO_COLUMNS),
        "MGA":          ("experiments/eembc/mga/output", r"solutions_50_50_(\d+)\.data", MO_COLUMNS),
        "5-Pass SBX":   ("experiments/eembc/ge/output", r"solutions_50_50_(\d+)\.data", GE_COLUMNS),
        "1-Pass SBX":   ("experiments/eembc/ge/output_simple", r"solutions_50_50_simple_(\d+)\.data", GE_COLUMNS),
        "5-Pass 2-PBC": ("experiments/eembc/ge/output_crossB_bloque", r"solutions_50_50_bloque_(\d+)\.data", GE_COLUMNS),
        "1-Pass 2-PBC": ("experiments/eembc/ge/output_crossB_simple", r"solutions_50_50_simple_(\d+)\.data", GE_COLUMNS),
    },
    "PolyBench": {
        "MNSGA-II":     ("experiments/polybench/metameric/output_NSGA_Poly", r"solutions_100_100_(\d+)\.data", MO_COLUMNS),
        "MMOCell":      ("experiments/polybench/metameric/output_MOCELL_Poly", r"solutions_100_100_(\d+)\.data", MO_COLUMNS),
        "MGA":          ("experiments/polybench/metameric/output_MGA_Poly", r"solutions_100_100_(\d+)\.data", MO_COLUMNS),
        "5-Pass SBX":   ("experiments/polybench/ge_block/output_5Pass_SBX", r"solutions_100_100_(\d+)\.data", GE_COLUMNS),
        "1-Pass SBX":   ("experiments/polybench/ge_1pass_sbx/output_grammar_simple", r"solutions_100_100_simple_(\d+)\.data", GE_COLUMNS),
        "5-Pass 2-PBC": ("experiments/polybench/ge_block/output_5Pass_PBC", r"solutions_100_100_(\d+)\.data", GE_COLUMNS),
        "1-Pass 2-PBC": ("experiments/polybench/ge_block/output_1Pass_PBC", r"solutions_100_100_(\d+)\.data", GE_COLUMNS),
    },
}
# HV reference points (runtime in s, passes), as stated in the Supplementary Material
REF_POINT = {"EEMBC": (0.80, 35), "PolyBench": (0.15, 35)}
# Optional correction added to the logged pass count of an algorithm (e.g. -1 if the decoder
# counts one pass that is not actually applied). Leave empty unless justified.
LENGTH_OFFSET = {}


def parse_args():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--root", type=Path, default=Path("."), help="repository root (default: .)")
    p.add_argument("--out", type=Path, default=Path("results/statistics"), help="output folder")
    p.add_argument("--complete-only", action="store_true",
                   help="ignore runs with fewer evaluations than the longest run of the same algorithm")
    p.add_argument("--exclude-empty-hv", action="store_true",
                   help="drop runs whose front lies outside the HV reference box (HV = 0) from the HV statistics")
    return p.parse_args()


def load_points(path, columns, offset):
    """(runtime, length) of the valid evaluations of one run, and the number of evaluations."""
    fit_col, len_col = columns
    names = open(path, encoding="utf-8", errors="ignore").readline().split()
    pass_col = next((i for i, n in enumerate(names) if "pass" in n.lower()), None)
    cols = sorted({fit_col, len_col} | ({pass_col} if pass_col is not None else set()))
    arr = np.loadtxt(path, usecols=cols, skiprows=1, ndmin=2)
    pos = {c: cols.index(c) for c in cols}
    fit, length = arr[:, pos[fit_col]], arr[:, pos[len_col]] + offset
    valid = fit <= FITNESS_MAX
    if pass_col is not None:
        passes = arr[:, pos[pass_col]] + offset
        valid &= (passes >= PASSES_MIN) & (passes <= PASSES_MAX)
    return np.column_stack([fit[valid], length[valid]]), len(arr)


def pareto_front(points):
    """Fastest solution per length, then strict 2-D non-dominated set (minimisation)."""
    if points.size == 0:
        return points.reshape(0, 2)
    best = {}
    for f, length in points:
        length = int(round(length))
        if length not in best or f < best[length]:
            best[length] = f
    pts = np.array([[f, length] for length, f in best.items()])
    pts = pts[np.lexsort((pts[:, 1], pts[:, 0]))]
    keep, shortest = [], np.inf
    for i, (_, length) in enumerate(pts):
        if length < shortest:
            keep.append(i)
            shortest = length
    return pts[keep]


def hypervolume(front, ref):
    front = pareto_front(front[(front[:, 0] <= ref[0]) & (front[:, 1] <= ref[1])])
    if front.size == 0:
        return 0.0
    front = front[np.argsort(front[:, 0])]
    widths = np.diff(np.append(front[:, 0], ref[0]))
    heights = ref[1] - np.minimum.accumulate(front[::-1, 1])[::-1]
    return float(np.sum(np.clip(widths * heights, 0, None)))


def additive_epsilon(front, reference):
    return float(max(np.min(np.max(front - r, axis=1)) for r in reference))


def collect_runs(root, complete_only):
    rows = []
    for bench, algorithms in RUNS.items():
        for alg, (folder, pattern, columns) in algorithms.items():
            files = [(f, re.fullmatch(pattern, f.name)) for f in sorted((root / folder).iterdir())]
            for f, match in files:
                if match:
                    points, n_evals = load_points(f, columns, LENGTH_OFFSET.get(alg, 0))
                    rows.append(dict(benchmark=bench, algorithm=alg, seed=int(match.group(1)),
                                     evaluations=n_evals, file=str(f.relative_to(root)),
                                     front=pareto_front(points)))
    runs = pd.DataFrame(rows)
    budget = runs.groupby(["benchmark", "algorithm"]).evaluations.transform("max")
    runs["complete"] = runs.evaluations >= budget
    if complete_only:
        runs = runs[runs.complete].copy()
    for bench in RUNS:
        sub = runs[runs.benchmark == bench]
        reference = pareto_front(np.vstack([f for f in sub.front if f.size]))
        runs.loc[sub.index, "HV"] = [hypervolume(f, REF_POINT[bench]) for f in sub.front]
        runs.loc[sub.index, "EPS"] = [additive_epsilon(f, reference) if f.size else np.nan for f in sub.front]
    return runs


def compare(runs, bench, metric, exclude_empty_hv):
    """Mean/sd over all runs, and Friedman ranks + Nemenyi p-values over the shared seeds."""
    algorithms = list(RUNS[bench])
    sub = runs[runs.benchmark == bench]
    values = sub[~((sub.HV == 0) & exclude_empty_hv)] if metric == "HV" else sub
    stats = values.groupby("algorithm")[metric].agg(["mean", "std", "count"]).reindex(algorithms)

    seeds = sorted(set.intersection(*[set(g.seed) for _, g in sub.groupby("algorithm")]))
    table = sub.pivot(index="seed", columns="algorithm", values=metric).loc[seeds, algorithms]
    stats["rank"] = table.rank(axis=1, ascending=(metric == "EPS")).mean()
    chi2, p = friedmanchisquare(*[table[a] for a in algorithms])
    nemenyi = sp.posthoc_nemenyi_friedman(table.to_numpy())
    nemenyi.index = nemenyi.columns = algorithms
    return stats, nemenyi, dict(blocks=len(seeds), seeds=seeds, chi2=chi2, p=p)


def latex_table_viii(summary):
    """Body rows of Table VIII: HV/eps mean and Friedman rank for EEMBC and PolyBench."""
    lines = []
    for alg in RUNS["EEMBC"]:
        cells = []
        for bench in RUNS:
            for metric, digits in (("HV", 3), ("EPS", 3 if bench == "EEMBC" else 4)):
                s = summary[(bench, metric)].loc[alg]
                cells += [f"{s['mean']:.{digits}f}", f"{s['rank']:.3f}"]
        lines.append(f"{alg:12s} & " + " & ".join(cells) + r" \\")
    return "\n".join(lines) + "\n"


def latex_nemenyi(summary, nemenyi, metric):
    """Body rows of the supplementary Nemenyi tables (one block per benchmark)."""
    lines = []
    for bench in RUNS:
        for alg in RUNS[bench]:
            s = summary[(bench, metric)].loc[alg]
            pvals = ["" if a == alg else f"{nemenyi[(bench, metric)].loc[alg, a]:.2f}" for a in RUNS[bench]]
            lines.append(f"    & {alg:12s} & ${s['mean']:.4g}\\,\\pm\\,{s['std']:.3g}$ & " + " & ".join(pvals) + r" \\")
        lines.append(r"    \midrule")
    return "\n".join(lines[:-1]) + "\n"


def main():
    args = parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    runs = collect_runs(args.root, args.complete_only)
    runs.drop(columns="front").to_csv(args.out / "per_run_indicators.csv", index=False)

    print("Runs found:")
    for (bench, alg), g in runs.groupby(["benchmark", "algorithm"], sort=False):
        incomplete = (~g.complete).sum()
        print(f"  {bench:9s} {alg:13s} runs={len(g):2d} seeds={g.seed.min()}..{g.seed.max()} "
              f"evaluations={g.evaluations.min()}-{g.evaluations.max()}"
              + (f"  ({incomplete} incomplete)" if incomplete else ""))

    summary, nemenyi, rows = {}, {}, []
    for bench in RUNS:
        for metric in ("HV", "EPS"):
            stats, nem, test = compare(runs, bench, metric, args.exclude_empty_hv)
            summary[(bench, metric)], nemenyi[(bench, metric)] = stats, nem
            nem.to_csv(args.out / f"nemenyi_{metric}_{bench}.csv")
            print(f"\n{bench} {metric}: Friedman over {test['blocks']} shared seeds "
                  f"chi2={test['chi2']:.3f} p={test['p']:.3g}")
            print(stats.round(4).to_string())
            for alg, s in stats.iterrows():
                rows.append(dict(benchmark=bench, metric=metric, algorithm=alg, mean=s["mean"], sd=s["std"],
                                 n=int(s["count"]), friedman_rank=s["rank"], friedman_blocks=test["blocks"],
                                 friedman_chi2=test["chi2"], friedman_p=test["p"]))
    pd.DataFrame(rows).to_csv(args.out / "summary.csv", index=False)
    (args.out / "table_VIII_rows.tex").write_text(latex_table_viii(summary), encoding="utf-8")
    for metric in ("HV", "EPS"):
        (args.out / f"table_SI_nemenyi_{metric}_rows.tex").write_text(
            latex_nemenyi(summary, nemenyi, metric), encoding="utf-8")
    print(f"\nWritten to {args.out}")


if __name__ == "__main__":
    main()
