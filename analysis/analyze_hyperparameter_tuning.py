#!/usr/bin/env python3
"""Summarize Bayesian and iRACE NSGA-II hyperparameter tuning artifacts.

The script is intentionally read-only with respect to tuning outputs. It uses
completed trial JSON files as the authoritative source and writes all derived
tables, diagnostics, plots, and cache files under the selected output folder.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple


PARAMETER_COLUMNS = [
    "population_size",
    "mutation_probability",
    "add_variable_probability",
    "remove_variable_probability",
    "crossover_probability",
    "selection",
]

DEFAULT_RUNTIME_ERROR_FRACTION = 0.10

TRIAL_COLUMNS = [
    "method",
    "trial_order",
    "job_id",
    "status",
    "returncode",
    "seed",
    "cluster",
    "hypervolume",
    "hypervolume_recomputed",
    "hypervolume_runtime_worst",
    "hypervolume_runtime_best",
    "hypervolume_uncertainty_width",
    "hypervolume_original_delta",
    "runtime_error_fraction",
    "irace_cost",
    "best_observed_runtime",
    "best_observed_length",
    "final_fitness",
    "best_solution_length",
    "computing_time",
    "computing_time_hours",
    "launcher_wall_time",
    "n_solution_rows",
    "n_reference_points",
    "n_artifact_events",
    "pareto_front_size",
    "optimizer_status",
    "optimizer_started_at",
    "optimizer_ended_at",
    "optimizer_duration_seconds",
    "optimizer_dictionary_size",
    "optimizer_epoch",
    "algorithm_evaluations",
    "benchmark_count",
    "benchmark_names",
    "optimizer_exception_type",
    "optimizer_exception_message",
    "reference_runtime",
    "reference_length",
    "bayes_trial_number",
    "irace_configuration_id",
    "irace_instance_id",
    *PARAMETER_COLUMNS,
    "trial_json_path",
    "trial_json_mtime",
    "source_run_dir",
    "recorded_stdout_path",
    "recorded_stderr_path",
    "recorded_solutions_path",
    "recorded_results_path",
    "recorded_run_log_path",
    "recorded_artifacts_path",
]

PARETO_COLUMNS = [
    "method",
    "trial_order",
    "job_id",
    "status",
    "hypervolume",
    "hypervolume_runtime_worst",
    "hypervolume_runtime_best",
    "point_index",
    "objective_runtime",
    "objective_runtime_low",
    "objective_runtime_high",
    "objective_length",
    *PARAMETER_COLUMNS,
]

ORPHAN_COLUMNS = [
    "method",
    "artifact_kind",
    "job_id",
    "path",
    "size_bytes",
    "mtime",
    "reason",
]


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Analyze completed Bayesian and iRACE hyperparameter tuning trials.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--bayes-dir",
        type=Path,
        default=Path("results/hyperparameter_tuning/bayes"),
        help="Bayesian run directory containing study metadata and a trials/ folder.",
    )
    parser.add_argument(
        "--irace-dir",
        type=Path,
        default=Path("results/hyperparameter_tuning/irace"),
        help="iRACE run directory containing scenario metadata and a trials/ folder.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("outputs/hyperparameter_tuning"),
        help="Directory where derived reports, tables, plots, and caches are written.",
    )
    parser.add_argument(
        "--top-n",
        type=int,
        default=10,
        help="Number of top trials/configurations to include in summary outputs.",
    )
    parser.add_argument(
        "--pareto-top-n",
        type=int,
        default=3,
        help="Number of top successful trials per method shown in the Pareto-front plot.",
    )
    parser.add_argument(
        "--rscript-command",
        default="Rscript",
        help="Command used for optional iRACE Rdata export.",
    )
    parser.add_argument(
        "--skip-irace-rdata",
        action="store_true",
        help="Skip optional extraction of native iRACE state from irace.Rdata.",
    )
    parser.add_argument(
        "--runtime-error-fraction",
        type=float,
        default=DEFAULT_RUNTIME_ERROR_FRACTION,
        help=(
            "Relative runtime measurement uncertainty used to recompute conservative "
            "and optimistic hypervolume intervals."
        ),
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--completed-only",
        dest="completed_only",
        action="store_true",
        default=True,
        help="Use only completed trial_*.json records as authoritative observations.",
    )
    mode.add_argument(
        "--include-incomplete",
        dest="completed_only",
        action="store_false",
        help="Include trial JSON records even if their status is started/incomplete.",
    )
    return parser.parse_args(argv)


def resolve_path(path: Path) -> Path:
    return path if path.is_absolute() else (Path.cwd() / path).resolve()


def utc_now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def read_json(path: Path) -> Optional[Dict[str, Any]]:
    try:
        with path.open() as handle:
            payload = json.load(handle)
        return payload if isinstance(payload, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def read_text_if_exists(path: Path) -> Optional[str]:
    try:
        return path.read_text()
    except OSError:
        return None


def file_metadata(path: Path, base: Optional[Path] = None) -> Dict[str, Any]:
    try:
        stat = path.stat()
    except OSError:
        return {
            "path": str(path),
            "exists": False,
            "size_bytes": None,
            "mtime": None,
        }

    display_path = str(path)
    if base is not None:
        try:
            display_path = str(path.relative_to(base))
        except ValueError:
            display_path = str(path)

    return {
        "path": display_path,
        "exists": True,
        "size_bytes": stat.st_size,
        "mtime": datetime.fromtimestamp(stat.st_mtime).astimezone().isoformat(timespec="seconds"),
    }


def first_value(*values: Any) -> Any:
    for value in values:
        if value is not None:
            return value
    return None


def numeric(value: Any) -> Optional[float]:
    if value is None or value == "":
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def integer(value: Any) -> Optional[int]:
    value = numeric(value)
    return int(value) if value is not None else None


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


def hypervolume_2d_min(points: Iterable[Tuple[float, float]], reference: Tuple[float, float]) -> float:
    valid_points = [
        (runtime, length)
        for runtime, length in points
        if math.isfinite(runtime)
        and math.isfinite(length)
        and runtime <= reference[0]
        and length <= reference[1]
    ]
    front = nondominated_min(valid_points)
    if not front:
        return 0.0

    area = 0.0
    previous_length = reference[1]
    for runtime, length in sorted(front):
        if length < previous_length:
            area += max(0.0, reference[0] - runtime) * max(0.0, previous_length - length)
            previous_length = length
    return area


def scaled_runtime_points(pareto_front: Sequence[Any], runtime_scale: float) -> List[Tuple[float, float]]:
    points: List[Tuple[float, float]] = []
    for point in pareto_front:
        if not isinstance(point, list) or len(point) < 2:
            continue
        runtime = numeric(point[0])
        length = numeric(point[1])
        if runtime is None or length is None:
            continue
        points.append((max(0.0, runtime * runtime_scale), length))
    return points


def as_json_string(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    return json.dumps(value, sort_keys=True)


def parse_datetime(value: Any) -> Optional[datetime]:
    if not isinstance(value, str) or not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def job_ids_from_name(name: str) -> List[str]:
    patterns = [
        r"bayes_\d{8}-\d{6}_t\d+_s\d+",
        r"irace_e\d+_i\d+_s\d+",
    ]
    ids: List[str] = []
    for pattern in patterns:
        ids.extend(re.findall(pattern, name))
    return ids


def bayes_trial_number(job_id: str) -> Optional[int]:
    match = re.search(r"_t(\d+)_", job_id or "")
    return int(match.group(1)) if match else None


def irace_ids(job_id: str) -> Tuple[Optional[int], Optional[int], Optional[int]]:
    match = re.search(r"irace_e(\d+)_i(\d+)_s(\d+)", job_id or "")
    if not match:
        return None, None, None
    return int(match.group(1)), int(match.group(2)), int(match.group(3))


def trials_dir_for(run_dir: Path) -> Path:
    return run_dir / "trials" if (run_dir / "trials").is_dir() else run_dir


def discover_trial_jsons(run_dir: Path) -> List[Path]:
    trials_dir = trials_dir_for(run_dir)
    if not trials_dir.is_dir():
        return []
    return sorted(trials_dir.glob("trial_*.json"))


def flatten_trial(
    method: str,
    run_dir: Path,
    trial_json: Path,
    repo_root: Path,
) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]], Dict[str, Any]]:
    payload = read_json(trial_json)
    metadata = file_metadata(trial_json, repo_root)
    if payload is None:
        return None, None, metadata

    run_log = payload.get("run_log") if isinstance(payload.get("run_log"), dict) else {}
    config = run_log.get("configuration") if isinstance(run_log.get("configuration"), dict) else {}
    algorithm = run_log.get("algorithm") if isinstance(run_log.get("algorithm"), dict) else {}
    benchmarks = run_log.get("benchmarks") if isinstance(run_log.get("benchmarks"), dict) else {}
    problem = run_log.get("problem") if isinstance(run_log.get("problem"), dict) else {}
    results = run_log.get("results") if isinstance(run_log.get("results"), dict) else {}
    exception = run_log.get("exception") if isinstance(run_log.get("exception"), dict) else {}
    params = payload.get("params") if isinstance(payload.get("params"), dict) else {}

    job_id = str(first_value(payload.get("job_id"), config.get("job_id"), trial_json.stem.replace("trial_", "")))
    ref = payload.get("reference_point") if isinstance(payload.get("reference_point"), list) else []
    irace_config_id, irace_instance_id, irace_seed_from_job = irace_ids(job_id)
    best_solution = first_value(payload.get("best_solution"), results.get("best_solution"))
    pareto_front = payload.get("pareto_front") if isinstance(payload.get("pareto_front"), list) else []
    benchmark_names = benchmarks.get("names") if isinstance(benchmarks.get("names"), list) else None

    row = {
        "method": method,
        "trial_order": None,
        "job_id": job_id,
        "status": first_value(payload.get("status"), run_log.get("status")),
        "returncode": payload.get("returncode"),
        "seed": first_value(payload.get("seed"), config.get("seed"), irace_seed_from_job),
        "cluster": first_value(payload.get("cluster"), config.get("cluster")),
        "hypervolume": payload.get("hypervolume"),
        "irace_cost": payload.get("irace_cost"),
        "best_observed_runtime": payload.get("best_observed_runtime"),
        "best_observed_length": payload.get("best_observed_length"),
        "final_fitness": first_value(payload.get("final_fitness"), results.get("fitness")),
        "best_solution_length": first_value(payload.get("best_solution_length"), results.get("best_solution_length")),
        "computing_time": first_value(payload.get("computing_time"), algorithm.get("total_computing_time")),
        "computing_time_hours": None,
        "launcher_wall_time": payload.get("launcher_wall_time"),
        "n_solution_rows": payload.get("n_solution_rows"),
        "n_reference_points": payload.get("n_reference_points"),
        "n_artifact_events": payload.get("n_artifact_events"),
        "pareto_front_size": len(pareto_front),
        "optimizer_status": run_log.get("status"),
        "optimizer_started_at": run_log.get("started_at"),
        "optimizer_ended_at": run_log.get("ended_at"),
        "optimizer_duration_seconds": run_log.get("duration_seconds"),
        "optimizer_dictionary_size": problem.get("dictionary_size"),
        "optimizer_epoch": problem.get("epoch"),
        "algorithm_evaluations": algorithm.get("evaluations"),
        "benchmark_count": benchmarks.get("count"),
        "benchmark_names": as_json_string(benchmark_names),
        "optimizer_exception_type": exception.get("type"),
        "optimizer_exception_message": exception.get("message"),
        "reference_runtime": ref[0] if len(ref) >= 1 else None,
        "reference_length": ref[1] if len(ref) >= 2 else None,
        "bayes_trial_number": bayes_trial_number(job_id),
        "irace_configuration_id": irace_config_id,
        "irace_instance_id": irace_instance_id,
        "population_size": first_value(params.get("population_size"), config.get("population_size")),
        "mutation_probability": first_value(params.get("mutation_probability"), config.get("mutation_probability")),
        "add_variable_probability": first_value(
            params.get("add_variable_probability"), config.get("add_variable_probability")
        ),
        "remove_variable_probability": first_value(
            params.get("remove_variable_probability"), config.get("remove_variable_probability")
        ),
        "crossover_probability": first_value(params.get("crossover_probability"), config.get("crossover_probability")),
        "selection": first_value(params.get("selection"), config.get("selection")),
        "trial_json_path": metadata["path"],
        "trial_json_mtime": metadata["mtime"],
        "source_run_dir": str(run_dir),
        "recorded_stdout_path": payload.get("stdout_path"),
        "recorded_stderr_path": payload.get("stderr_path"),
        "recorded_solutions_path": payload.get("solutions_path"),
        "recorded_results_path": payload.get("results_path"),
        "recorded_run_log_path": payload.get("run_log_path"),
        "recorded_artifacts_path": payload.get("artifacts_path"),
    }
    computing_time = numeric(row["computing_time"])
    row["computing_time_hours"] = computing_time / 3600.0 if computing_time is not None else None

    details = {
        "payload": payload,
        "best_solution": best_solution,
        "pareto_front": pareto_front,
        "sort_time": parse_datetime(row["optimizer_ended_at"])
        or parse_datetime(row["optimizer_started_at"])
        or parse_datetime(row["trial_json_mtime"]),
    }
    return row, details, metadata


def assign_trial_order(rows: List[Dict[str, Any]], details: Dict[str, Dict[str, Any]]) -> None:
    by_method: Dict[str, List[Dict[str, Any]]] = {}
    for row in rows:
        by_method.setdefault(str(row["method"]), []).append(row)

    for method, method_rows in by_method.items():
        if method == "bayes":
            def bayes_sort_key(row: Dict[str, Any]) -> Tuple[bool, int, str]:
                trial_number = integer(row.get("bayes_trial_number"))
                return (trial_number is None, trial_number if trial_number is not None else 10**12, row.get("job_id") or "")

            method_rows.sort(
                key=bayes_sort_key
            )
        else:
            method_rows.sort(
                key=lambda row: (
                    details.get(row["job_id"], {}).get("sort_time") or datetime.max.replace(tzinfo=timezone.utc),
                    integer(row.get("irace_configuration_id")) or 10**12,
                    integer(row.get("seed")) or 10**12,
                    row.get("job_id") or "",
                )
            )
        for index, row in enumerate(method_rows, start=1):
            row["trial_order"] = index


def load_trials(
    bayes_dir: Path,
    irace_dir: Path,
    completed_only: bool,
    repo_root: Path,
) -> Tuple[List[Dict[str, Any]], Dict[str, Dict[str, Any]], List[Dict[str, Any]]]:
    rows: List[Dict[str, Any]] = []
    details: Dict[str, Dict[str, Any]] = {}
    incomplete_records: List[Dict[str, Any]] = []

    for method, run_dir in [("bayes", bayes_dir), ("irace", irace_dir)]:
        for trial_json in discover_trial_jsons(run_dir):
            row, detail, metadata = flatten_trial(method, run_dir, trial_json, repo_root)
            if row is None:
                incomplete_records.append(
                    {
                        "method": method,
                        "artifact_kind": "trial_json",
                        "job_id": "",
                        "path": metadata["path"],
                        "size_bytes": metadata["size_bytes"],
                        "mtime": metadata["mtime"],
                        "reason": "unreadable_or_invalid_json",
                    }
                )
                continue

            status = str(row.get("status") or "").lower()
            if completed_only and status in {"started", "running", "incomplete"}:
                incomplete_records.append(
                    {
                        "method": method,
                        "artifact_kind": "trial_json",
                        "job_id": row["job_id"],
                        "path": row["trial_json_path"],
                        "size_bytes": metadata["size_bytes"],
                        "mtime": metadata["mtime"],
                        "reason": f"status_{status}",
                    }
                )
                continue

            rows.append(row)
            if detail is not None:
                details[row["job_id"]] = detail

    assign_trial_order(rows, details)
    return rows, details, incomplete_records


def augment_runtime_uncertainty(
    rows: List[Dict[str, Any]],
    details: Dict[str, Dict[str, Any]],
    runtime_error_fraction: float,
) -> None:
    for row in rows:
        row["runtime_error_fraction"] = runtime_error_fraction
        row["hypervolume_recomputed"] = None
        row["hypervolume_runtime_worst"] = None
        row["hypervolume_runtime_best"] = None
        row["hypervolume_uncertainty_width"] = None
        row["hypervolume_original_delta"] = None

        detail = details.get(row["job_id"], {})
        pareto_front = detail.get("pareto_front") or []
        reference_runtime = numeric(row.get("reference_runtime"))
        reference_length = numeric(row.get("reference_length"))
        if reference_runtime is None or reference_length is None:
            continue

        reference = (reference_runtime, reference_length)
        if str(row.get("status")).lower() != "ok" or not pareto_front:
            row["hypervolume_recomputed"] = 0.0
            row["hypervolume_runtime_worst"] = 0.0
            row["hypervolume_runtime_best"] = 0.0
            row["hypervolume_uncertainty_width"] = 0.0
            nominal_hv = numeric(row.get("hypervolume"))
            row["hypervolume_original_delta"] = -nominal_hv if nominal_hv is not None else None
            continue

        nominal = hypervolume_2d_min(scaled_runtime_points(pareto_front, 1.0), reference)
        worst = hypervolume_2d_min(scaled_runtime_points(pareto_front, 1.0 + runtime_error_fraction), reference)
        best = hypervolume_2d_min(
            scaled_runtime_points(pareto_front, max(0.0, 1.0 - runtime_error_fraction)),
            reference,
        )
        original = numeric(row.get("hypervolume"))
        row["hypervolume_recomputed"] = nominal
        row["hypervolume_runtime_worst"] = worst
        row["hypervolume_runtime_best"] = best
        row["hypervolume_uncertainty_width"] = best - worst
        row["hypervolume_original_delta"] = nominal - original if original is not None else None


def ensure_output_dir(output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / ".cache").mkdir(parents=True, exist_ok=True)


def set_plot_environment(output_dir: Path) -> None:
    cache_dir = output_dir / ".cache"
    mpl_dir = cache_dir / "matplotlib"
    xdg_dir = cache_dir / "xdg"
    mpl_dir.mkdir(parents=True, exist_ok=True)
    xdg_dir.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("MPLBACKEND", "Agg")
    os.environ.setdefault("MPLCONFIGDIR", str(mpl_dir))
    os.environ.setdefault("XDG_CACHE_HOME", str(xdg_dir))


def import_analysis_libs(output_dir: Path) -> Tuple[Any, Any, Any]:
    set_plot_environment(output_dir)
    import pandas as pd
    import matplotlib.pyplot as plt

    try:
        import seaborn as sns
    except ImportError:
        sns = None

    if sns is not None:
        sns.set_theme(style="whitegrid", context="paper")
    return pd, plt, sns


def write_dataframe(df: Any, path: Path, columns: Optional[List[str]] = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if columns is not None:
        for column in columns:
            if column not in df.columns:
                df[column] = None
        df = df[columns]
    df.to_csv(path, index=False)


def successful(df: Any) -> Any:
    return df[df["status"].astype(str).str.lower().eq("ok")].copy()


def failed(df: Any) -> Any:
    return df[~df["status"].astype(str).str.lower().eq("ok")].copy()


def config_label_from_record(record: Dict[str, Any]) -> str:
    parts = []
    for column in PARAMETER_COLUMNS:
        value = record.get(column)
        if isinstance(value, float):
            value = f"{value:.6g}"
        parts.append(f"{column}={value}")
    return ", ".join(parts)


def add_uncertainty_rank_columns(pd: Any, aggregates: Any, scope_column: str) -> Any:
    if aggregates.empty:
        return aggregates

    chunks: List[Any] = []
    for scope, group in aggregates.groupby(scope_column, dropna=False):
        group = group.copy()
        ok = group[group["n_success"] > 0].copy()
        group["uncertainty_rank"] = None
        group["robustly_beaten_by_count"] = None
        group["robust_best_candidate"] = False
        if not ok.empty:
            worst = ok["hypervolume_runtime_worst_mean"]
            best = ok["hypervolume_runtime_best_mean"]
            best_conservative = worst.max()
            ranks: Dict[Any, int] = {}
            beaten_counts: Dict[Any, int] = {}
            robust_candidates: Dict[Any, bool] = {}
            for idx, row in ok.iterrows():
                row_best = row["hypervolume_runtime_best_mean"]
                beaten_by = int((worst > row_best).sum()) if pd.notna(row_best) else len(ok)
                ranks[idx] = beaten_by + 1
                beaten_counts[idx] = beaten_by
                robust_candidates[idx] = bool(pd.notna(row_best) and row_best >= best_conservative)
            group.loc[list(ranks), "uncertainty_rank"] = pd.Series(ranks)
            group.loc[list(beaten_counts), "robustly_beaten_by_count"] = pd.Series(beaten_counts)
            group.loc[list(robust_candidates), "robust_best_candidate"] = pd.Series(robust_candidates)
        chunks.append(group)

    return pd.concat(chunks, ignore_index=True)


def build_config_aggregates(pd: Any, df: Any, group_by_method: bool = True) -> Any:
    rows: List[Dict[str, Any]] = []
    group_columns = (["method"] if group_by_method else []) + PARAMETER_COLUMNS
    if df.empty:
        return pd.DataFrame(columns=group_columns)

    for keys, group in df.groupby(group_columns, dropna=False):
        if not isinstance(keys, tuple):
            keys = (keys,)
        key_values = dict(zip(group_columns, keys))
        ok = successful(group)
        failed_count = len(group) - len(ok)
        hv = ok["hypervolume"].dropna()
        hv_worst = ok["hypervolume_runtime_worst"].dropna()
        hv_best = ok["hypervolume_runtime_best"].dropna()
        hv_width = ok["hypervolume_uncertainty_width"].dropna()
        runtimes = ok["best_observed_runtime"].dropna()
        lengths = ok["best_observed_length"].dropna()
        compute_times = ok["computing_time"].dropna()
        method_sources = sorted(str(value) for value in group["method"].dropna().unique())
        row = {
            **key_values,
            "method": key_values.get("method", "combined"),
            "method_sources": ";".join(method_sources),
            "config_label": config_label_from_record(key_values),
            "n_trials": len(group),
            "n_success": len(ok),
            "n_failed": failed_count,
            "success_rate": len(ok) / len(group) if len(group) else None,
            "hypervolume_mean": hv.mean() if len(hv) else None,
            "hypervolume_std": hv.std(ddof=0) if len(hv) else None,
            "hypervolume_min": hv.min() if len(hv) else None,
            "hypervolume_median": hv.median() if len(hv) else None,
            "hypervolume_max": hv.max() if len(hv) else None,
            "hypervolume_runtime_worst_mean": hv_worst.mean() if len(hv_worst) else None,
            "hypervolume_runtime_worst_min": hv_worst.min() if len(hv_worst) else None,
            "hypervolume_runtime_worst_max": hv_worst.max() if len(hv_worst) else None,
            "hypervolume_runtime_best_mean": hv_best.mean() if len(hv_best) else None,
            "hypervolume_runtime_best_min": hv_best.min() if len(hv_best) else None,
            "hypervolume_runtime_best_max": hv_best.max() if len(hv_best) else None,
            "hypervolume_uncertainty_width_mean": hv_width.mean() if len(hv_width) else None,
            "best_runtime_min": runtimes.min() if len(runtimes) else None,
            "best_runtime_mean": runtimes.mean() if len(runtimes) else None,
            "best_length_min": lengths.min() if len(lengths) else None,
            "best_length_mean": lengths.mean() if len(lengths) else None,
            "computing_time_mean": compute_times.mean() if len(compute_times) else None,
            "computing_time_hours_mean": compute_times.mean() / 3600.0 if len(compute_times) else None,
            "job_ids": ";".join(str(value) for value in group["job_id"].tolist()),
        }
        rows.append(row)

    result = pd.DataFrame(rows)
    if not result.empty:
        result = add_uncertainty_rank_columns(pd, result, "method")
        result = result.sort_values(
            [
                "method",
                "uncertainty_rank",
                "hypervolume_runtime_worst_mean",
                "hypervolume_mean",
                "n_success",
            ],
            ascending=[True, True, False, False, False],
            na_position="last",
        )
    return result


def build_top_configurations(pd: Any, aggregates: Any, combined_aggregates: Any, top_n: int) -> Any:
    if aggregates.empty:
        return pd.DataFrame()

    candidates = aggregates[aggregates["n_success"] > 0].copy()
    combined_candidates = combined_aggregates[combined_aggregates["n_success"] > 0].copy()
    if candidates.empty and combined_candidates.empty:
        return pd.DataFrame()

    chunks: List[Any] = []
    for method, group in candidates.groupby("method", dropna=False):
        ranked = group.sort_values(
            ["uncertainty_rank", "hypervolume_runtime_worst_mean", "hypervolume_mean", "n_success"],
            ascending=[True, False, False, False],
            na_position="last",
        ).head(top_n)
        ranked = ranked.copy()
        ranked.insert(0, "ranking_scope", str(method))
        ranked.insert(1, "rank", range(1, len(ranked) + 1))
        chunks.append(ranked)

    if not candidates.empty:
        overall = candidates.sort_values(
            ["uncertainty_rank", "hypervolume_runtime_worst_mean", "hypervolume_mean", "n_success"],
            ascending=[True, False, False, False],
            na_position="last",
        ).head(top_n)
        overall = overall.copy()
        overall.insert(0, "ranking_scope", "overall_by_source")
        overall.insert(1, "rank", range(1, len(overall) + 1))
        chunks.append(overall)

    if not combined_candidates.empty:
        combined = combined_candidates.sort_values(
            ["uncertainty_rank", "hypervolume_runtime_worst_mean", "hypervolume_mean", "n_success"],
            ascending=[True, False, False, False],
            na_position="last",
        ).head(top_n)
        combined = combined.copy()
        combined.insert(0, "ranking_scope", "combined")
        combined.insert(1, "rank", range(1, len(combined) + 1))
        chunks.append(combined)
    return pd.concat(chunks, ignore_index=True)


def build_pairwise_hv_comparisons(pd: Any, aggregates: Any, combined_aggregates: Any) -> Any:
    comparison_rows: List[Dict[str, Any]] = []

    def add_scope(scope: str, group: Any) -> None:
        group = group[group["n_success"] > 0].copy()
        if len(group) < 2:
            return
        records = group.to_dict("records")
        for left_index in range(len(records)):
            for right_index in range(left_index + 1, len(records)):
                left = records[left_index]
                right = records[right_index]
                left_worst = numeric(left.get("hypervolume_runtime_worst_mean"))
                left_best = numeric(left.get("hypervolume_runtime_best_mean"))
                right_worst = numeric(right.get("hypervolume_runtime_worst_mean"))
                right_best = numeric(right.get("hypervolume_runtime_best_mean"))
                if left_worst is not None and right_best is not None and left_worst > right_best:
                    verdict = "left_robustly_better"
                elif right_worst is not None and left_best is not None and right_worst > left_best:
                    verdict = "right_robustly_better"
                else:
                    verdict = "indistinguishable_under_runtime_error"

                comparison_rows.append(
                    {
                        "scope": scope,
                        "left_method": left.get("method"),
                        "left_config_label": left.get("config_label"),
                        "left_hypervolume_mean": left.get("hypervolume_mean"),
                        "left_hypervolume_runtime_worst_mean": left_worst,
                        "left_hypervolume_runtime_best_mean": left_best,
                        "left_n_success": left.get("n_success"),
                        "left_job_ids": left.get("job_ids"),
                        "right_method": right.get("method"),
                        "right_config_label": right.get("config_label"),
                        "right_hypervolume_mean": right.get("hypervolume_mean"),
                        "right_hypervolume_runtime_worst_mean": right_worst,
                        "right_hypervolume_runtime_best_mean": right_best,
                        "right_n_success": right.get("n_success"),
                        "right_job_ids": right.get("job_ids"),
                        "verdict": verdict,
                    }
                )

    if not aggregates.empty:
        for method, group in aggregates.groupby("method", dropna=False):
            add_scope(str(method), group)
        add_scope("overall_by_source", aggregates)
    if not combined_aggregates.empty:
        add_scope("combined", combined_aggregates)

    return pd.DataFrame(comparison_rows)


def build_pareto_points(pd: Any, rows: List[Dict[str, Any]], details: Dict[str, Dict[str, Any]]) -> Any:
    point_rows: List[Dict[str, Any]] = []
    row_by_job = {row["job_id"]: row for row in rows}
    for job_id, detail in details.items():
        row = row_by_job.get(job_id)
        if row is None:
            continue
        for index, point in enumerate(detail.get("pareto_front") or [], start=1):
            if not isinstance(point, list) or len(point) < 2:
                continue
            runtime = numeric(point[0])
            length = numeric(point[1])
            error_fraction = numeric(row.get("runtime_error_fraction")) or DEFAULT_RUNTIME_ERROR_FRACTION
            if runtime is None or length is None:
                continue
            point_rows.append(
                {
                    "method": row["method"],
                    "trial_order": row["trial_order"],
                    "job_id": job_id,
                    "status": row["status"],
                    "hypervolume": row["hypervolume"],
                    "hypervolume_runtime_worst": row.get("hypervolume_runtime_worst"),
                    "hypervolume_runtime_best": row.get("hypervolume_runtime_best"),
                    "point_index": index,
                    "objective_runtime": runtime,
                    "objective_runtime_low": max(0.0, runtime * (1.0 - error_fraction)),
                    "objective_runtime_high": max(0.0, runtime * (1.0 + error_fraction)),
                    "objective_length": length,
                    **{column: row.get(column) for column in PARAMETER_COLUMNS},
                }
            )
    return pd.DataFrame(point_rows, columns=PARETO_COLUMNS)


def best_trial_records(rows: List[Dict[str, Any]], details: Dict[str, Dict[str, Any]], top_n: int) -> Dict[str, Any]:
    ok_rows = [
        row
        for row in rows
        if str(row.get("status")).lower() == "ok"
        and numeric(row.get("hypervolume_runtime_worst")) is not None
    ]
    ok_rows.sort(
        key=lambda row: (
            numeric(row.get("hypervolume_runtime_worst")) or -math.inf,
            numeric(row.get("hypervolume")) or -math.inf,
        ),
        reverse=True,
    )

    def compact(row: Dict[str, Any]) -> Dict[str, Any]:
        detail = details.get(row["job_id"], {})
        return {
            "method": row["method"],
            "trial_order": row["trial_order"],
            "job_id": row["job_id"],
            "seed": row["seed"],
            "cluster": row["cluster"],
            "hypervolume": row["hypervolume"],
            "hypervolume_runtime_worst": row.get("hypervolume_runtime_worst"),
            "hypervolume_runtime_best": row.get("hypervolume_runtime_best"),
            "hypervolume_uncertainty_width": row.get("hypervolume_uncertainty_width"),
            "runtime_error_fraction": row.get("runtime_error_fraction"),
            "best_observed_runtime": row["best_observed_runtime"],
            "best_observed_length": row["best_observed_length"],
            "final_fitness": row["final_fitness"],
            "best_solution_length": row["best_solution_length"],
            "computing_time_hours": row["computing_time_hours"],
            "parameters": {column: row.get(column) for column in PARAMETER_COLUMNS},
            "best_solution": detail.get("best_solution"),
            "pareto_front": detail.get("pareto_front"),
            "trial_json_path": row["trial_json_path"],
        }

    by_method: Dict[str, Any] = {}
    for method in sorted({row["method"] for row in rows}):
        method_ok = [row for row in ok_rows if row["method"] == method]
        by_method[method] = compact(method_ok[0]) if method_ok else None

    return {
        "generated_at": utc_now(),
        "best_by_method": by_method,
        "top_overall": [compact(row) for row in ok_rows[:top_n]],
    }


def collect_orphan_artifacts(
    bayes_dir: Path,
    irace_dir: Path,
    repo_root: Path,
    completed_job_ids: Iterable[str],
    incomplete_records: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    completed = set(completed_job_ids)
    records = list(incomplete_records)

    def add_path(path: Path, method_hint: Optional[str], kind: str, reason: str) -> None:
        job_ids = job_ids_from_name(path.name)
        if job_ids:
            for job_id in job_ids:
                if job_id in completed:
                    continue
                method = method_hint or ("bayes" if job_id.startswith("bayes_") else "irace")
                meta = file_metadata(path, repo_root)
                records.append(
                    {
                        "method": method,
                        "artifact_kind": kind,
                        "job_id": job_id,
                        "path": meta["path"],
                        "size_bytes": meta["size_bytes"],
                        "mtime": meta["mtime"],
                        "reason": reason,
                    }
                )
        elif "irace" in path.name or bayes_dir.name in path.name:
            meta = file_metadata(path, repo_root)
            records.append(
                {
                    "method": method_hint or ("bayes" if bayes_dir.name in path.name else "irace"),
                    "artifact_kind": kind,
                    "job_id": "",
                    "path": meta["path"],
                    "size_bytes": meta["size_bytes"],
                    "mtime": meta["mtime"],
                    "reason": f"{reason}_no_parseable_job_id",
                }
            )

    for method, run_dir in [("bayes", bayes_dir), ("irace", irace_dir)]:
        logs_dir = trials_dir_for(run_dir) / "logs"
        if logs_dir.is_dir():
            for path in sorted(logs_dir.iterdir()):
                if path.is_file():
                    add_path(path, method, "trial_log", "log_without_completed_trial_json")

    output_dir = repo_root / "output"
    if output_dir.is_dir():
        for path in sorted(output_dir.iterdir()):
            if not path.is_file():
                continue
            if bayes_dir.name in path.name:
                add_path(path, "bayes", "optimizer_output", "output_without_completed_trial_json")
            elif "irace_" in path.name:
                add_path(path, "irace", "optimizer_output", "output_without_completed_trial_json")

    unique: Dict[Tuple[str, str, str], Dict[str, Any]] = {}
    for record in records:
        key = (str(record.get("path")), str(record.get("job_id")), str(record.get("reason")))
        unique[key] = record
    return sorted(unique.values(), key=lambda record: (record.get("method") or "", record.get("mtime") or "", record.get("path") or ""))


def search_config_payload(
    bayes_dir: Path,
    irace_dir: Path,
    output_dir: Path,
    rows: List[Dict[str, Any]],
    orphan_count: int,
    args: argparse.Namespace,
    repo_root: Path,
) -> Dict[str, Any]:
    bayes_config_path = bayes_dir / "study_config.json"
    bayes_summary_path = bayes_dir / "study_summary.json"
    irace_config_path = irace_dir / "irace_config.json"
    irace_rdata_path = irace_dir / "irace.Rdata"
    source_files = [
        repo_root / "tune_nsgaii_hyperparams.py",
        repo_root / "tuning_bayes_perfect" / "tune_nsgaii_hyperparams.py",
        repo_root / "main_optimizacion.py",
        bayes_config_path,
        bayes_summary_path,
        irace_config_path,
        irace_dir / "parameters.txt",
        irace_dir / "scenario.txt",
        irace_dir / "instances.txt",
        irace_rdata_path,
    ]

    status_counts = {
        method: dict(Counter(str(row.get("status")) for row in rows if row.get("method") == method))
        for method in sorted({row.get("method") for row in rows})
    }

    return {
        "generated_at": utc_now(),
        "repo_root": str(repo_root),
        "output_dir": str(output_dir),
        "completed_only": args.completed_only,
        "runtime_error_model": {
            "fraction": args.runtime_error_fraction,
            "description": (
                "Runtime objectives are recomputed with runtime*(1+fraction) for "
                "conservative hypervolume and runtime*(1-fraction) for optimistic "
                "hypervolume. A pairwise HV advantage is treated as conclusive only "
                "when the conservative HV interval of one configuration is above the "
                "optimistic interval of the other."
            ),
        },
        "input_dirs": {
            "bayes": str(bayes_dir),
            "irace": str(irace_dir),
        },
        "observed_counts": {
            "completed_trial_jsons": len(rows),
            "by_method": dict(Counter(str(row.get("method")) for row in rows)),
            "status_by_method": status_counts,
            "orphan_or_incomplete_artifacts": orphan_count,
        },
        "bayes": {
            "study_config": read_json(bayes_config_path),
            "study_summary": read_json(bayes_summary_path),
            "study_config_file": file_metadata(bayes_config_path, repo_root),
            "study_summary_file": file_metadata(bayes_summary_path, repo_root),
        },
        "irace": {
            "irace_config": read_json(irace_config_path),
            "parameters_txt": read_text_if_exists(irace_dir / "parameters.txt"),
            "scenario_txt": read_text_if_exists(irace_dir / "scenario.txt"),
            "instances_txt": read_text_if_exists(irace_dir / "instances.txt"),
            "irace_config_file": file_metadata(irace_config_path, repo_root),
            "irace_rdata_file": file_metadata(irace_rdata_path, repo_root),
        },
        "source_file_metadata": [file_metadata(path, repo_root) for path in source_files],
        "cli": {
            "argv": sys.argv,
            "bayes_dir": str(args.bayes_dir),
            "irace_dir": str(args.irace_dir),
            "output_dir": str(args.output_dir),
            "top_n": args.top_n,
            "pareto_top_n": args.pareto_top_n,
            "runtime_error_fraction": args.runtime_error_fraction,
        },
    }


def export_irace_rdata(
    irace_dir: Path,
    output_dir: Path,
    rscript_command: str,
    skip: bool,
) -> Dict[str, Any]:
    rdata_path = irace_dir / "irace.Rdata"
    summary_path = output_dir / "irace_native_summary.json"
    all_configs_path = output_dir / "irace_all_configurations.csv"
    elites_path = output_dir / "irace_elite_configurations.csv"

    result = {
        "available": False,
        "skipped": bool(skip),
        "rdata_path": str(rdata_path),
        "summary_path": str(summary_path),
        "all_configurations_csv": None,
        "elite_configurations_csv": None,
        "error": None,
    }

    if skip:
        summary_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
        return result
    if not rdata_path.exists():
        result["error"] = "irace.Rdata not found"
        summary_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
        return result
    if shutil.which(rscript_command) is None:
        result["error"] = f"{rscript_command!r} not found on PATH"
        summary_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
        return result

    r_script_path = output_dir / ".cache" / "export_irace_rdata.R"
    r_script_path.write_text(
        """
