# Evolving Compact Compiler Transformation Sequences with Variable-Length Encodings

Code and processed results of the paper

> J. Jareño, E. J. Carmona and B. Dorronsoro, "Evolving Compact Compiler Transformation Sequences
> for Software Performance Optimization Using Variable-Length Encodings", *IEEE Transactions on
> Evolutionary Computation* (accepted).

The methods search LLVM 9 pass sequences that reduce the runtime of a program while keeping the
sequence short. Two families of variable-length evolutionary algorithms are included: metameric
algorithms (MGA, MNSGA-II and MMOCell, with the U-SVLC crossover and the variable-length
polynomial mutation) and grammatical evolution (GE) with the *1-Pass* and *5-Pass* block grammars
and the SBX or 2-Point Block (2-PBC) crossovers. A fixed-length GA and a GA-based pass-reduction
post-process (GA-PR) are included as baselines.

## Repository layout

```
benchmarks/            PolyBench sources and input bitcode; how to obtain EEMBC (not included)
experiments/
  eembc/               one folder per method, each with its own modified copy of jMetalPy (jmetal/)
    mnsgaii/  mmocell/  mga/  ge/  fixed_length_ga/
    remeasurement/     re-measures the solutions of the fronts and the -Ox baselines
  polybench/
    metameric/         MGA, MNSGA-II and MMOCell
    ge_1pass_sbx/      GE 1-Pass SBX, GA-PR and the fixed-length GA
    ge_block/          GE 5-Pass SBX, 1-Pass 2-PBC and 5-Pass 2-PBC
    remeasurement/
results/
  pareto_fronts/       re-measured candidate solutions of every algorithm (input of Figs. 2-6, 8)
  baselines/           re-measured -O0 ... -Oz levels and fixed-length GA solutions
  convergence/         number of passes per generation (input of Fig. 7)
  hyperparameter_tuning/  Bayesian and irace trials of the MNSGA-II calibration (Suppl. Material)
analysis/              scripts that produce the figures and statistics from results/
```

## Requirements

- Linux with LLVM/Clang 9.0.1 (`clang`, `opt`, `llc`, `llvm-link`; some scripts call `clang-9`)
  on the `PATH`, and `screen` for the launch scripts.
- Python 3.10 (the experiment code imports `distutils`, which was removed in Python 3.12) and
  `pip install -r requirements.txt`.

The analysis scripts only need the Python packages and run on any platform.

## Reproducing the figures from the included results

Run from the repository root; the PDFs are written to `outputs/figures/`.

```bash
python analysis/plot_pareto_fronts.py               # Figs. 2-6
python analysis/plot_convergence.py                 # Fig. 7
python analysis/plot_pass_histograms.py --paper-variants   # Fig. 8 = paper_pass_hist_ranked_combined.pdf
python analysis/analyze_hyperparameter_tuning.py    # tables and plots of the hyperparameter calibration
```

Every series has its own marker and line style (and the PolyBench bars of Fig. 8 are hatched), so
the figures can be read in black and white.

The reference lines of Figs. 2-6 (-O3 and the fixed-length GA with 50, 200 and 300 passes) are the
median runtimes stored in `results/baselines/<benchmark>/{opt_levels,fixed_length_ga}/process_results.data`.

## Quality indicators and statistical tests

