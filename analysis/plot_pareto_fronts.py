"""Pareto-front figures of the paper (Figs. 2-6) from the re-measured candidate solutions.

Each results/pareto_fronts/<benchmark>/<algorithm>/m_<i>.data file holds one candidate pass
sequence (first line) followed by its re-measured runtimes (one per line). The front is built
from the median runtime of every candidate and plotted as the % runtime improvement over -O0.

Usage (from the repository root):
    python analysis/plot_pareto_fronts.py [--fronts results/pareto_fronts] [--out outputs/figures]

Every series is drawn with its own marker and line style, so the figures remain readable when
printed in black and white; the colours are kept for the online version.
"""
# The re-measurement used 1,000+ executions per candidate (see experiments/*/remeasurement).
import argparse
import copy
import os
from operator import itemgetter

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

MARKERS = ["o", "s", "^", "D"]
LINESTYLES = ["-", "--", "-.", ":"]

# Reference runtimes (s), median of the re-measurements in results/baselines/<benchmark>/:
# -O0 and -O3 (opt_levels) and the fixed-length GA with 50/200/300 passes (fixed_length_ga).
EEMBC_O0, EEMBC_O3, EEMBC_GA = 1.903, 0.859, [0.841, 0.8, 0.65]
POLY_O0, POLY_O3, POLY_GA = 0.303, 0.206, [0.141, 0.138, 0.11]

FRONTS = "results/pareto_fronts"
OUT = "outputs/figures"


def obtain_pareto_front(Xs, Ys):
    pareto_front = []
    i = 0

    while i < len(Xs):
        j = 0
        is_better = True
        while j < len(pareto_front) and is_better:

            # dominates (or equals) a front member: remove it
            if Xs[i] <= Xs[pareto_front[j]] and Ys[i] <= Ys[pareto_front[j]]:
                pareto_front.pop(j)
                j -= 1

            elif Xs[i] >= Xs[pareto_front[j]] and Ys[i] >= Ys[pareto_front[j]]:
                is_better = False

            j += 1

        if is_better:
            pareto_front.append(i)
        i += 1
    return pareto_front


def plot_pareto_frontier(Xs, Ys, mediciones, iter, s_algorithm, min_passes, max_passes, color_, k=0):
    val_O0 = EEMBC_O0

    plt.style.use('bmh')
    plt.rcParams['axes.facecolor'] = 'white'
    plt.rcParams['savefig.facecolor'] = 'white'
    for j in range(1):
        pareto_front = obtain_pareto_front(Xs, Ys)
        pf_X = [Xs[index] for index in pareto_front]
        pf_Y = [Ys[index] for index in pareto_front]
        pf_CB = [mediciones[index] for index in pareto_front]

        for i in sorted(pareto_front, reverse=True):
            del Xs[i]
            del Ys[i]
            del mediciones[i]

        res = [list(x) for x in zip(*sorted(zip(pf_X, pf_Y, pf_CB),
                                            key=itemgetter(0)))]

        df = pd.DataFrame({"Pass": res[0], "Fitness": res[2], "Median": res[1]})
        df = df.explode('Fitness', ignore_index=True)
        df['Fitness'] = 100 * (1 - df['Fitness']/val_O0)
        sns.lineplot(df, x="Pass", y="Fitness", label=f"{s_algorithm}", linewidth=1, estimator="median",
                     marker=MARKERS[k], linestyle=LINESTYLES[k], errorbar=('ci', 99.99), color=color_)

        min_passes = min(min_passes, res[0][0])
        max_passes = max(max_passes, res[0][-1])

    return min_passes, max_passes


def plot_pareto_frontier_2(Xs, Ys, mediciones, min_passes, max_passes, name, val_O0, color_, k=0):
    for j in range(1):
        pareto_front = obtain_pareto_front(Xs, Ys)
        pf_X = [Xs[index] for index in pareto_front]
        pf_Y = [Ys[index] for index in pareto_front]
        pf_CB = [mediciones[index] for index in pareto_front]

        for i in sorted(pareto_front, reverse=True):
            del Xs[i]
            del Ys[i]
            del mediciones[i]

        res = [list(x) for x in zip(*sorted(zip(pf_X, pf_Y, pf_CB),
                                            key=itemgetter(0)))]

        df = pd.DataFrame({"Pass": res[0], "Fitness": res[2], "Median": res[1]})
        df = df.explode('Fitness', ignore_index=True)
        df['Fitness'] = 100 * (1 - df['Fitness']/val_O0)

        sns.lineplot(df, x="Pass", y="Fitness", label=f"{name}", linewidth=1, estimator=np.median,
                     marker=MARKERS[k], linestyle=LINESTYLES[k], errorbar=('ci', 99.99), color=color_)

        min_passes = min(min_passes, res[0][0])
        max_passes = max(max_passes, res[0][-1])
    return min_passes, max_passes