args <- commandArgs(trailingOnly = TRUE)
rdata_path <- args[[1]]
all_configs_path <- args[[2]]
elites_path <- args[[3]]

nullable <- function(x) {
  if (is.null(x) || length(x) == 0 || all(is.na(x))) NULL else x[[1]]
}

payload <- list(available = TRUE)
load(rdata_path)
if (!exists("iraceResults")) {
  stop("iraceResults object not found")
}
res <- iraceResults
payload$irace_version <- nullable(res$irace.version)
payload$scenario_completed <- nullable(res$state$completed)
payload$current_budget <- nullable(res$state$currentBudget)
payload$experiments_used_so_far <- nullable(res$state$experimentsUsedSoFar)
payload$remaining_budget <- nullable(res$state$remainingBudget)
payload$index_iteration <- nullable(res$state$indexIteration)
payload$nb_configurations <- nullable(res$state$nbConfigurations)
payload$nb_iterations <- nullable(res$state$nbIterations)
payload$max_experiments <- nullable(res$scenario$maxExperiments)
payload$parallel <- nullable(res$scenario$parallel)
payload$seed <- nullable(res$scenario$seed)
payload$elite_ids <- if (!is.null(res$state$eliteConfigurations$.ID.)) {
  as.integer(res$state$eliteConfigurations$.ID.)
} else {
  integer(0)
}
payload$n_all_configurations <- if (!is.null(res$allConfigurations)) nrow(res$allConfigurations) else 0
payload$n_elite_configurations <- if (!is.null(res$state$eliteConfigurations)) {
  nrow(res$state$eliteConfigurations)
} else {
  0
}
if (!is.null(res$allConfigurations)) {
  write.csv(res$allConfigurations, file = all_configs_path, row.names = FALSE)
}
if (!is.null(res$state$eliteConfigurations)) {
  write.csv(res$state$eliteConfigurations, file = elites_path, row.names = FALSE)
}

