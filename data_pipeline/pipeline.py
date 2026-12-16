"""Core offline data pipeline operations for ShikshaSetu Rural Student Support System."""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Sequence

DEFAULT_REQUIRED_COLUMNS: tuple[str, ...] = (
    "student_id",
    "center_id",
    "state",
    "attendance_pct",
    "assessment_score",
)
VALID_MISSING_STRATEGIES: tuple[str, ...] = ("drop", "fill-zero", "keep")
VALID_REPORT_FORMATS: tuple[str, ...] = ("txt", "json", "csv")
NUMERIC_COLUMNS: tuple[str, ...] = ("attendance_pct", "assessment_score")


class PipelineError(Exception):
    """Raised when an input file, directory, or pipeline parameter is invalid."""


@dataclass
class CleanResult:
    """Summary of a CSV cleaning run."""

    input_path: Path
    output_path: Path | None
    input_rows: int
    output_rows: int
    duplicates_removed: int
    missing_handled: int
    values_clamped: int
    dry_run: bool = False


@dataclass
class ValidationResult:
    """Summary of CSV validation checks."""

    input_path: Path
    total_rows: int
    is_valid: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    output_path: Path | None = None


@dataclass
class ReportResult:
    """Summary statistics and formatted output for a report run."""

    input_path: Path
    output_path: Path | None
    report_format: str
    total_records: int
    avg_attendance: float
    avg_score: float
    at_risk_count: int
    grouped_stats: dict[str, dict[str, float | int]]
    rendered_output: str


def _validate_csv_input_path(path: Path) -> Path:
    """Verify that the input path exists, is a file, and has a .csv extension."""
    if not path.exists():
        raise PipelineError(f"Input file not found: '{path}'.")
    if not path.is_file():
        raise PipelineError(f"Input path is not a file: '{path}'.")
    if path.suffix.lower() != ".csv":
        raise PipelineError(
            f"Unsupported file type '{path.suffix or '<none>'}' for '{path}'. Expected a '.csv' file."
        )
    return path


def _ensure_output_parent(output_path: Path) -> None:
    """Ensure the parent directory for an output file exists."""
    parent = output_path.parent
    if parent and not parent.exists():
        try:
            parent.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise PipelineError(f"Cannot create output directory '{parent}': {exc}") from exc


def _load_csv_rows(input_path: Path) -> tuple[list[str], list[dict[str, str]]]:
    """Read a UTF-8 CSV file and return (fieldnames, rows)."""
    _validate_csv_input_path(input_path)
    try:
        with input_path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            if not reader.fieldnames:
                raise PipelineError(f"CSV file '{input_path}' is empty or missing a header row.")
            fieldnames = [name.strip() for name in reader.fieldnames]
            rows: list[dict[str, str]] = []
            for raw_row in reader:
                cleaned_row = {
                    (k.strip() if k is not None else ""): (v.strip() if v is not None else "")
                    for k, v in raw_row.items()
                    if k is not None
                }
                rows.append(cleaned_row)
    except UnicodeDecodeError as exc:
        raise PipelineError(f"Failed to decode '{input_path}' as UTF-8 CSV: {exc}") from exc
    except csv.Error as exc:
        raise PipelineError(f"Malformed CSV in '{input_path}': {exc}") from exc

    if not rows:
        raise PipelineError(f"CSV file '{input_path}' contains a header but no data rows.")
    return fieldnames, rows


def _parse_float(value: str) -> float | None:
    """Parse a numeric string, returning None if empty or invalid."""
    if value == "":
        return None
    try:
        return float(value)
    except ValueError:
        return None


def default_clean_output_path(input_path: Path) -> Path:
    """Return the default cleaned output path alongside the input file."""
    return input_path.with_name(f"{input_path.stem}_cleaned.csv")


