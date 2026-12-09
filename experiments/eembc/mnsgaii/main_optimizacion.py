import argparse
import json
import os
import platform
import random
import sys
import time
import traceback
import warnings
from datetime import datetime
from os import listdir

with warnings.catch_warnings():
    warnings.simplefilter("ignore", SyntaxWarning)

from jmetal.algorithm.multiobjective import NSGAII
from jmetal.operator.crossover import IntegerLCSCrossover
from jmetal.operator.mutation import IntegerPolynomialVariableSizeMutation
from jmetal.operator.selection import (
    BestSolutionSelection,
    BinaryTournamentSelection,
    RouletteWheelSelection,
)
from jmetal.util.termination_criterion import StoppingByEvaluations

from optimizationLLVMproblem import optimizationLLVMproblem


SELECTION_OPERATORS = {
    "binary_tournament": BinaryTournamentSelection,
    "roulette_wheel": RouletteWheelSelection,
    "best_solution": BestSolutionSelection,
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run NSGA-II over the LLVM optimization problem.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("seed", type=int, help="Random seed for the run.")
    parser.add_argument("cluster", help="Cluster directory under clustered_benchmarks/clustering_benchmarks.")
    parser.add_argument("--job-id", default=None, help="Unique id used in output filenames.")
    parser.add_argument("--population-size", type=int, default=100, help="NSGA-II population size.")
    parser.add_argument(
        "--mutation-probability",
        type=float,
        default=0.1,
        help="Per-variable polynomial mutation probability.",
    )
    parser.add_argument(
        "--add-variable-probability",
        type=float,
        default=0.04,
        help="Probability of inserting a variable in variable-size mutation.",
    )
    parser.add_argument(
        "--remove-variable-probability",
        type=float,
        default=0.04,
        help="Probability of removing a variable in variable-size mutation.",
    )
    parser.add_argument(
        "--crossover-probability",
        type=float,
        default=0.99,
        help="Probability used by IntegerLCSCrossover.",
    )
    parser.add_argument(
        "--selection",
        choices=sorted(SELECTION_OPERATORS),
        default="binary_tournament",
        help="Parent selection operator.",
    )
    parser.add_argument(
        "--max-evaluations",
        type=int,
        default=10000,
        help="Stopping criterion: maximum number of evaluations.",
    )
    parser.add_argument("--runs", type=int, default=3, help="Benchmark runtime repetitions.")
    return parser.parse_args()


def validate_probability(name: str, value: float) -> None:
    if not 0.0 <= value <= 1.0:
        raise ValueError(f"{name} must be between 0 and 1, got {value}")


def build_selection_operator(name: str):
    return SELECTION_OPERATORS[name]()


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def write_json_log(path: str, payload: dict) -> None:
    tmp_path = path + ".tmp"
    with open(tmp_path, "w") as file:
        json.dump(payload, file, indent=2, sort_keys=True, default=str)
        file.write("\n")
    os.replace(tmp_path, path)


def main() -> None:
    process_start = time.time()
    perf_start = time.perf_counter()
    args = parse_args()

    validate_probability("mutation_probability", args.mutation_probability)
    validate_probability("add_variable_probability", args.add_variable_probability)
    validate_probability("remove_variable_probability", args.remove_variable_probability)
    validate_probability("crossover_probability", args.crossover_probability)

    random.seed(args.seed)

    config_max_evaluations = args.max_evaluations
    config_population_size = args.population_size
    config_offspring_population_size = config_population_size
    config_probability_mutation = args.mutation_probability
    config_probability_mutation_add_variable = args.add_variable_probability
    config_probability_mutation_remove_variable = args.remove_variable_probability
    config_probability_crossover = args.crossover_probability
    config_solution_length = 300
    config_assambly_lines = False  # True means fitness = code lines, False means fitness = runtime
    config_dictionary_preloaded = False  # True for load an initial dictionary

    config_dictionary_name = "dictionarys/llvm_dict_runtimes.data"
    config_verbose = True
    config_jobid = args.job_id or str(args.seed)
    confi_cluster = str(args.cluster)
    config_runs = args.runs

    config_upper_bound_n_variables = 100
    config_lower_bound_n_variables = 10

    os.makedirs("./output", exist_ok=True)

    bench_route = "./clustered_benchmarks/clustering_benchmarks/" + confi_cluster
    bc_directory = (
        "clustered_benchmarks/clustering_benchmarks/"
        + confi_cluster
        + "/bc/benchmarks_all/all.bc"
    )
    result_path = f"./output/results_{config_population_size}_{config_offspring_population_size}_{config_jobid}.data"
    solutions_path = f"./output/solutions_{config_population_size}_{config_offspring_population_size}_{config_jobid}.data"
    run_log_path = f"./output/runlog_{config_population_size}_{config_offspring_population_size}_{config_jobid}.json"

    run_log = {
        "status": "started",
        "started_at": now_iso(),
        "ended_at": None,
        "duration_seconds": None,
        "process": {
            "argv": sys.argv,
            "cwd": os.getcwd(),
            "pid": os.getpid(),
            "python_executable": sys.executable,
            "python_version": sys.version,
            "platform": platform.platform(),
            "hostname": platform.node(),
            "cpu_count": os.cpu_count(),
            "conda_default_env": os.environ.get("CONDA_DEFAULT_ENV"),
            "conda_prefix": os.environ.get("CONDA_PREFIX"),
        },
        "configuration": {
            "seed": args.seed,
            "cluster": confi_cluster,
            "job_id": config_jobid,
            "max_evaluations": config_max_evaluations,
            "population_size": config_population_size,
            "offspring_population_size": config_offspring_population_size,
            "mutation_probability": config_probability_mutation,
            "add_variable_probability": config_probability_mutation_add_variable,
            "remove_variable_probability": config_probability_mutation_remove_variable,
            "crossover_probability": config_probability_crossover,
            "selection": args.selection,
            "solution_length": config_solution_length,
            "assambly_lines": config_assambly_lines,
            "dictionary_preloaded": config_dictionary_preloaded,
            "dictionary_name": config_dictionary_name,
            "verbose": config_verbose,
            "runs": config_runs,
            "upper_bound_n_variables": config_upper_bound_n_variables,
            "lower_bound_n_variables": config_lower_bound_n_variables,
        },
        "paths": {
            "bench_route": bench_route,
            "bc_directory": bc_directory,
            "results_path": result_path,
            "solutions_path": solutions_path,
            "run_log_path": run_log_path,
            "artifacts_path": f"./output/artifacts_{config_jobid}.jsonl",
            "probabilities_path": "probabilities_{}.data".format(config_jobid),
        },
        "benchmarks": None,
        "operator_names": {
            "mutation": "IntegerPolynomialVariableSizeMutation",
            "crossover": "IntegerLCSCrossover",
            "selection": args.selection,
        },
        "algorithm": {
            "name": None,
            "total_computing_time": None,
            "evaluations": None,
        },
        "problem": {
            "name": None,
            "onebyone": None,
            "phenotype": None,
            "epoch": None,
            "dictionary_size": None,
            "artifact_counter": None,
        },
        "results": {
            "best_solution": None,
            "best_solution_length": None,
            "objectives": None,
            "fitness": None,
        },
        "files": {},
        "exception": None,
    }
    write_json_log(run_log_path, run_log)

    algorithm = None
    problem = None
    try:
        list_benchmarks_with_route = [
            x for x in listdir(bench_route) if x != "bc" and x != "binaries" and x != "benchmarks_all"
        ]
        run_log["benchmarks"] = {
            "count": len(list_benchmarks_with_route),
            "names": sorted(list_benchmarks_with_route),
            "bench_route_exists": os.path.exists(bench_route),
            "bc_directory_exists": os.path.exists(bc_directory),
        }

        if os.path.exists("probabilities_{}.data".format(config_jobid)):
            os.remove("probabilities_{}.data".format(config_jobid))

        problem = optimizationLLVMproblem(
            max_evaluations=config_max_evaluations,
            population_size=config_population_size,
            offspring_population_size=config_offspring_population_size,
            solution_length=config_solution_length,
            dictionary_preloaded=config_dictionary_preloaded,
            dictionary_name=config_dictionary_name,
            assambly_lines=config_assambly_lines,
            verbose=config_verbose,
            jobid=config_jobid,
            bc_directory=bc_directory,
            runs=config_runs,
            upper_bound_variables=config_upper_bound_n_variables,
            lower_bound_variables=config_lower_bound_n_variables,
        )
        run_log["problem"]["name"] = problem.name()

        algorithm = NSGAII(
            problem=problem,
            population_size=config_population_size,
            offspring_population_size=config_offspring_population_size,
            mutation=IntegerPolynomialVariableSizeMutation(
                config_probability_mutation,
                prob_add_var=config_probability_mutation_add_variable,
                prob_remove_var=config_probability_mutation_remove_variable,
            ),
            crossover=IntegerLCSCrossover(config_probability_crossover),
            selection=build_selection_operator(args.selection),
            termination_criterion=StoppingByEvaluations(max_evaluations=config_max_evaluations),
            jobid=config_jobid,
        )
        run_log["algorithm"]["name"] = algorithm.get_name()

        algorithm.run()

        with open(result_path, "w") as file:
            file.write("\nSettings:")
            file.write(f"\n\tAlgorithm: {algorithm.get_name()}")
            file.write(f"\n\tProblem: {problem.name()}")
            file.write(f"\n\tComputing time: {algorithm.total_computing_time} seconds")
            file.write(f"\n\tMax evaluations: {config_max_evaluations}")
            file.write(f"\n\tPopulation size: {config_population_size}")
            file.write(f"\n\tOffspring population size: {config_offspring_population_size}")
            file.write(f"\n\tProbability mutation: {config_probability_mutation}")
            file.write(f"\n\tProbability add variable: {config_probability_mutation_add_variable}")
            file.write(f"\n\tProbability remove variable: {config_probability_mutation_remove_variable}")
            file.write(f"\n\tProbability crossover: {config_probability_crossover}")
            file.write(f"\n\tSelection: {args.selection}")
            file.write(f"\n\tSolution length: {config_solution_length}")
            file.write(f"\n\tOpt executed one by one: {problem.get_onebyone()} times")
            file.write("\nResults:")
            file.write(f"\n\tBest solution: {algorithm.get_result().variables}")
            file.write(f"\n\tFitness: {algorithm.get_result().objectives[0]}")

        best_solution = algorithm.get_result()
        run_log["status"] = "ok"
        run_log["algorithm"]["total_computing_time"] = algorithm.total_computing_time
        run_log["algorithm"]["evaluations"] = getattr(algorithm, "evaluations", None)
        run_log["problem"]["onebyone"] = problem.get_onebyone()
        run_log["problem"]["phenotype"] = getattr(problem, "phenotype", None)
        run_log["problem"]["epoch"] = getattr(problem, "epoch", None)
        run_log["problem"]["dictionary_size"] = len(getattr(problem, "dictionary", {}))
        run_log["problem"]["artifact_counter"] = getattr(problem.llvm, "artifact_counter", None)
        run_log["results"]["best_solution"] = best_solution.variables
        run_log["results"]["best_solution_length"] = len(best_solution.variables)
        run_log["results"]["objectives"] = best_solution.objectives
        run_log["results"]["fitness"] = best_solution.objectives[0]
        run_log["files"] = {
            "results_exists": os.path.exists(result_path),
            "results_size_bytes": os.path.getsize(result_path) if os.path.exists(result_path) else None,
            "solutions_exists": os.path.exists(solutions_path),
            "solutions_size_bytes": os.path.getsize(solutions_path) if os.path.exists(solutions_path) else None,
            "artifacts_exists": os.path.exists(getattr(problem.llvm, "artifact_log_path", "")),
            "artifacts_size_bytes": os.path.getsize(problem.llvm.artifact_log_path) if os.path.exists(problem.llvm.artifact_log_path) else None,
            "probabilities_exists": os.path.exists("probabilities_{}.data".format(config_jobid)),
        }

        print("\nSettings:")
        print(f"\tAlgorithm: {algorithm.get_name()}")
        print(f"\tProblem: {problem.name()}")
        print(f"\tComputing time: {algorithm.total_computing_time} seconds")
        print(f"\tMax evaluations: {config_max_evaluations}")
        print(f"\tPopulation size: {config_population_size}")
        print(f"\tOffspring population size: {config_offspring_population_size}")
        print(f"\tProbability mutation: {config_probability_mutation}")
        print(f"\tProbability add variable: {config_probability_mutation_add_variable}")
        print(f"\tProbability remove variable: {config_probability_mutation_remove_variable}")
        print(f"\tProbability crossover: {config_probability_crossover}")
        print(f"\tSelection: {args.selection}")
        print(f"\tSolution length: {config_solution_length}")
        print(f"\tOpt executed one by one: {problem.get_onebyone()} times")
        print("\nResults:")
        print(f"\tBest solution: {algorithm.get_result().variables}")
        print(f"\tFitness: {algorithm.get_result().objectives[0]}")
    except Exception as exc:
        run_log["status"] = "failed"
        run_log["exception"] = {
            "type": type(exc).__name__,
            "message": str(exc),
            "traceback": traceback.format_exc(),
        }
        if algorithm is not None:
            run_log["algorithm"]["name"] = algorithm.get_name()
            run_log["algorithm"]["total_computing_time"] = getattr(algorithm, "total_computing_time", None)
            run_log["algorithm"]["evaluations"] = getattr(algorithm, "evaluations", None)
        if problem is not None:
            run_log["problem"]["name"] = problem.name()
            run_log["problem"]["onebyone"] = problem.get_onebyone()
            run_log["problem"]["phenotype"] = getattr(problem, "phenotype", None)
            run_log["problem"]["epoch"] = getattr(problem, "epoch", None)
            run_log["problem"]["dictionary_size"] = len(getattr(problem, "dictionary", {}))
            run_log["problem"]["artifact_counter"] = getattr(problem.llvm, "artifact_counter", None)
        raise
    finally:
        run_log["ended_at"] = now_iso()
        run_log["duration_seconds"] = time.perf_counter() - perf_start
        run_log["process"]["finished_wall_time"] = time.time()
        run_log["process"]["started_wall_time"] = process_start
        write_json_log(run_log_path, run_log)


if __name__ == "__main__":
    main()
