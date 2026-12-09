#!/usr/bin/env python3
import argparse
import ast
import csv
import json
import math
import os
import re
import shutil
import statistics
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple


SCRIPT_PATH = Path(__file__).resolve()
SCRIPT_DIR = SCRIPT_PATH.parent
REPO_ROOT = SCRIPT_DIR if (SCRIPT_DIR / "main_optimizacion.py").exists() else SCRIPT_DIR.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from jmetal.core.quality_indicator import HyperVolume
DEFAULT_REFERENCE_POINT = (0.80, 50.0)
POPULATION_CHOICES = [25, 50, 75, 100, 150]
SELECTION_CHOICES = ["binary_tournament", "roulette_wheel", "best_solution"]
FAILURE_COST = 1.0e12


def safe_name(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", value)


def resolve_output_dir(path: Optional[str], default_name: str) -> Path:
    if path is None:
        return REPO_ROOT / "tuning" / default_name

    output_dir = Path(path)
    if not output_dir.is_absolute():
        output_dir = REPO_ROOT / output_dir
    return output_dir


def parse_seed_list(value: str) -> List[int]:
    seeds = [int(item.strip()) for item in value.split(",") if item.strip()]
    if not seeds:
        raise ValueError("At least one seed is required")
    return seeds


def normalize_cluster_arg(value: str) -> str:
    cluster = str(value).strip()
    if "/" in cluster:
        return Path(cluster).name
    return cluster


def parse_solutions_file(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    if not path.exists():
        return rows

    with path.open() as file:
        for line in file:
            line = line.strip()
            if not line or line.startswith("epoch"):
                continue

            parts = line.split(maxsplit=5)
            if len(parts) < 5:
                continue

            try:
                rows.append(
                    {
                        "epoch": int(parts[0]),
                        "iter": int(parts[1]),
                        "fitness": float(parts[2]),
                        "length": int(parts[3]),
                        "compilation_time": float(parts[4]),
                        "variables": parts[5] if len(parts) > 5 else "",
                    }
                )
            except ValueError:
                continue

    return rows


def parse_results_file(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}

    text = path.read_text()

    def float_match(pattern: str) -> Optional[float]:
        match = re.search(pattern, text)
        return float(match.group(1)) if match else None

    def int_match(pattern: str) -> Optional[int]:
        match = re.search(pattern, text)
        return int(match.group(1)) if match else None

    best_solution: Optional[List[int]] = None
    solution_match = re.search(r"Best solution:\s*(\[[^\n]+])", text)
    if solution_match:
        try:
            best_solution = ast.literal_eval(solution_match.group(1))
        except (SyntaxError, ValueError):
            best_solution = None

    return {
        "computing_time": float_match(r"Computing time:\s*([0-9.eE+-]+)"),
        "max_evaluations": int_match(r"Max evaluations:\s*(\d+)"),
        "final_population_size": int_match(r"Population size:\s*(\d+)"),
        "final_offspring_population_size": int_match(r"Offspring population size:\s*(\d+)"),
        "final_fitness": float_match(r"Fitness:\s*([0-9.eE+-]+)"),
        "best_solution": best_solution,
        "best_solution_length": len(best_solution) if best_solution is not None else None,
    }


def parse_json_file(path: Path) -> Optional[Dict[str, Any]]:
    if not path.exists():
        return None
    try:
        with path.open() as file:
            return json.load(file)
    except json.JSONDecodeError:
        return None


def count_jsonl_rows(path: Path) -> int:
    if not path.exists():
        return 0
    with path.open() as file:
        return sum(1 for line in file if line.strip())


def nondominated_min(points: Iterable[Tuple[float, float]]) -> List[Tuple[float, float]]:
    unique_points = sorted(set(points))
    front: List[Tuple[float, float]] = []
    for point in unique_points:
        dominated = False
        for other in unique_points:
            if other == point:
                continue
            if (
                other[0] <= point[0]
                and other[1] <= point[1]
                and (other[0] < point[0] or other[1] < point[1])
            ):
                dominated = True
                break
        if not dominated:
            front.append(point)
    return front


def hypervolume_2d_fallback(
    front: Sequence[Tuple[float, float]], reference_point: Tuple[float, float]
) -> float:
    if not front:
        return 0.0

    area = 0.0
    previous_length = reference_point[1]
    for runtime, length in sorted(front):
        if length < previous_length:
            area += max(0.0, reference_point[0] - runtime) * max(0.0, previous_length - length)
            previous_length = length
    return area


def compute_hypervolume(
    front: Sequence[Tuple[float, float]], reference_point: Tuple[float, float]
) -> float:
    if not front:
        return 0.0

    try:
        return float(HyperVolume(reference_point=list(reference_point)).compute([list(point) for point in front]))
    except Exception:
        return hypervolume_2d_fallback(front, reference_point)


def metrics_from_outputs(
    params: Dict[str, Any],
    seed: int,
    cluster: str,
    job_id: str,
    returncode: int,
    command: Sequence[str],
    stdout_path: Path,
    stderr_path: Path,
    launcher_wall_time: float,
    reference_point: Tuple[float, float],
) -> Dict[str, Any]:
    population_size = int(params["population_size"])
    output_dir = REPO_ROOT / "output"
    solutions_path = output_dir / f"solutions_{population_size}_{population_size}_{job_id}.data"
    results_path = output_dir / f"results_{population_size}_{population_size}_{job_id}.data"
    run_log_path = output_dir / f"runlog_{population_size}_{population_size}_{job_id}.json"
    artifacts_path = output_dir / f"artifacts_{safe_name(job_id)}.jsonl"

    rows = parse_solutions_file(solutions_path)
    finite_rows = [
        row
        for row in rows
        if math.isfinite(row["fitness"])
        and math.isfinite(row["length"])
        and row["fitness"] < sys.maxsize
        and row["length"] < sys.maxsize
    ]
    reference_points = [
        (row["fitness"], float(row["length"]))
        for row in finite_rows
        if row["fitness"] <= reference_point[0] and row["length"] <= reference_point[1]
    ]
    front = nondominated_min(reference_points)
    hv = compute_hypervolume(front, reference_point)
    result_metrics = parse_results_file(results_path)
    run_log = parse_json_file(run_log_path)

    status = "ok" if returncode == 0 and solutions_path.exists() and results_path.exists() else "failed"
    best_runtime = min((row["fitness"] for row in finite_rows), default=None)
    best_length = min((row["length"] for row in finite_rows), default=None)

    return {
        "job_id": job_id,
        "status": status,
        "returncode": returncode,
        "seed": seed,
        "cluster": cluster,
        "params": params,
        "hypervolume": hv if status == "ok" else 0.0,
        "irace_cost": -hv if status == "ok" else FAILURE_COST,
        "reference_point": list(reference_point),
        "n_solution_rows": len(rows),
        "n_reference_points": len(reference_points),
        "pareto_front": [[runtime, length] for runtime, length in front],
        "best_observed_runtime": best_runtime,
        "best_observed_length": best_length,
        "launcher_wall_time": launcher_wall_time,
        "command": list(command),
        "stdout_path": str(stdout_path),
        "stderr_path": str(stderr_path),
        "solutions_path": str(solutions_path),
        "results_path": str(results_path),
        "run_log_path": str(run_log_path),
        "artifacts_path": str(artifacts_path),
        "n_artifact_events": count_jsonl_rows(artifacts_path),
        "run_log": run_log,
        **result_metrics,
    }


def flat_trial_row(metrics: Dict[str, Any]) -> Dict[str, Any]:
    params = metrics.get("params", {})
    run_log = metrics.get("run_log") or {}
    run_log_problem = run_log.get("problem", {})
    run_log_exception = run_log.get("exception") or {}
    return {
        "job_id": metrics.get("job_id"),
        "status": metrics.get("status"),
        "returncode": metrics.get("returncode"),
        "seed": metrics.get("seed"),
        "cluster": metrics.get("cluster"),
        "hypervolume": metrics.get("hypervolume"),
        "irace_cost": metrics.get("irace_cost"),
        "best_observed_runtime": metrics.get("best_observed_runtime"),
        "best_observed_length": metrics.get("best_observed_length"),
        "final_fitness": metrics.get("final_fitness"),
        "best_solution_length": metrics.get("best_solution_length"),
        "computing_time": metrics.get("computing_time"),
        "launcher_wall_time": metrics.get("launcher_wall_time"),
        "n_solution_rows": metrics.get("n_solution_rows"),
        "n_reference_points": metrics.get("n_reference_points"),
        "n_artifact_events": metrics.get("n_artifact_events"),
        "optimizer_status": run_log.get("status"),
        "optimizer_started_at": run_log.get("started_at"),
        "optimizer_ended_at": run_log.get("ended_at"),
        "optimizer_duration_seconds": run_log.get("duration_seconds"),
        "optimizer_dictionary_size": run_log_problem.get("dictionary_size"),
        "optimizer_exception_type": run_log_exception.get("type"),
        "population_size": params.get("population_size"),
        "mutation_probability": params.get("mutation_probability"),
        "add_variable_probability": params.get("add_variable_probability"),
        "remove_variable_probability": params.get("remove_variable_probability"),
        "crossover_probability": params.get("crossover_probability"),
        "selection": params.get("selection"),
        "stdout_path": metrics.get("stdout_path"),
        "stderr_path": metrics.get("stderr_path"),
        "solutions_path": metrics.get("solutions_path"),
        "results_path": metrics.get("results_path"),
        "run_log_path": metrics.get("run_log_path"),
        "artifacts_path": metrics.get("artifacts_path"),
    }


def write_trial_artifacts(metrics: Dict[str, Any], output_dir: Path) -> Dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    stem = "trial_" + safe_name(str(metrics["job_id"]))
    json_path = output_dir / f"{stem}.json"
    csv_path = output_dir / f"{stem}.csv"

    metrics["metrics_json_path"] = str(json_path)
    metrics["metrics_csv_path"] = str(csv_path)

    tmp_json_path = json_path.with_suffix(".json.tmp")
    with tmp_json_path.open("w") as file:
        json.dump(metrics, file, indent=2, sort_keys=True)
        file.write("\n")
    tmp_json_path.replace(json_path)

    row = flat_trial_row(metrics)
    with csv_path.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(row))
        writer.writeheader()
        writer.writerow(row)

    return metrics


def write_aggregate_csv(trials_dir: Path, csv_path: Path) -> None:
    rows: List[Dict[str, Any]] = []
    for path in sorted(trials_dir.glob("trial_*.json")):
        with path.open() as file:
            rows.append(flat_trial_row(json.load(file)))

    if not rows:
        return

    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def write_aggregate_jsonl(trials_dir: Path, jsonl_path: Path) -> None:
    jsonl_path.parent.mkdir(parents=True, exist_ok=True)
    with jsonl_path.open("w") as output:
        for path in sorted(trials_dir.glob("trial_*.json")):
            with path.open() as file:
                payload = json.load(file)
            output.write(json.dumps(payload, sort_keys=True))
            output.write("\n")


def environment_snapshot() -> Dict[str, Any]:
    return {
        "argv": sys.argv,
        "cwd": str(REPO_ROOT),
        "python_executable": sys.executable,
        "python_version": sys.version,
        "platform": sys.platform,
        "cpu_count": os.cpu_count(),
        "conda_default_env": os.environ.get("CONDA_DEFAULT_ENV"),
        "conda_prefix": os.environ.get("CONDA_PREFIX"),
        "timestamp": datetime.now().astimezone().isoformat(timespec="seconds"),
    }


def build_optimizer_command(params: Dict[str, Any], seed: int, cluster: str, job_id: str, args: argparse.Namespace) -> List[str]:
    return [
        sys.executable,
        str(REPO_ROOT / "main_optimizacion.py"),
        str(seed),
        normalize_cluster_arg(str(cluster)),
        "--job-id",
        job_id,
        "--population-size",
        str(params["population_size"]),
        "--mutation-probability",
        str(params["mutation_probability"]),
        "--add-variable-probability",
        str(params["add_variable_probability"]),
        "--remove-variable-probability",
        str(params["remove_variable_probability"]),
        "--crossover-probability",
        str(params["crossover_probability"]),
        "--selection",
        str(params["selection"]),
        "--max-evaluations",
        str(args.max_evaluations),
        "--runs",
        str(args.runs),
    ]


def execute_trial(
    params: Dict[str, Any],
    seed: int,
    cluster: str,
    job_id: str,
    output_dir: Path,
    args: argparse.Namespace,
    reference_point: Tuple[float, float],
) -> Dict[str, Any]:
    logs_dir = output_dir / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    safe_job_id = safe_name(job_id)
    stdout_path = logs_dir / f"{safe_job_id}.stdout.log"
    stderr_path = logs_dir / f"{safe_job_id}.stderr.log"
    command = build_optimizer_command(params, seed, cluster, job_id, args)

    start = time.time()
    try:
        with stdout_path.open("w") as stdout_file, stderr_path.open("w") as stderr_file:
            completed = subprocess.run(
                command,
                cwd=REPO_ROOT,
                stdout=stdout_file,
                stderr=stderr_file,
                text=True,
                timeout=args.timeout,
            )
        returncode = completed.returncode
    except subprocess.TimeoutExpired as exc:
        returncode = 124
        with stderr_path.open("a") as stderr_file:
            stderr_file.write(f"\nTrial timed out after {args.timeout} seconds: {exc}\n")
    except OSError as exc:
        returncode = 127
        with stderr_path.open("a") as stderr_file:
            stderr_file.write(f"\nFailed to launch optimizer: {exc}\n")

    launcher_wall_time = time.time() - start
    metrics = metrics_from_outputs(
        params=params,
        seed=seed,
        cluster=cluster,
        job_id=job_id,
        returncode=returncode,
        command=command,
        stdout_path=stdout_path,
        stderr_path=stderr_path,
        launcher_wall_time=launcher_wall_time,
        reference_point=reference_point,
    )
    return write_trial_artifacts(metrics, output_dir)


def params_from_args(args: argparse.Namespace) -> Dict[str, Any]:
    return {
        "population_size": args.population_size,
        "mutation_probability": args.mutation_probability,
        "add_variable_probability": args.add_variable_probability,
        "remove_variable_probability": args.remove_variable_probability,
        "crossover_probability": args.crossover_probability,
        "selection": args.selection,
    }


def sample_params(trial: Any) -> Dict[str, Any]:
    return {
        "population_size": trial.suggest_categorical("population_size", POPULATION_CHOICES),
        "mutation_probability": trial.suggest_float("mutation_probability", 0.02, 0.25),
        "add_variable_probability": trial.suggest_float("add_variable_probability", 0.00, 0.08),
        "remove_variable_probability": trial.suggest_float("remove_variable_probability", 0.00, 0.08),
        "crossover_probability": trial.suggest_float("crossover_probability", 0.70, 1.00),
        "selection": trial.suggest_categorical("selection", SELECTION_CHOICES),
    }


def reference_point_from_args(args: argparse.Namespace) -> Tuple[float, float]:
    return (args.reference_runtime, args.reference_length)


def command_run_trial(args: argparse.Namespace) -> int:
    output_dir = resolve_output_dir(args.output_dir, "manual")
    job_id = args.job_id or f"manual_{datetime.now().strftime('%Y%m%d-%H%M%S')}_s{args.seed}"
    cluster = normalize_cluster_arg(args.cluster)
    metrics = execute_trial(
        params=params_from_args(args),
        seed=args.seed,
        cluster=cluster,
        job_id=job_id,
        output_dir=output_dir,
        args=args,
        reference_point=reference_point_from_args(args),
    )

    if args.irace_cost:
        print(metrics["irace_cost"])
        return 0
    else:
        print(json.dumps({"job_id": job_id, "hypervolume": metrics["hypervolume"], "status": metrics["status"]}))
        print(f"metrics: {metrics['metrics_json_path']}")

    return 0 if metrics["status"] == "ok" else 1


def command_bayes(args: argparse.Namespace) -> int:
    import optuna

    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    run_dir = resolve_output_dir(args.output_dir, f"bayes_{timestamp}")
    run_label = safe_name(run_dir.name)
    trials_dir = run_dir / "trials"
    trials_dir.mkdir(parents=True, exist_ok=True)
    seeds = parse_seed_list(args.seeds)
    reference_point = reference_point_from_args(args)
    study_config = {
        "environment": environment_snapshot(),
        "args": vars(args),
        "search_space": {
            "population_size": POPULATION_CHOICES,
            "mutation_probability": [0.02, 0.25],
            "add_variable_probability": [0.00, 0.08],
            "remove_variable_probability": [0.00, 0.08],
            "crossover_probability": [0.70, 1.00],
            "selection": SELECTION_CHOICES,
        },
        "reference_point": list(reference_point),
        "seeds": seeds,
        "run_dir": str(run_dir),
        "trials_dir": str(trials_dir),
    }
    with (run_dir / "study_config.json").open("w") as file:
        json.dump(study_config, file, indent=2, sort_keys=True, default=str)
        file.write("\n")

    sampler = optuna.samplers.TPESampler(seed=args.sampler_seed)
    study = optuna.create_study(
        direction="maximize",
        sampler=sampler,
        study_name=args.study_name,
        storage=args.storage,
        load_if_exists=bool(args.storage),
    )

    def objective(trial: Any) -> float:
        params = sample_params(trial)
        metrics_for_trial: List[Dict[str, Any]] = []
        for seed in seeds:
            job_id = f"{run_label}_t{trial.number:04d}_s{seed}"
            metrics = execute_trial(
                params=params,
                seed=seed,
                cluster=args.cluster,
                job_id=job_id,
                output_dir=trials_dir,
                args=args,
                reference_point=reference_point,
            )
            metrics_for_trial.append(metrics)

        values = [metrics["hypervolume"] for metrics in metrics_for_trial]
        value = statistics.mean(values) if values else 0.0
        trial.set_user_attr("job_ids", [metrics["job_id"] for metrics in metrics_for_trial])
        trial.set_user_attr("metrics_json_paths", [metrics["metrics_json_path"] for metrics in metrics_for_trial])
        return value

    study.optimize(objective, n_trials=args.trials, n_jobs=args.parallel)

    write_aggregate_csv(trials_dir, run_dir / "trials.csv")
    write_aggregate_jsonl(trials_dir, run_dir / "trials.jsonl")
    summary = {
        "study_name": study.study_name,
        "best_value": study.best_value if len(study.trials) else None,
        "best_params": study.best_params if len(study.trials) else None,
        "n_trials": len(study.trials),
        "seeds": seeds,
        "reference_point": list(reference_point),
        "run_dir": str(run_dir),
        "study_config": str(run_dir / "study_config.json"),
        "trials_csv": str(run_dir / "trials.csv"),
        "trials_jsonl": str(run_dir / "trials.jsonl"),
    }
    with (run_dir / "study_summary.json").open("w") as file:
        json.dump(summary, file, indent=2, sort_keys=True)
        file.write("\n")

    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


def write_irace_files(args: argparse.Namespace) -> Dict[str, Path]:
    output_dir = resolve_output_dir(args.output_dir, "irace")
    output_dir.mkdir(parents=True, exist_ok=True)
    trials_dir = output_dir / "trials"
    trials_dir.mkdir(parents=True, exist_ok=True)

    parameters_path = output_dir / "parameters.txt"
    instances_path = output_dir / "instances.txt"
    scenario_path = output_dir / "scenario.txt"
    target_runner_path = output_dir / "target_runner.py"
    run_script_path = output_dir / "run_irace.sh"
    config_path = output_dir / "irace_config.json"

    parameters_path.write_text(
        "\n".join(
            [
                "population_size \"--population-size \" c (25,50,75,100,150)",
                "mutation_probability \"--mutation-probability \" r (0.02,0.25)",
                "add_variable_probability \"--add-variable-probability \" r (0.00,0.08)",
                "remove_variable_probability \"--remove-variable-probability \" r (0.00,0.08)",
                "crossover_probability \"--crossover-probability \" r (0.70,1.00)",
                "selection \"--selection \" c (\"binary_tournament\",\"roulette_wheel\",\"best_solution\")",
                "",
            ]
        )
    )

    instances_path.write_text(f"{args.cluster}\n")

    scenario_path.write_text(
        "\n".join(
            [
                f'parameterFile = "{parameters_path}"',
                f'execDir = "{REPO_ROOT}"',
                f'targetRunner = "{target_runner_path}"',
                f'trainInstancesFile = "{instances_path}"',
                f'logFile = "{output_dir / "irace.Rdata"}"',
                f"maxExperiments = {args.max_experiments}",
                f"parallel = {args.parallel}",
                "",
            ]
        )
    )

    target_runner_path.write_text(
        f"""#!/usr/bin/env python3
import os
import re
import subprocess
import sys


FAILURE_COST = {FAILURE_COST}
REPO_ROOT = {str(REPO_ROOT)!r}
SCRIPT = {str(SCRIPT_PATH)!r}
TRIALS_DIR = {str(trials_dir)!r}


def safe_name(value):
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", value)


def normalize_cluster(value):
    value = str(value).strip()
    if "/" in value:
        return value.rstrip("/").rsplit("/", 1)[-1]
    return value


def write_debug(message):
    try:
        os.makedirs(TRIALS_DIR, exist_ok=True)
        with open(os.path.join(TRIALS_DIR, "target_runner_debug.log"), "a") as file:
            file.write(message)
            file.write("\\n")
    except OSError:
        pass


def main():
    if len(sys.argv) < 5:
        print(FAILURE_COST)
        return 0

    experiment_id, instance_id, seed, instance = sys.argv[1:5]
    params = sys.argv[5:]
    if len(params) > 0 and not params[0].startswith("--"):
        params = params[1:]
    job_id = safe_name(f"irace_e{{experiment_id}}_i{{instance_id}}_s{{seed}}")
    cluster_id = normalize_cluster(instance)
    cmd = [
        "conda",
        "run",
        "-n",
        {args.conda_env!r},
        "python",
        SCRIPT,
        "run-trial",
        "--seed",
        str(seed),
        "--cluster",
        cluster_id,
        "--job-id",
        job_id,
        "--output-dir",
        TRIALS_DIR,
        "--max-evaluations",
        {str(args.max_evaluations)!r},
        "--runs",
        {str(args.runs)!r},
        "--reference-runtime",
        {str(args.reference_runtime)!r},
        "--reference-length",
        {str(args.reference_length)!r},
        "--irace-cost",
    ] + params

    completed = subprocess.run(cmd, cwd=REPO_ROOT, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if completed.stderr:
        write_debug(completed.stderr)
    lines = [line.strip() for line in completed.stdout.splitlines() if line.strip()]
    if completed.returncode != 0 or not lines:
        print(FAILURE_COST)
        return 0

    print(lines[-1])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
"""
    )
    target_runner_path.chmod(0o755)

    run_script_path.write_text(
        "\n".join(
            [
                "#!/usr/bin/env bash",
                "set -euo pipefail",
                f'Rscript -e "library(irace); irace(scenario = readScenario(\\"{scenario_path}\\"))"',
                "",
            ]
        )
    )
    run_script_path.chmod(0o755)

    config_payload = {
        "environment": environment_snapshot(),
        "args": vars(args),
        "reference_point": [args.reference_runtime, args.reference_length],
        "trials_dir": str(trials_dir),
        "files": {
            "parameters": str(parameters_path),
            "instances": str(instances_path),
            "scenario": str(scenario_path),
            "target_runner": str(target_runner_path),
            "run_script": str(run_script_path),
        },
    }
    with config_path.open("w") as file:
        json.dump(config_payload, file, indent=2, sort_keys=True, default=str)
        file.write("\n")

    return {
        "output_dir": output_dir,
        "config": config_path,
        "parameters": parameters_path,
        "instances": instances_path,
        "scenario": scenario_path,
        "target_runner": target_runner_path,
        "run_script": run_script_path,
    }


def command_irace_files(args: argparse.Namespace) -> int:
    paths = write_irace_files(args)
    print(json.dumps({name: str(path) for name, path in paths.items()}, indent=2, sort_keys=True))
    print(f"runner command: {paths['run_script']}")
    return 0


def command_irace(args: argparse.Namespace) -> int:
    paths = write_irace_files(args)
    if shutil.which("Rscript") is None:
        print("Rscript is not available on PATH; generated irace files but did not run irace.", file=sys.stderr)
        print(f"scenario: {paths['scenario']}", file=sys.stderr)
        return 1

    check = subprocess.run(
        ["Rscript", "-e", "quit(status = !requireNamespace('irace', quietly = TRUE))"],
        cwd=REPO_ROOT,
    )
    if check.returncode != 0:
        print("The R package 'irace' is not available; generated irace files but did not run irace.", file=sys.stderr)
        print(f"scenario: {paths['scenario']}", file=sys.stderr)
        return check.returncode

    cmd = ["Rscript", "-e", f"library(irace); irace(scenario = readScenario('{paths['scenario']}'))"]
    return subprocess.run(cmd, cwd=REPO_ROOT).returncode


def add_common_run_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--cluster", default="1", help="Cluster directory to tune on.")
    parser.add_argument("--max-evaluations", type=int, default=10000, help="NSGA-II max evaluations.")
    parser.add_argument("--runs", type=int, default=3, help="Benchmark runtime repetitions.")
    parser.add_argument("--reference-runtime", type=float, default=DEFAULT_REFERENCE_POINT[0])
    parser.add_argument("--reference-length", type=float, default=DEFAULT_REFERENCE_POINT[1])
    parser.add_argument("--timeout", type=float, default=None, help="Optional timeout per optimizer run in seconds.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Tune NSGA-II hyperparameters for main_optimizacion.py.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    bayes = subparsers.add_parser("bayes", help="Run Optuna TPE Bayesian search.")
    add_common_run_args(bayes)
    bayes.add_argument("--trials", type=int, default=150, help="Number of configurations to evaluate.")
    bayes.add_argument("--parallel", type=int, default=15, help="Concurrent Optuna trials.")
    bayes.add_argument("--seeds", default="1", help="Comma-separated seeds per configuration.")
    bayes.add_argument("--sampler-seed", type=int, default=2026, help="Seed for Optuna's TPE sampler.")
    bayes.add_argument("--study-name", default="nsgaii_pilot", help="Optuna study name.")
    bayes.add_argument("--storage", default=None, help="Optional Optuna storage URL.")
    bayes.add_argument("--output-dir", default=None, help="Directory for tuning metadata.")
    bayes.set_defaults(func=command_bayes)

    run_trial = subparsers.add_parser("run-trial", help="Run one concrete hyperparameter configuration.")
    add_common_run_args(run_trial)
    run_trial.add_argument("--seed", type=int, required=True, help="Random seed for this trial.")
    run_trial.add_argument("--job-id", default=None, help="Unique job id for output filenames.")
    run_trial.add_argument("--population-size", type=int, choices=POPULATION_CHOICES, default=100)
    run_trial.add_argument("--mutation-probability", type=float, default=0.1)
    run_trial.add_argument("--add-variable-probability", type=float, default=0.04)
    run_trial.add_argument("--remove-variable-probability", type=float, default=0.04)
    run_trial.add_argument("--crossover-probability", type=float, default=0.99)
    run_trial.add_argument("--selection", choices=SELECTION_CHOICES, default="binary_tournament")
    run_trial.add_argument("--output-dir", default=None, help="Directory for trial metadata.")
    run_trial.add_argument("--irace-cost", action="store_true", help="Print only the irace minimization cost.")
    run_trial.set_defaults(func=command_run_trial)

    irace_files = subparsers.add_parser("irace-files", help="Generate irace scenario and target runner files.")
    add_common_run_args(irace_files)
    irace_files.add_argument("--parallel", type=int, default=15, help="irace parallel setting.")
    irace_files.add_argument("--max-experiments", type=int, default=300, help="irace experiment budget.")
    irace_files.add_argument("--conda-env", default="tfm", help="Conda environment used by the irace runner.")
    irace_files.add_argument("--output-dir", default="tuning/irace", help="Directory for generated irace files.")
    irace_files.set_defaults(func=command_irace_files)

    irace = subparsers.add_parser("irace", help="Generate irace files and run irace if Rscript/irace are available.")
    add_common_run_args(irace)
    irace.add_argument("--parallel", type=int, default=15, help="irace parallel setting.")
    irace.add_argument("--max-experiments", type=int, default=300, help="irace experiment budget.")
    irace.add_argument("--conda-env", default="tfm", help="Conda environment used by the irace runner.")
    irace.add_argument("--output-dir", default="tuning/irace", help="Directory for generated irace files.")
    irace.set_defaults(func=command_irace)

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