def clean_csv(
    input_path: Path,
    output_path: Path | None = None,
    *,
    missing_strategy: str = "drop",
    deduplicate: bool = True,
    clamp_ranges: bool = True,
    dry_run: bool = False,
) -> CleanResult:
    """Clean and normalize a student log CSV file."""
    if missing_strategy not in VALID_MISSING_STRATEGIES:
        raise PipelineError(
            f"Invalid missing-strategy '{missing_strategy}'. "
            f"Choose from: {', '.join(VALID_MISSING_STRATEGIES)}."
        )

    fieldnames, rows = _load_csv_rows(input_path)
    resolved_output = None if dry_run else (output_path or default_clean_output_path(input_path))

    cleaned_rows: list[dict[str, str]] = []
    seen_keys: set[tuple[str, str]] = set()
    duplicates_removed = 0
    missing_handled = 0
    values_clamped = 0

    for row in rows:
        normalized = dict(row)
        if "student_id" in normalized:
            normalized["student_id"] = normalized["student_id"].upper()
        if "center_id" in normalized:
            normalized["center_id"] = normalized["center_id"].upper()
        if "state" in normalized:
            normalized["state"] = normalized["state"].title()

        has_missing_required = "student_id" in normalized and not normalized["student_id"]
        numeric_missing = False

        for col in NUMERIC_COLUMNS:
            if col not in normalized:
                continue
            parsed = _parse_float(normalized[col])
            if parsed is None:
                numeric_missing = True
                if missing_strategy == "fill-zero":
                    normalized[col] = "0.0"
            else:
                if clamp_ranges and (parsed < 0.0 or parsed > 100.0):
                    parsed = max(0.0, min(100.0, parsed))
                    values_clamped += 1
                normalized[col] = f"{parsed:.2f}".rstrip("0").rstrip(".")

        if has_missing_required or (numeric_missing and missing_strategy == "drop"):
            missing_handled += 1
            continue
        if numeric_missing and missing_strategy == "fill-zero":
            missing_handled += 1

        if deduplicate and "student_id" in normalized:
            dedup_key = (normalized["student_id"], normalized.get("center_id", ""))
            if dedup_key in seen_keys:
                duplicates_removed += 1
                continue
            seen_keys.add(dedup_key)

        cleaned_rows.append(normalized)

    if not dry_run and resolved_output is not None:
        _ensure_output_parent(resolved_output)
        with resolved_output.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(cleaned_rows)

    return CleanResult(
        input_path=input_path,
        output_path=resolved_output,
        input_rows=len(rows),
        output_rows=len(cleaned_rows),
        duplicates_removed=duplicates_removed,
        missing_handled=missing_handled,
        values_clamped=values_clamped,
        dry_run=dry_run,
    )


def validate_csv(
    input_path: Path,
    *,
    required_columns: Sequence[str] = DEFAULT_REQUIRED_COLUMNS,
    strict: bool = False,
    output_path: Path | None = None,
) -> ValidationResult:
    """Validate CSV schema, data types, numeric bounds, and duplicates."""
    fieldnames, rows = _load_csv_rows(input_path)
    errors: list[str] = []
    warnings: list[str] = []

    missing_cols = [col for col in required_columns if col not in fieldnames]
    if missing_cols:
        errors.append(f"Missing required columns: {', '.join(missing_cols)}.")

    seen_keys: set[tuple[str, str]] = set()
    for idx, row in enumerate(rows, start=2):
        if "student_id" in fieldnames and not row.get("student_id", ""):
            errors.append(f"Row {idx}: 'student_id' is empty.")

        for col in NUMERIC_COLUMNS:
            if col not in fieldnames:
                continue
            raw_val = row.get(col, "")
            parsed = _parse_float(raw_val)
            if parsed is None:
                errors.append(f"Row {idx}: '{col}' has invalid or missing numeric value '{raw_val}'.")
            elif parsed < 0.0 or parsed > 100.0:
                errors.append(f"Row {idx}: '{col}' value {parsed} is outside valid range [0, 100].")

        if "student_id" in fieldnames and row.get("student_id"):
            key = (row["student_id"].upper(), row.get("center_id", "").upper())
            if key in seen_keys:
                msg = f"Row {idx}: duplicate entry for student '{key[0]}' at center '{key[1]}'."
                if strict:
                    errors.append(msg)
                else:
                    warnings.append(msg)
            else:
                seen_keys.add(key)

    is_valid = len(errors) == 0
    if output_path is not None:
        _ensure_output_parent(output_path)
        payload = {
            "input_file": str(input_path),
            "total_rows": len(rows),
            "is_valid": is_valid,
            "strict": strict,
            "errors": errors,
            "warnings": warnings,
        }
        output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    return ValidationResult(
        input_path=input_path,
        total_rows=len(rows),
        is_valid=is_valid,
        errors=errors,
        warnings=warnings,
        output_path=output_path,
    )