scalar <- function(x) {
  if (is.null(x) || length(x) == 0 || is.na(x[[1]])) "" else as.character(x[[1]])
}
cat("BASE_EXPORT\\n")
cat("irace_version\\t", scalar(payload$irace_version), "\\n", sep = "")
cat("scenario_completed\\t", scalar(payload$scenario_completed), "\\n", sep = "")
cat("current_budget\\t", scalar(payload$current_budget), "\\n", sep = "")
cat("experiments_used_so_far\\t", scalar(payload$experiments_used_so_far), "\\n", sep = "")
cat("remaining_budget\\t", scalar(payload$remaining_budget), "\\n", sep = "")
cat("index_iteration\\t", scalar(payload$index_iteration), "\\n", sep = "")
cat("nb_configurations\\t", scalar(payload$nb_configurations), "\\n", sep = "")
cat("nb_iterations\\t", scalar(payload$nb_iterations), "\\n", sep = "")
cat("max_experiments\\t", scalar(payload$max_experiments), "\\n", sep = "")
cat("parallel\\t", scalar(payload$parallel), "\\n", sep = "")
cat("seed\\t", scalar(payload$seed), "\\n", sep = "")
cat("elite_ids\\t", paste(payload$elite_ids, collapse = ";"), "\\n", sep = "")
cat("n_all_configurations\\t", scalar(payload$n_all_configurations), "\\n", sep = "")
cat("n_elite_configurations\\t", scalar(payload$n_elite_configurations), "\\n", sep = "")
""".strip()
        + "\n"
    )

    completed = subprocess.run(
        [
            rscript_command,
            str(r_script_path),
            str(rdata_path),
            str(all_configs_path),
            str(elites_path),
        ],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=60,
    )
    if completed.returncode != 0:
        result["error"] = completed.stderr.strip() or f"{rscript_command} exited with {completed.returncode}"
        summary_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
        return result

    if completed.stdout.startswith("BASE_EXPORT\n"):
        parsed = {}
        for line in completed.stdout.splitlines()[1:]:
            if "\t" not in line:
                continue
            key, value = line.split("\t", 1)
            if key == "elite_ids":
                parsed[key] = [int(item) for item in value.split(";") if item]
            elif key in {
                "current_budget",
                "experiments_used_so_far",
                "remaining_budget",
                "index_iteration",
                "nb_configurations",
                "nb_iterations",
                "max_experiments",
                "parallel",
                "seed",
                "n_all_configurations",
                "n_elite_configurations",
            }:
                parsed[key] = int(float(value)) if value else None
            else:
                parsed[key] = value or None
    else:
        try:
            parsed = json.loads(completed.stdout)
        except json.JSONDecodeError as exc:
            result["error"] = f"Could not parse Rscript output: {exc}"
            summary_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
            return result

    result.update(parsed)
    result["available"] = True
    result["all_configurations_csv"] = str(all_configs_path) if all_configs_path.exists() else None
    result["elite_configurations_csv"] = str(elites_path) if elites_path.exists() else None
    summary_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return result


def save_plot(fig: Any, output_dir: Path, name: str) -> None:
    for suffix in [".png", ".pdf"]:
        fig.savefig(output_dir / f"{name}{suffix}", dpi=220, bbox_inches="tight")


def empty_plot(plt: Any, output_dir: Path, name: str, message: str) -> None:
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.axis("off")
    ax.text(0.5, 0.5, message, ha="center", va="center")
    save_plot(fig, output_dir, name)
    plt.close(fig)


def marker_size_for_population(population: Any, min_pop: float, max_pop: float) -> float:
    value = numeric(population)
    if value is None:
        return 70.0
    if max_pop <= min_pop:
        return 80.0
    return 45.0 + 105.0 * ((value - min_pop) / (max_pop - min_pop))


def compact_population_values(values: Sequence[Any]) -> List[int]:
    numeric_values = sorted({int(value) for value in values if numeric(value) is not None})
    if len(numeric_values) <= 3:
        return numeric_values
    middle = numeric_values[len(numeric_values) // 2]
    return sorted({numeric_values[0], middle, numeric_values[-1]})


def plot_runtime_vs_hypervolume(
    plt: Any,
    ok: Any,
    plots_dir: Path,
    name: str,
    distinguish_method: bool,
) -> None:
    from matplotlib.lines import Line2D

    fig, ax = plt.subplots(figsize=(7.8, 4.8))
    method_colors = {"bayes": "#386cb0", "irace": "#f28e2b"}
    selection_colors = {
        "binary_tournament": "#4daf4a",
        "roulette_wheel": "#984ea3",
        "best_solution": "#377eb8",
    }
    selection_markers = {
        "binary_tournament": "o",
        "roulette_wheel": "s",
        "best_solution": "^",
    }
    min_pop = float(ok["population_size"].min())
    max_pop = float(ok["population_size"].max())

    for _, row in ok.iterrows():
        x = numeric(row["computing_time_hours"])
        y = numeric(row["hypervolume"])
        y_low = numeric(row["hypervolume_runtime_worst"])
        y_high = numeric(row["hypervolume_runtime_best"])
        if x is None or y is None or y_low is None or y_high is None:
            continue
        selection = str(row.get("selection"))
        method = str(row.get("method"))
        color = method_colors.get(method, "#555555") if distinguish_method else selection_colors.get(selection, "#555555")
        marker = selection_markers.get(selection, "o") if distinguish_method else "o"
        size = marker_size_for_population(row.get("population_size"), min_pop, max_pop)
        ax.vlines(x, y_low, y_high, color=color, alpha=0.22, linewidth=1.1)
        ax.scatter(
            x,
            y,
            s=size,
            c=color,
            marker=marker,
            edgecolors="white",
            linewidths=0.7,
            alpha=0.86,
            zorder=3,
        )

    # ax.set_title("Runtime vs Hypervolume" if distinguish_method else "Runtime vs Hypervolume (Pooled Search)")
    ax.set_xlabel("Computing time (hours)")
    ax.set_ylabel("Hypervolume (line: +/-10% runtime interval)")
    ax.grid(True, linewidth=0.35, alpha=0.35)

    handles: List[Any] = [
        Line2D([0], [0], color="#777777", lw=1.4, alpha=0.55, label="10% HV interval"),
    ]
    if distinguish_method:
        handles.extend(
            [
                Line2D([0], [0], marker="o", color="w", markerfacecolor=color, label=method, markersize=7)
                for method, color in method_colors.items()
                if method in set(ok["method"].astype(str))
            ]
        )
        handles.extend(
            [
                Line2D(
                    [0],
                    [0],
                    marker=marker,
                    color="#444444",
                    linestyle="None",
                    label=selection,
                    markersize=7,
                )
                for selection, marker in selection_markers.items()
                if selection in set(ok["selection"].astype(str))
            ]
        )
    else:
        handles.extend(
            [
                Line2D([0], [0], marker="o", color="w", markerfacecolor=color, label=selection, markersize=7)
                for selection, color in selection_colors.items()
                if selection in set(ok["selection"].astype(str))
            ]
        )

    for population in compact_population_values(ok["population_size"].tolist()):
        size = marker_size_for_population(population, min_pop, max_pop)
        handles.append(
            Line2D(
                [0],
                [0],
                marker="o",
                color="#666666",
                markerfacecolor="#dddddd",
                linestyle="None",
                label=f"pop {population}",
                markersize=max(4.5, math.sqrt(size)),
            )
        )

    ax.legend(
        handles=handles,
        loc="upper left",
        bbox_to_anchor=(1.01, 1.0),
        frameon=False,
        fontsize="small",
        handletextpad=0.6,
        labelspacing=0.45,
        borderaxespad=0.0,
    )
    save_plot(fig, plots_dir, name)
    plt.close(fig)


def plot_parameter_effects_combined(plt: Any, sns: Any, ok: Any, plots_dir: Path) -> None:
    selection_colors = {
        "binary_tournament": "#4daf4a",
        "roulette_wheel": "#984ea3",
        "best_solution": "#377eb8",
    }
    fig, axes = plt.subplots(2, 3, figsize=(13, 7.5))
    for column, ax in zip(PARAMETER_COLUMNS, axes.ravel()):
        if column == "selection":
            if sns is not None:
                sns.boxplot(data=ok, x=column, y="hypervolume", ax=ax, color="#e7edf3")
                sns.stripplot(
                    data=ok,
                    x=column,
                    y="hypervolume",
                    ax=ax,
                    hue=column,
                    palette=selection_colors,
                    alpha=0.72,
                    size=4,
                    legend=False,
                )
            else:
                ok.boxplot(column="hypervolume", by=column, ax=ax)
            ax.tick_params(axis="x")#, rotation=25)
        else:
            for _, row in ok.iterrows():
                x = numeric(row[column])
                y = numeric(row["hypervolume"])
                y_low = numeric(row["hypervolume_runtime_worst"])
                y_high = numeric(row["hypervolume_runtime_best"])
                if x is None or y is None or y_low is None or y_high is None:
                    continue
                color = selection_colors.get(str(row.get("selection")), "#555555")
                ax.vlines(x, y_low, y_high, color=color, alpha=0.18, linewidth=0.9)
                ax.scatter(x, y, color=color, s=34, alpha=0.72, edgecolors="white", linewidths=0.4)
        # ax.set_title(column)
        ax.set_xlabel(column)
        if column == "population_size" or column == "remove_variable_probability":
            ax.set_ylabel("Hypervolume")
    # fig.suptitle("Hypervolume by Parameter (Pooled Search)", y=1.02)
    fig.tight_layout()
    save_plot(fig, plots_dir, "parameter_effects_combined")
    plt.close(fig)


def generate_plots(pd: Any, plt: Any, sns: Any, df: Any, pareto_df: Any, output_dir: Path, pareto_top_n: int) -> None:
    plots_dir = output_dir / "plots"
    plots_dir.mkdir(parents=True, exist_ok=True)
    ok = successful(df)
    failed_df = failed(df)

    if ok.empty:
        for name in [
            "hypervolume_distribution",
            "best_so_far",
            "runtime_vs_hypervolume",
            "runtime_vs_hypervolume_combined",
            "parameter_effects",
            "parameter_effects_combined",
            "population_selection_heatmap",
            "top_pareto_fronts",
        ]:
            empty_plot(plt, plots_dir, name, "No successful trials available")
    else:
        fig, ax = plt.subplots(figsize=(7, 4))
        if sns is not None:
            sns.boxplot(data=ok, x="method", y="hypervolume", ax=ax, color="#d9e6f2")
            sns.stripplot(data=ok, x="method", y="hypervolume", ax=ax, color="#253858", size=4, alpha=0.75)
        else:
            ok.boxplot(column="hypervolume", by="method", ax=ax)
        ax.set_title("Hypervolume Distribution")
        ax.set_xlabel("Tuning method")
        ax.set_ylabel("Hypervolume")
        save_plot(fig, plots_dir, "hypervolume_distribution")
        plt.close(fig)

        fig, ax = plt.subplots(figsize=(8, 4.5))
        for method, group in ok.sort_values("trial_order").groupby("method"):
            series = group.sort_values("trial_order").copy()
            series["best_so_far"] = series["hypervolume"].cummax()
            ax.plot(series["trial_order"], series["best_so_far"], marker="o", label=str(method))
        ax.set_title("Best Hypervolume So Far")
        ax.set_xlabel("Completed trial order")
        ax.set_ylabel("Best hypervolume")
        ax.legend()
        save_plot(fig, plots_dir, "best_so_far")
        plt.close(fig)

        plot_runtime_vs_hypervolume(
            plt,
            ok,
            plots_dir,
            "runtime_vs_hypervolume",
            distinguish_method=True,
        )
        plot_runtime_vs_hypervolume(
            plt,
            ok,
            plots_dir,
            "runtime_vs_hypervolume_combined",
            distinguish_method=False,
        )

        fig, axes = plt.subplots(2, 3, figsize=(13, 7.5))
        parameter_axes = list(zip(PARAMETER_COLUMNS, axes.ravel()))
        for column, ax in parameter_axes:
            if column == "selection":
                if sns is not None:
                    sns.boxplot(data=ok, x=column, y="hypervolume", hue="method", ax=ax)
                else:
                    ok.boxplot(column="hypervolume", by=column, ax=ax)
                ax.tick_params(axis="x", rotation=25)
            else:
                if sns is not None:
                    sns.scatterplot(data=ok, x=column, y="hypervolume", hue="method", ax=ax, legend=False)
                else:
                    for method, group in ok.groupby("method"):
                        ax.scatter(group[column], group["hypervolume"], label=str(method), alpha=0.75)
            ax.set_title(column)
            ax.set_xlabel(column)
            ax.set_ylabel("Hypervolume")
        handles, labels = axes.ravel()[0].get_legend_handles_labels()
        if handles:
            fig.legend(handles, labels, loc="upper center", ncol=max(1, len(labels)))
            for ax in axes.ravel():
                legend = ax.get_legend()
                if legend:
                    legend.remove()
        fig.suptitle("Hypervolume by Tunable Parameter", y=1.02)
        fig.tight_layout()
        save_plot(fig, plots_dir, "parameter_effects")
        plt.close(fig)
        plot_parameter_effects_combined(plt, sns, ok, plots_dir)

        fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
        pivot_mean = ok.pivot_table(
            values="hypervolume",
            index="population_size",
            columns="selection",
            aggfunc="mean",
        )
        df_for_success = df.copy()
        df_for_success["is_success"] = df_for_success["status"].astype(str).str.lower().eq("ok").astype(float)
        pivot_success = df_for_success.pivot_table(
            values="is_success",
            index="population_size",
            columns="selection",
            aggfunc="mean",
        )
        if sns is not None:
            sns.heatmap(pivot_mean, annot=True, fmt=".2f", cmap="viridis", ax=axes[0])
            sns.heatmap(pivot_success, annot=True, fmt=".2f", cmap="mako", vmin=0, vmax=1, ax=axes[1])
        else:
            axes[0].imshow(pivot_mean.fillna(0).values)
            axes[1].imshow(pivot_success.fillna(0).values)
        axes[0].set_title("Mean hypervolume")
        axes[1].set_title("Success rate")
        for ax in axes:
            ax.set_xlabel("Selection")
            ax.set_ylabel("Population size")
        fig.tight_layout()
        save_plot(fig, plots_dir, "population_selection_heatmap")
        plt.close(fig)

        top_jobs: List[str] = []
        for _, group in ok.groupby("method"):
            top_jobs.extend(
                group.sort_values(
                    ["hypervolume_runtime_worst", "hypervolume"],
                    ascending=[False, False],
                )
                .head(pareto_top_n)["job_id"]
                .astype(str)
                .tolist()
            )
        top_points = pareto_df[pareto_df["job_id"].astype(str).isin(top_jobs)].copy()
        if top_points.empty:
            empty_plot(plt, plots_dir, "top_pareto_fronts", "No Pareto-front points available")
        else:
            fig, ax = plt.subplots(figsize=(7, 5))
            for job_id, group in top_points.sort_values(["job_id", "objective_runtime"]).groupby("job_id"):
                label_row = ok[ok["job_id"].astype(str).eq(str(job_id))].iloc[0]
                label = f"{label_row['method']} {job_id} (HV={label_row['hypervolume']:.2f})"
                ax.plot(group["objective_runtime"], group["objective_length"], marker="o", label=label)
            ax.set_title("Pareto Fronts for Top Trials")
            ax.set_xlabel("Runtime objective")
            ax.set_ylabel("Solution length objective")
            ax.legend(fontsize="small")
            save_plot(fig, plots_dir, "top_pareto_fronts")
            plt.close(fig)

    if failed_df.empty:
        empty_plot(plt, plots_dir, "failure_breakdown", "No failed trials available")
    else:
        fig, axes = plt.subplots(2, 2, figsize=(11, 7))
        charts = [
            ("method", "Failures by method"),
            ("optimizer_exception_type", "Failures by exception"),
            ("population_size", "Failures by population"),
            ("selection", "Failures by selection"),
        ]
        for ax, (column, title) in zip(axes.ravel(), charts):
            counts = failed_df[column].fillna("unknown").astype(str).value_counts().sort_index()
            ax.bar(counts.index, counts.values, color="#8f3f3f")
            ax.set_title(title)
            ax.set_ylabel("Failed trials")
            ax.tick_params(axis="x", rotation=30)
        fig.tight_layout()
        save_plot(fig, plots_dir, "failure_breakdown")
        plt.close(fig)


def markdown_table(rows: List[Dict[str, Any]], columns: List[str], max_rows: int = 10) -> str:
    rows = rows[:max_rows]
    if not rows:
        return "_No rows._"
    header = "| " + " | ".join(columns) + " |"
    divider = "| " + " | ".join(["---"] * len(columns)) + " |"
    body = []
    for row in rows:
        values = []
        for column in columns:
            value = row.get(column, "")
            if isinstance(value, float):
                value = f"{value:.6g}"
            values.append(str(value))
        body.append("| " + " | ".join(values) + " |")
    return "\n".join([header, divider, *body])


def write_summary(
    output_dir: Path,
    rows: List[Dict[str, Any]],
    aggregates: Any,
    combined_aggregates: Any,
    top_configs: Any,
    orphan_rows: List[Dict[str, Any]],
    irace_native: Dict[str, Any],
    top_n: int,
    runtime_error_fraction: float,
) -> None:
    status_counts = Counter((row["method"], str(row["status"])) for row in rows)
    ok_rows = [row for row in rows if str(row.get("status")).lower() == "ok"]
    best_by_method = []
    for method in sorted({row["method"] for row in rows}):
        candidates = [
            row
            for row in ok_rows
            if row["method"] == method and numeric(row.get("hypervolume_runtime_worst")) is not None
        ]
        candidates.sort(
            key=lambda row: (
                numeric(row.get("hypervolume_runtime_worst")) or -math.inf,
                numeric(row.get("hypervolume")) or -math.inf,
            ),
            reverse=True,
        )
        if candidates:
            best_by_method.append(candidates[0])

    combined_records = (
        combined_aggregates.sort_values(
            ["uncertainty_rank", "hypervolume_runtime_worst_mean", "hypervolume_mean", "n_success"],
            ascending=[True, False, False, False],
            na_position="last",
        ).to_dict("records")
        if not combined_aggregates.empty
        else []
    )

    lines = [
        "# Hyperparameter Tuning Analysis Summary",
        "",
        f"Generated: {utc_now()}",
        "",
        "## Completed Trial Counts",
        "",
        markdown_table(
            [
                {"method": method, "status": status, "count": count}
                for (method, status), count in sorted(status_counts.items())
            ],
            ["method", "status", "count"],
            max_rows=50,
        ),
        "",
        "## Best Completed Trial Per Method",
        "",
        (
            "The table below is sorted by conservative hypervolume, using "
            f"runtime*(1+{runtime_error_fraction:.0%}) in the objective."
        ),
        "",
        markdown_table(
            best_by_method,
            [
                "method",
                "job_id",
                "hypervolume",
                "hypervolume_runtime_worst",
                "hypervolume_runtime_best",
                "best_observed_runtime",
                "best_observed_length",
                "population_size",
                "selection",
                "computing_time_hours",
            ],
            max_rows=20,
        ),
        "",
        "## Top Configurations",
        "",
        (
            f"Configurations are ordered with {runtime_error_fraction:.0%} runtime uncertainty. "
            "`uncertainty_rank=1` means no other configuration robustly beats it."
        ),
        "",
        markdown_table(
            top_configs.to_dict("records") if not top_configs.empty else [],
            [
                "ranking_scope",
                "rank",
                "uncertainty_rank",
                "method",
                "robust_best_candidate",
                "hypervolume_mean",
                "hypervolume_runtime_worst_mean",
                "hypervolume_runtime_best_mean",
                "hypervolume_max",
                "n_success",
                "n_failed",
                "population_size",
                "selection",
            ],
            max_rows=max(top_n * 3, 10),
        ),
        "",
        "## Method-Agnostic Top Configurations",
        "",
        markdown_table(
            combined_records,
            [
                "uncertainty_rank",
                "robust_best_candidate",
                "method_sources",
                "hypervolume_mean",
                "hypervolume_runtime_worst_mean",
                "hypervolume_runtime_best_mean",
                "n_success",
                "n_failed",
                "population_size",
                "selection",
            ],
            max_rows=top_n,
        ),
        "",
        "## Diagnostics",
        "",
        f"- Completed trial JSON records parsed: {len(rows)}",
        f"- Successful trials: {len(ok_rows)}",
        f"- Failed trials: {len(rows) - len(ok_rows)}",
        f"- Incomplete/orphan artifact records: {len(orphan_rows)}",
        f"- Optional native iRACE Rdata export available: {bool(irace_native.get('available'))}",
        "",
        "## Generated Files",
        "",
        "- `all_trials.csv`",
        "- `successful_trials.csv`",
        "- `failed_trials.csv`",
        "- `config_aggregates.csv`",
        "- `config_aggregates_combined.csv`",
        "- `top_configurations.csv`",
        "- `pairwise_hv_comparisons.csv`",
        "- `pareto_front_points.csv`",
        "- `best_solutions.json`",
        "- `search_space_and_run_config.json`",
        "- `incomplete_or_orphan_artifacts.csv`",
        "- `plots/*.png` and `plots/*.pdf`",
        "",
        "This file is a data summary for later manuscript writing, not paper-ready prose.",
        "",
    ]
    (output_dir / "summary.md").write_text("\n".join(lines))


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    repo_root = Path.cwd().resolve()
    bayes_dir = resolve_path(args.bayes_dir)
    irace_dir = resolve_path(args.irace_dir)
    output_dir = resolve_path(args.output_dir)
    ensure_output_dir(output_dir)

    pd, plt, sns = import_analysis_libs(output_dir)

    rows, details, incomplete_records = load_trials(
        bayes_dir=bayes_dir,
        irace_dir=irace_dir,
        completed_only=args.completed_only,
        repo_root=repo_root,
    )
    augment_runtime_uncertainty(rows, details, args.runtime_error_fraction)
    df = pd.DataFrame(rows)
    for column in TRIAL_COLUMNS:
        if column not in df.columns:
            df[column] = None
    df = df[TRIAL_COLUMNS]

    for column in [
        "hypervolume",
        "hypervolume_recomputed",
        "hypervolume_runtime_worst",
        "hypervolume_runtime_best",
        "hypervolume_uncertainty_width",
        "hypervolume_original_delta",
        "runtime_error_fraction",
        "irace_cost",
        "best_observed_runtime",
        "best_observed_length",
        "final_fitness",
        "best_solution_length",
        "computing_time",
        "computing_time_hours",
        "launcher_wall_time",
        "mutation_probability",
        "add_variable_probability",
        "remove_variable_probability",
        "crossover_probability",
        "population_size",
    ]:
        df[column] = pd.to_numeric(df[column], errors="coerce")
    df = df.sort_values(["method", "trial_order", "job_id"], na_position="last").reset_index(drop=True)

    aggregates = build_config_aggregates(pd, df, group_by_method=True)
    combined_aggregates = build_config_aggregates(pd, df, group_by_method=False)
    top_configs = build_top_configurations(pd, aggregates, combined_aggregates, args.top_n)
    pairwise_comparisons = build_pairwise_hv_comparisons(pd, aggregates, combined_aggregates)
    pareto_df = build_pareto_points(pd, rows, details)
    orphan_rows = collect_orphan_artifacts(
        bayes_dir=bayes_dir,
        irace_dir=irace_dir,
        repo_root=repo_root,
        completed_job_ids=[row["job_id"] for row in rows],
        incomplete_records=incomplete_records,
    )
    orphan_df = pd.DataFrame(orphan_rows, columns=ORPHAN_COLUMNS)
    best_solutions = best_trial_records(rows, details, args.top_n)

    write_dataframe(df, output_dir / "all_trials.csv", TRIAL_COLUMNS)
    write_dataframe(successful(df), output_dir / "successful_trials.csv", TRIAL_COLUMNS)
    write_dataframe(failed(df), output_dir / "failed_trials.csv", TRIAL_COLUMNS)
    write_dataframe(aggregates, output_dir / "config_aggregates.csv")
    write_dataframe(combined_aggregates, output_dir / "config_aggregates_combined.csv")
    write_dataframe(top_configs, output_dir / "top_configurations.csv")
    write_dataframe(pairwise_comparisons, output_dir / "pairwise_hv_comparisons.csv")
    write_dataframe(pareto_df, output_dir / "pareto_front_points.csv", PARETO_COLUMNS)
    write_dataframe(orphan_df, output_dir / "incomplete_or_orphan_artifacts.csv", ORPHAN_COLUMNS)
    (output_dir / "best_solutions.json").write_text(
        json.dumps(best_solutions, indent=2, sort_keys=True, default=str) + "\n"
    )

    irace_native = export_irace_rdata(
        irace_dir=irace_dir,
        output_dir=output_dir,
        rscript_command=args.rscript_command,
        skip=args.skip_irace_rdata,
    )
    config_payload = search_config_payload(
        bayes_dir=bayes_dir,
        irace_dir=irace_dir,
        output_dir=output_dir,
        rows=rows,
        orphan_count=len(orphan_rows),
        args=args,
        repo_root=repo_root,
    )
    config_payload["irace"]["native_rdata_export"] = irace_native
    (output_dir / "search_space_and_run_config.json").write_text(
        json.dumps(config_payload, indent=2, sort_keys=True, default=str) + "\n"
    )

    generate_plots(pd, plt, sns, df, pareto_df, output_dir, args.pareto_top_n)
    write_summary(
        output_dir,
        rows,
        aggregates,
        combined_aggregates,
        top_configs,
        orphan_rows,
        irace_native,
        args.top_n,
        args.runtime_error_fraction,
    )

    counts = Counter(row["method"] for row in rows)
    status = Counter((row["method"], str(row["status"])) for row in rows)
    print(
        json.dumps(
            {
                "output_dir": str(output_dir),
                "completed_trials": dict(counts),
                "status_counts": {f"{method}:{state}": count for (method, state), count in status.items()},
                "orphan_or_incomplete_artifacts": len(orphan_rows),
                "irace_native_export_available": bool(irace_native.get("available")),
                "runtime_error_fraction": args.runtime_error_fraction,
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