def main_all():
    """Fig. 2: MNSGA-II, MMOCell and MGA on EEMBC."""
    min_passes = 10
    max_passes = 41
    l_name = ["MNSGA-II", "MMOCell", "MGA"]
    val_O0 = EEMBC_O0
    y_st_line_O3 = [100*(1-EEMBC_O3/val_O0), 100*(1-EEMBC_O3/val_O0)]
    x_st_line_O3 = [min_passes, max_passes]
    plt.grid(True)
    plt.plot(x_st_line_O3, y_st_line_O3, "--", label="-O3", color="tab:orange")
    x_passes = [50, 200, 300]
    l_t_passes = EEMBC_GA
    t_lineas = [":", "-.", "-"]
    l_colors = ["tab:pink", "tab:olive", "tab:purple"]
    for i, val in enumerate(l_t_passes):
        plt.plot(x_st_line_O3, [100*(1-val/val_O0)]*2, t_lineas[i], label=f"{x_passes[i]} passes GA", color=l_colors[i])

    l_colors_pareto = ["tab:blue", "tab:green", "tab:red", "tab:cyan"]
    for i_, name in enumerate(l_name):
        objectives_1 = []   # n_passes
        objectives_2 = []   # median runtime
        l_mediciones_total = []
        for i in range(37):   # as in the published figure: candidates m_0 ... m_36
            f_name = f"{FRONTS}/eembc/{name}/m_{i}.data"
            if os.path.exists(f_name):
                with open(f_name, "r") as f:
                    n_passes = len(eval(f.readline().replace("\n", "")))
                    l_mediciones = []
                    for l in f.readlines()[50:1100]:
                        l_mediciones.append(float(l.replace("\n", "")))

                    _v_med: np.ndarray = np.array(l_mediciones)
                    l_mediciones_total.append(_v_med)
                    objectives_2.append(np.median(_v_med))
                    objectives_1.append(n_passes)

        plt.rcParams['axes.facecolor'] = 'white'
        plt.rcParams['savefig.facecolor'] = 'white'
        min_passes, max_passes = plot_pareto_frontier(objectives_1, objectives_2, l_mediciones_total, "full_solutions",
                                                      name, min_passes, max_passes, l_colors_pareto[i_], i_)

    plt.legend(prop={"size": 11})
    plt.tight_layout(pad=2)
    plt.xlabel("Passes")
    plt.ylabel("% Runtime improvement over -O0")
    plt.yticks(np.arange(23, 72, 4))
    plt.savefig(f"{OUT}/fig2_pareto_eembc_metameric.pdf", dpi=300)
    plt.cla()
    plt.clf()


