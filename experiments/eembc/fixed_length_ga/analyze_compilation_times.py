#!/usr/bin/env python3
"""Compare compilation times in solutions_*.data files grouped by pass length."""

from __future__ import annotations

import argparse
import csv
import math
import statistics
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Record:
    length: int
    filename: str
    line_no: int
    fitness: float
    t_compilation: float


@dataclass(frozen=True)
class ClassifiedRecord:
    record: Record
    explicit_fail: bool
    time_outlier_fail: bool

    @property
    def failed(self) -> bool:
        return self.explicit_fail or self.time_outlier_fail


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Lee ficheros output/solutions_*.data, agrupa por longitud de passes "
            "y calcula estadisticos del tiempo de compilacion."
        )
    )
    parser.add_argument(
        "--input-dir",
        type=Path,
        default=Path("output"),
        help="Directorio con los ficheros solutions_*.data (por defecto: output).",
    )
    parser.add_argument(
        "--files-per-size",
        type=int,
        default=5,
        help="Numero de ficheros por longitud. Usa 0 o negativo para leer todos.",
    )
    parser.add_argument(
        "--fitness-fail-threshold",
        type=float,
        default=1e12,
        help=(
            "Fitness a partir del cual se considera fallo explicito "
            "(por defecto: 1e12, cubre sys.maxsize)."
        ),
    )
    parser.add_argument(
        "--mad-multiplier",
        type=float,
        default=6.0,
        help=(
            "Multiplicador MAD para marcar tiempos anormalmente altos "
            "por longitud (por defecto: 6.0)."
        ),
    )
    parser.add_argument(
        "--iqr-multiplier",
        type=float,
        default=3.0,
        help="Fallback IQR cuando MAD es 0 (por defecto: 3.0).",
    )
    parser.add_argument(
        "--csv",
        type=Path,
        default=None,
        help="Ruta opcional para guardar el resumen en CSV.",
    )
    parser.add_argument(
        "--list-failed",
        action="store_true",
        help="Muestra ejemplos de individuos clasificados como fallo/anomalia.",
    )
    return parser.parse_args()


def filename_sort_key(path: Path) -> tuple[int, ...]:
    numbers = []
    for token in path.stem.split("_")[1:]:
        try:
            numbers.append(int(token))
        except ValueError:
            numbers.append(0)
    return tuple(numbers)


def pass_length_from_name(path: Path) -> int:
    parts = path.stem.split("_")
    if len(parts) < 2 or parts[0] != "solutions":
        raise ValueError(f"Nombre de fichero no esperado: {path.name}")
    return int(parts[1])


def discover_files(input_dir: Path, files_per_size: int) -> dict[int, list[Path]]:
    grouped: dict[int, list[Path]] = {}
    for path in sorted(input_dir.glob("solutions_*.data"), key=filename_sort_key):
        grouped.setdefault(pass_length_from_name(path), []).append(path)

    if files_per_size > 0:
        grouped = {
            length: paths[:files_per_size]
            for length, paths in grouped.items()
        }
    return dict(sorted(grouped.items()))


def parse_solution_file(path: Path, length: int) -> tuple[list[Record], list[str]]:
    records: list[Record] = []
    warnings: list[str] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_no, raw_line in enumerate(handle, start=1):
            line = raw_line.strip()
            if not line or line.startswith("epoch "):
                continue

            # La columna variables contiene una lista con espacios; las dos
            # ultimas columnas son siempre fitness y t_compilation.
            try:
                _, fitness_text, t_compilation_text = line.rsplit(maxsplit=2)
                fitness = float(fitness_text)
                t_compilation = float(t_compilation_text)
            except ValueError as exc:
                warnings.append(f"{path}:{line_no}: no se pudo parsear: {exc}")
                continue

            records.append(
                Record(
                    length=length,
                    filename=path.name,
                    line_no=line_no,
                    fitness=fitness,
                    t_compilation=t_compilation,
                )
            )
    return records, warnings


def percentile(values: list[float], q: float) -> float:
    if not values:
        return math.nan
    ordered = sorted(values)
    pos = (len(ordered) - 1) * q
    lower = math.floor(pos)
    upper = math.ceil(pos)
    if lower == upper:
        return ordered[int(pos)]
    weight = pos - lower
    return ordered[lower] * (1.0 - weight) + ordered[upper] * weight


def robust_high_threshold(
    values: list[float],
    mad_multiplier: float,
    iqr_multiplier: float,
) -> float:
    if len(values) < 4:
        return math.inf

    med = statistics.median(values)
    deviations = [abs(value - med) for value in values]
    mad = statistics.median(deviations)
    if mad > 0:
        return med + mad_multiplier * 1.4826 * mad

    q1 = percentile(values, 0.25)
    q3 = percentile(values, 0.75)
    iqr = q3 - q1
    if iqr > 0:
        return q3 + iqr_multiplier * iqr

    return math.inf


def mean(values: list[float]) -> float:
    return statistics.mean(values) if values else math.nan


def sample_std(values: list[float]) -> float:
    return statistics.stdev(values) if len(values) > 1 else math.nan


def format_float(value: float) -> str:
    if math.isnan(value):
        return "NA"
    if math.isinf(value):
        return "inf"
    return f"{value:.6f}"


