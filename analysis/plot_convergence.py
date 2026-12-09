"""Convergence of the number of passes across generations on EEMBC (Fig. 7 of the paper).

Reads results/convergence/eembc/<algorithm>_passes.csv (columns Generacion, Fitness = number of
passes of each solution), produced by the plot_convergence*.py script of each experiment folder.

Usage (from the repository root):
    python analysis/plot_convergence.py [--data results/convergence/eembc] [--out outputs/figures]

Every curve has its own line style so that the figure remains readable in black and white.
"""
import argparse
import os

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

SERIES = [("MGA", "MGA"), ("MNSGA-II", "MNSGA-II"), ("1-Pass_SBX", "1-Pass SBX"), ("5-Pass_2-PBC", "5-Pass 2-PBC")]


def plot_passes(data_dir, out_path):
    plt.cla()
    plt.clf()
    fig = plt.figure(figsize=(10, 6))
    plt.style.use('bmh')
    plt.rcParams['axes.facecolor'] = 'white'
    plt.rcParams['savefig.facecolor'] = 'white'
    plt.grid(True)

    l_styles = ["-", "--", "-.", ":"]
    l_colors = ["tab:blue", "tab:green", "tab:red", "tab:cyan"]
    for j, (file_label, legend) in enumerate(SERIES):
        df = pd.read_csv(f"{data_dir}/{file_label}_passes.csv", index_col=0)
        sns.lineplot(df, x="Generacion", y="Fitness", linewidth=1.4, label=legend,
                     linestyle=l_styles[j], color=l_colors[j])

    plt.xlabel('Generation', fontsize=14)
    plt.ylabel("# Passes", fontsize=14)
    plt.yticks(np.arange(10, 81, 10), fontsize=14)
    plt.xticks(fontsize=14)
    plt.legend(prop={"size": 12})
    plt.tight_layout()
    plt.savefig(out_path, dpi=300)
    plt.close(fig)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data", default="results/convergence/eembc")
    ap.add_argument("--out", default="outputs/figures")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    plot_passes(args.data, f"{args.out}/fig7_convergence_passes_eembc.pdf")