def main_(l_base_path: list, l_names: list):
    """Fig. 3: grammatical evolution variants on EEMBC."""
    min_passes = 11
    max_passes = 32
    plt.style.use('bmh')
    plt.rcParams['axes.facecolor'] = 'white'
    plt.rcParams['savefig.facecolor'] = 'white'
    val_O0 = EEMBC_O0

    y_st_line_O3 = [100*(1-EEMBC_O3/val_O0), 100*(1-EEMBC_O3/val_O0)]
    x_st_line_O3 = [min_passes, max_passes]
    plt.grid(True)
    plt.plot(x_st_line_O3, y_st_line_O3, "--", label="-O3", color="tab:orange")
    x_passes = [50, 200, 300]
    l_t_passes = EEMBC_GA
    t_lineas = [":", "-.", "-"]
    l_colors = ["tab:pink", "tab:olive", "tab:purple"]
    for i, val in enumerate(l_t_passes):
        plt.plot(x_st_line_O3, [100*(1-val/val_O0)]*2, t_lineas[i], label=f"{x_passes[i]} passes GA", color=l_colors[i])

    l_colors_pareto = ["tab:blue", "tab:green", "tab:red", "tab:cyan"]
    for j_, base_path in enumerate(l_base_path):
        objectives_1 = []   # n_passes
        objectives_2 = []   # median runtime
        l_mediciones_total = []
        for i in range(100):
            f_name = f"{FRONTS}/eembc/{base_path}/m_{i}.data"
            if os.path.exists(f_name):
                with open(f_name, "r") as f:
                    n_passes = eval(f.readline().replace("\n", ""))
                    tot_n_passes = 0
                    for val in n_passes:
                        if val != 87:          # codon 87 = no pass
                            tot_n_passes += 1
                    l_mediciones = []
                    for l in f.readlines()[:1000]:
                        l_mediciones.append(float(l.replace("\n", "")))

                    _v_med: np.ndarray = np.array(l_mediciones)
                    l_mediciones_total.append(_v_med)
                    objectives_2.append(np.median(_v_med))
                    objectives_1.append(tot_n_passes)
        min_passes, max_passes = plot_pareto_frontier_2(copy.deepcopy(objectives_1), copy.deepcopy(objectives_2),
                                                        copy.deepcopy(l_mediciones_total), min_passes, max_passes,
                                                        l_names[j_], val_O0, l_colors_pareto[j_], j_)

    plt.legend(prop={"size": 11})
    plt.tight_layout(pad=2)
    plt.xlabel("Passes")
    plt.ylabel("% Runtime improvement over -O0")
    plt.yticks(np.arange(23, 72, 4))
    plt.savefig(f"{OUT}/fig3_pareto_eembc_ge.pdf", dpi=300)
    plt.cla()
    plt.clf()


def main_2(l_base_path: list, l_names: list, out_name: str, x_max=85):
    """Figs. 4 and 5: PolyBench."""
    plt.style.use('bmh')
    plt.rcParams['axes.facecolor'] = 'white'
    plt.rcParams['savefig.facecolor'] = 'white'
    min_passes = 10
    max_passes = x_max
    val_O0 = POLY_O0

    y_st_line_O3 = [100*(1-POLY_O3/val_O0), 100*(1-POLY_O3/val_O0)]
    x_st_line_O3 = [min_passes, max_passes]
    plt.grid(True)
    plt.plot(x_st_line_O3, y_st_line_O3, "--", label="-O3", color="tab:orange")
    x_passes = [50, 200, 300]
    l_t_passes = POLY_GA
    t_lineas = [":", "-.", "-"]
    l_colors = ["tab:pink", "tab:olive", "tab:purple"]
    for i, val in enumerate(l_t_passes):
        plt.plot(x_st_line_O3, [100*(1-val/val_O0)]*2, t_lineas[i], label=f"{x_passes[i]} passes GA", color=l_colors[i])

    l_colors_pareto = ["tab:blue", "tab:green", "tab:red", "tab:cyan"]
    for j_, base_path in enumerate(l_base_path):
        objectives_1 = []   # n_passes
        objectives_2 = []   # median runtime
        l_mediciones_total = []
        for i in range(100):   # as in the published figures: candidates m_0 ... m_99
            f_name = f"{FRONTS}/polybench/{base_path}/m_{i}.data"
            if os.path.exists(f_name):
                with open(f_name, "r") as f:
                    n_passes = eval(f.readline().replace("\n", ""))
                    tot_n_passes = n_passes
                    if base_path == "1-Pass_SBX":
                        tot_n_passes = n_passes - 1
                    l_mediciones = []
                    for l in f.readlines()[:1000]:
                        l_mediciones.append(float(l.replace("\n", "")))

                    _v_med: np.ndarray = np.array(l_mediciones)
                    l_mediciones_total.append(_v_med)
                    objectives_2.append(np.median(_v_med))
                    objectives_1.append(tot_n_passes)
        min_passes, max_passes = plot_pareto_frontier_2(copy.deepcopy(objectives_1), copy.deepcopy(objectives_2),
                                                        copy.deepcopy(l_mediciones_total), min_passes, max_passes,
                                                        l_names[j_], val_O0, l_colors_pareto[j_], j_)

    plt.legend(loc="lower right", prop={"size": 11})
    plt.tight_layout(pad=2)
    plt.xlabel("Passes")
    plt.ylabel("% Runtime improvement over -O0")
    plt.yticks(np.arange(31, 68, 3))
    plt.savefig(f"{OUT}/{out_name}", dpi=300)
    plt.cla()
    plt.clf()