def classify_records(
    records: list[Record],
    fitness_fail_threshold: float,
    mad_multiplier: float,
    iqr_multiplier: float,
) -> tuple[list[ClassifiedRecord], float]:
    non_explicit_times = [
        record.t_compilation
        for record in records
        if record.t_compilation >= 0 and record.fitness < fitness_fail_threshold
    ]
    threshold = robust_high_threshold(
        non_explicit_times,
        mad_multiplier=mad_multiplier,
        iqr_multiplier=iqr_multiplier,
    )

    classified = []
    for record in records:
        explicit_fail = (
            record.t_compilation < 0
            or record.fitness >= fitness_fail_threshold
        )
        time_outlier_fail = (
            not explicit_fail
            and math.isfinite(threshold)
            and record.t_compilation > threshold
        )
        classified.append(
            ClassifiedRecord(
                record=record,
                explicit_fail=explicit_fail,
                time_outlier_fail=time_outlier_fail,
            )
        )
    return classified, threshold


def summarize_length(
    length: int,
    files: list[Path],
    records: list[Record],
    args: argparse.Namespace,
) -> tuple[dict[str, object], list[ClassifiedRecord], float]:
    classified, threshold = classify_records(
        records,
        fitness_fail_threshold=args.fitness_fail_threshold,
        mad_multiplier=args.mad_multiplier,
        iqr_multiplier=args.iqr_multiplier,
    )

    ok_times = [
        item.record.t_compilation
        for item in classified
        if not item.failed
    ]
    failed = [item for item in classified if item.failed]
    failed_times = [
        item.record.t_compilation
        for item in failed
        if item.record.t_compilation >= 0
    ]

    row: dict[str, object] = {
        "length": length,
        "files": len(files),
        "rows": len(records),
        "ok_n": len(ok_times),
        "ok_mean_s": mean(ok_times),
        "ok_std_s": sample_std(ok_times),
        "failed_n": len(failed),
        "failed_mean_s": mean(failed_times),
        "failed_std_s": sample_std(failed_times),
        "failed_without_time_n": sum(
            1 for item in failed if item.record.t_compilation < 0
        ),
        "explicit_fail_n": sum(1 for item in classified if item.explicit_fail),
        "time_outlier_fail_n": sum(
            1 for item in classified if item.time_outlier_fail
        ),
        "outlier_threshold_s": threshold,
    }
    return row, failed, threshold


def print_summary(rows: list[dict[str, object]]) -> None:
    headers = [
        "len",
        "files",
        "rows",
        "ok_n",
        "ok_mean_s",
        "ok_std_s",
        "fail_n",
        "fail_mean_s",
        "fail_std_s",
        "fail_no_time",
        "fail_fitness",
        "fail_time",
        "time_thr_s",
    ]
    print(" ".join(f"{header:>14}" for header in headers))
    for row in rows:
        values = [
            row["length"],
            row["files"],
            row["rows"],
            row["ok_n"],
            format_float(float(row["ok_mean_s"])),
            format_float(float(row["ok_std_s"])),
            row["failed_n"],
            format_float(float(row["failed_mean_s"])),
            format_float(float(row["failed_std_s"])),
            row["failed_without_time_n"],
            row["explicit_fail_n"],
            row["time_outlier_fail_n"],
            format_float(float(row["outlier_threshold_s"])),
        ]
        print(" ".join(f"{str(value):>14}" for value in values))


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    fieldnames = [
        "length",
        "files",
        "rows",
        "ok_n",
        "ok_mean_s",
        "ok_std_s",
        "failed_n",
        "failed_mean_s",
        "failed_std_s",
        "failed_without_time_n",
        "explicit_fail_n",
        "time_outlier_fail_n",
        "outlier_threshold_s",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def print_failed_examples(failed_by_length: dict[int, list[ClassifiedRecord]]) -> None:
    print("\nEjemplos de fallos/anomalias:")
    for length, failed in failed_by_length.items():
        if not failed:
            continue
        print(f"\nLongitud {length}:")
        for item in failed[:10]:
            reason = "fitness/t_negativo" if item.explicit_fail else "tiempo_alto"
            record = item.record
            print(
                f"  {record.filename}:{record.line_no} "
                f"{reason} fitness={record.fitness} "
                f"t={record.t_compilation}"
            )
        if len(failed) > 10:
            print(f"  ... {len(failed) - 10} mas")


def main() -> int:
    args = parse_args()
    grouped_files = discover_files(args.input_dir, args.files_per_size)
    if not grouped_files:
        print(f"No se encontraron ficheros solutions_*.data en {args.input_dir}")
        return 1

    rows: list[dict[str, object]] = []
    failed_by_length: dict[int, list[ClassifiedRecord]] = {}
    warnings: list[str] = []

    for length, files in grouped_files.items():
        records: list[Record] = []
        for path in files:
            file_records, file_warnings = parse_solution_file(path, length)
            records.extend(file_records)
            warnings.extend(file_warnings)

        row, failed, _ = summarize_length(length, files, records, args)
        rows.append(row)
        failed_by_length[length] = failed

    print_summary(rows)

    if args.csv is not None:
        write_csv(args.csv, rows)
        print(f"\nCSV guardado en: {args.csv}")

    if args.list_failed:
        print_failed_examples(failed_by_length)

    if warnings:
        print("\nAvisos de parseo:")
        for warning in warnings[:20]:
            print(f"  {warning}")
        if len(warnings) > 20:
            print(f"  ... {len(warnings) - 20} avisos mas")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