def _compute_group_metrics(
    rows: Iterable[dict[str, str]],
    attendance_threshold: float,
    score_threshold: float,
) -> dict[str, float | int]:
    """Compute aggregate attendance, score, and at-risk counts for a group of rows."""
    row_list = list(rows)
    attendances: list[float] = []
    scores: list[float] = []
    at_risk = 0

    for row in row_list:
        att = _parse_float(row.get("attendance_pct", ""))
        scr = _parse_float(row.get("assessment_score", ""))
        if att is not None:
            attendances.append(att)
        if scr is not None:
            scores.append(scr)
        if (att is not None and att < attendance_threshold) or (
            scr is not None and scr < score_threshold
        ):
            at_risk += 1

    avg_att = round(sum(attendances) / len(attendances), 2) if attendances else 0.0
    avg_scr = round(sum(scores) / len(scores), 2) if scores else 0.0
    return {
        "records": len(row_list),
        "avg_attendance": avg_att,
        "avg_score": avg_scr,
        "at_risk_count": at_risk,
    }


def generate_report(
    input_path: Path,
    *,
    report_format: str = "txt",
    group_by: str | None = "state",
    attendance_threshold: float = 75.0,
    score_threshold: float = 40.0,
    output_path: Path | None = None,
) -> ReportResult:
    """Generate a summary report from a student log CSV file."""
    if report_format not in VALID_REPORT_FORMATS:
        raise PipelineError(
            f"Unsupported report format '{report_format}'. "
            f"Choose from: {', '.join(VALID_REPORT_FORMATS)}."
        )

    fieldnames, rows = _load_csv_rows(input_path)
    if group_by and group_by not in fieldnames:
        raise PipelineError(
            f"Cannot group by '{group_by}': column not found in '{input_path}'. "
            f"Available columns: {', '.join(fieldnames)}."
        )

    overall = _compute_group_metrics(rows, attendance_threshold, score_threshold)
    grouped: dict[str, dict[str, float | int]] = {}
    if group_by:
        buckets: dict[str, list[dict[str, str]]] = {}
        for row in rows:
            key = row.get(group_by) or "Unknown"
            buckets.setdefault(key, []).append(row)
        for key in sorted(buckets):
            grouped[key] = _compute_group_metrics(
                buckets[key], attendance_threshold, score_threshold
            )

    if report_format == "json":
        payload = {
            "input_file": str(input_path),
            "attendance_threshold": attendance_threshold,
            "score_threshold": score_threshold,
            "overall": overall,
            "group_by": group_by,
            "groups": grouped,
        }
        rendered = json.dumps(payload, indent=2)
    elif report_format == "csv":
        lines = ["group,records,avg_attendance,avg_score,at_risk_count"]
        lines.append(
            f"ALL,{overall['records']},{overall['avg_attendance']},"
            f"{overall['avg_score']},{overall['at_risk_count']}"
        )
        for key, stats in grouped.items():
            lines.append(
                f"{key},{stats['records']},{stats['avg_attendance']},"
                f"{stats['avg_score']},{stats['at_risk_count']}"
            )
        rendered = "\n".join(lines) + "\n"
    else:
        lines = [
            "ShikshaSetu Data Summary Report",
            "=" * 32,
            f"Source file        : {input_path}",
            f"Total records      : {overall['records']}",
            f"Avg attendance (%) : {overall['avg_attendance']}",
            f"Avg score          : {overall['avg_score']}",
            f"At-risk students   : {overall['at_risk_count']} "
            f"(attendance < {attendance_threshold}% or score < {score_threshold})",
        ]
        if grouped:
            lines.append("")
            lines.append(f"Breakdown by '{group_by}':")
            lines.append("-" * 32)
            for key, stats in grouped.items():
                lines.append(
                    f"  {key}: records={stats['records']}, "
                    f"avg_attendance={stats['avg_attendance']}%, "
                    f"avg_score={stats['avg_score']}, "
                    f"at_risk={stats['at_risk_count']}"
                )
        rendered = "\n".join(lines)

    if output_path is not None:
        _ensure_output_parent(output_path)
        output_path.write_text(rendered, encoding="utf-8")

    return ReportResult(
        input_path=input_path,
        output_path=output_path,
        report_format=report_format,
        total_records=int(overall["records"]),
        avg_attendance=float(overall["avg_attendance"]),
        avg_score=float(overall["avg_score"]),
        at_risk_count=int(overall["at_risk_count"]),
        grouped_stats=grouped,
        rendered_output=rendered,
    )