`analysis/compute_quality_indicators.py` computes, for every run, the hypervolume and the additive
ε indicator of its front in the (runtime, number of passes) space, and compares the algorithms with
the Friedman and Nemenyi tests (runs that share a random seed form a block). It needs the per-run
logs (`solutions_*.data`), which are too large for this repository and are distributed as a
separate archive (see [Raw run logs](#raw-run-logs)).

```bash
python analysis/compute_quality_indicators.py --out results/statistics
```

## Running the experiments

1. Prepare the benchmarks as described in [`benchmarks/README.md`](benchmarks/README.md)
   (`bash benchmarks/setup_polybench.sh` for PolyBench).
2. Create the output folder used by the method (see the table) and start the runs from its
   folder, either directly or with the launch script, which starts one detached `screen` session
   per seed. The parameters of each algorithm are set at the top of its entry script.
3. Extract the candidate solutions from the runs (`obtain_pareto_front_PRE_TIEMPOS.py`,
   `pareto_*_PRE_TIEMPOS.py`); they are written to `l_passes_pareto.out`.
4. Copy `l_passes_pareto.out` to the matching `output_pareto_*` folder of
   `experiments/<benchmark>/remeasurement/` (or `experiments/polybench/ge_block/` for the block
   grammars) and run the `launch_tiempos_*.sh` script there. Each candidate `i` produces
   `m_<i>.data`: the pass sequence in the first line, then one runtime per line.
5. Copy the `m_<i>.data` files to `results/pareto_fronts/<benchmark>/<algorithm>/` and run the
   analysis scripts.

| Algorithm | Folder | Entry script | Launch script | Output folder |
|---|---|---|---|---|
| EEMBC MNSGA-II | `experiments/eembc/mnsgaii` | `main_optimizacion.py <seed> <cluster> [options]` | `launch_experiment.sh` | `output/` |
| EEMBC MMOCell | `experiments/eembc/mmocell` | `main_optimizacion.py <seed> <cluster>` | `launch_experiment.sh` | `output/` |
| EEMBC MGA | `experiments/eembc/mga` | `main_optimizacion.py <seed> <cluster>` | `launch_experiment.sh` | `output/` |
| EEMBC GE 1-Pass SBX | `experiments/eembc/ge` | `main_optimizacion_simple.py` | `launch_experiment_simple.sh` | `output_simple/` |
| EEMBC GE 5-Pass SBX | `experiments/eembc/ge` | `main_optimizacion_bloques.py` | `launch_experiment_bloques.sh` | `output/` |
| EEMBC GE 1-Pass 2-PBC | `experiments/eembc/ge` | `main_optimizacion_crossB_simple.py` | `launch_experiment_cross_B_simple.sh` | `output_crossB_simple/` |
| EEMBC GE 5-Pass 2-PBC | `experiments/eembc/ge` | `main_optimizacion_crossB_bloque.py` | `launch_experiment_cross_B_bloque.sh` | `output_crossB_bloque/` |
| EEMBC fixed-length GA | `experiments/eembc/fixed_length_ga` | `main_optimizacion.py` | `launch_experiment.sh` | `output/` |
| PolyBench MGA | `experiments/polybench/metameric` | `main_optimizacion.py <seed>` | `launch_experiment_MGA.sh` | `output_MGA_Poly/` |
| PolyBench MNSGA-II | `experiments/polybench/metameric` | `main_optimizacion_NSGA.py <seed>` | `launch_experiment_NSGA.sh` | set in the script |
| PolyBench MMOCell | `experiments/polybench/metameric` | `main_optimizacion_MOCELL.py <seed>` | `launch_experiment_MOCELL.sh` | `output_MOCELL_Poly/` |
| PolyBench GE 1-Pass SBX | `experiments/polybench/ge_1pass_sbx` | `main_opt_grammar_simple.py` | `launch_experiment_simple.sh` | `output_grammar_simple/` |
| PolyBench GE 5-Pass SBX | `experiments/polybench/ge_block` | `main_optimizacion_5pass_SBX.py <seed>` | – | `output_5Pass_SBX/` |
| PolyBench GE 1-Pass 2-PBC | `experiments/polybench/ge_block` | `main_optimizacion_1pass_PBC.py <seed>` | `launch_experiment_1Pass_PBC.sh` | `output_1Pass_PBC/` |
| PolyBench GE 5-Pass 2-PBC | `experiments/polybench/ge_block` | `main_optimizacion_5pass_PBC.py <seed>` | `launch_experiment_5Pass_PBC.sh` | `output_5Pass_PBC/` |
| PolyBench fixed-length GA | `experiments/polybench/ge_1pass_sbx` | `main_optimizacion.py` | `launch_passes.sh` | `output_GA_Passes/` |
| PolyBench GA-PR | `experiments/polybench/ge_1pass_sbx` | `main_reduce_pass.py` | `launch_reduce_passes.sh` | `output_GA_reduce_size_300/` |

Each run writes `results_*.data` (settings and result of the run) and `solutions_*.data`: a header
line and then one line per evaluated solution with the generation, the iteration, the runtime (s),
the compilation time, the sequence length and the sequence (for GE, the phenotype and the codons).
Solutions that fail to compile or run are logged with a runtime of about 9.22e18.

The MNSGA-II hyperparameter calibration is run with
`experiments/eembc/mnsgaii/tune_nsgaii_hyperparams.py` (`bayes` or `irace` sub-command; Optuna and
R/irace are needed respectively).

## Raw run logs

The per-run logs (`solutions_*.data`, `results_*.data`) are distributed as a separate archive
(link to be added). Extract it at the repository root: the files go to the output folders of the
table above, where `compute_quality_indicators.py` looks for them.

## License

The code of this repository is released under the MIT License (see [`LICENSE`](LICENSE)).
The `jmetal/` folders are modified copies of [jMetalPy](https://github.com/jMetal/jMetalPy) 1.6.0,
MIT License, Copyright (c) 2018 Antonio J. Nebro; its license notice is reproduced in `LICENSE`.
The PolyBench files keep their own license (`benchmarks/polybench/LICENSE.txt`).
EEMBC is not included.