def main_ga_pr():
    """Fig. 6: GA-based pass reduction (GA-PR) on PolyBench."""
    min_passes = 200
    max_passes = 0
    plt.cla()
    plt.clf()
    plt.style.use('bmh')
    plt.rcParams['axes.facecolor'] = 'white'
    plt.rcParams['savefig.facecolor'] = 'white'
    val_O0 = POLY_O0
    y_st_line_O3 = [100*(1-POLY_O3/val_O0), 100*(1-POLY_O3/val_O0)]
    x_st_line_O3 = [55, 75]
    plt.grid(True)
    plt.plot(x_st_line_O3, y_st_line_O3, "--", label="-O3", color="tab:orange")
    x_passes = [50, 200, 300]
    l_t_passes = POLY_GA
    t_lineas = [":", "-.", "-"]
    l_colors = ["tab:pink", "tab:olive", "tab:purple"]
    for i, val in enumerate(l_t_passes):
        plt.plot(x_st_line_O3, [100*(1-val/val_O0)]*2, t_lineas[i], label=f"{x_passes[i]} passes GA", color=l_colors[i])

    objectives_1 = []   # n_passes
    objectives_2 = []   # median runtime
    l_mediciones_total = []
    for i in range(120):
        f_name = f"{FRONTS}/polybench/GA-PR/m_{i}.data"
        if os.path.exists(f_name):
            with open(f_name, "r") as f:
                tot_n_passes = int(f.readline().replace("\n", ""))
                l_mediciones = []
                for l in f.readlines()[100:1300]:
                    l_mediciones.append(float(l.replace("\n", "")))
                _v_med: np.ndarray = np.array(l_mediciones)
                l_mediciones_total.append(_v_med)
                objectives_2.append(np.median(_v_med))
                objectives_1.append(tot_n_passes)

    pareto_front = obtain_pareto_front(objectives_1, objectives_2)
    res = [list(x) for x in zip(*sorted(zip([objectives_1[k] for k in pareto_front],
                                            [objectives_2[k] for k in pareto_front],
                                            [l_mediciones_total[k] for k in pareto_front]), key=itemgetter(0)))]
    df = pd.DataFrame({"Pass": res[0], "Fitness": res[2], "Median": res[1]})
    df = df.explode('Fitness', ignore_index=True)
    df['Fitness'] = 100 * (1 - df['Fitness']/val_O0)
    sns.lineplot(df, x="Pass", y="Fitness", label="GA-PR", linewidth=1, marker="o", estimator="median",
                 errorbar=('ci', 99.99), color="tab:blue")

    plt.grid(True)
    plt.xticks(np.arange(55, 76, 5))
    plt.legend(loc="lower right", prop={"size": 11})
    plt.tight_layout(pad=2)
    plt.xlabel("Passes")
    plt.ylabel("% Runtime improvement over -O0")
    plt.savefig(f"{OUT}/fig6_pareto_polybench_ga_pr.pdf", dpi=300)
    plt.cla()
    plt.clf()


def GRAMMARS():
    main_(["1-Pass_SBX", "5-Pass_SBX", "1-Pass_2-PBC", "5-Pass_2-PBC"],
          ["1-Pass SBX", "5-Pass SBX", "1-Pass 2-PBC", "5-Pass 2-PBC"])


def GRAMMARS_poly():
    main_2(["1-Pass_SBX", "5-Pass_SBX", "1-Pass_2-PBC", "5-Pass_2-PBC"],
           ["1-Pass SBX", "5-Pass SBX", "1-Pass 2-PBC", "5-Pass 2-PBC"],
           "fig5_pareto_polybench_ge.pdf", x_max=50)


def GRAMMARS_poly_metameric():
    main_2(["MNSGA-II", "MMOCell", "MGA"], ["MNSGA-II", "MMOCell", "MGA"], "fig4_pareto_polybench_metameric.pdf")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--fronts", default=FRONTS, help="folder with the re-measured fronts")
    ap.add_argument("--out", default=OUT, help="output folder for the PDFs")
    args = ap.parse_args()
    FRONTS, OUT = args.fronts, args.out
    os.makedirs(OUT, exist_ok=True)
    # each figure was originally produced by a separate run: start every one from default settings
    for make_figure in (main_all, GRAMMARS, GRAMMARS_poly_metameric, GRAMMARS_poly, main_ga_pr):
        mpl.rcdefaults()
        plt.close("all")
        make_figure()
        print("written", make_figure.__doc__ or make_figure.__name__)
