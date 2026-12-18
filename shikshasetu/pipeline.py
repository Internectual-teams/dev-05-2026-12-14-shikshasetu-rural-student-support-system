"""CSV data cleaning and validation pipeline for ShikshaSetu.

Ticket: PY-0002-W4-03
"""

import csv
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from shikshasetu.exceptions import (
    DataParsingError,
    DataValidationError,
    EmptyDataError,
    FileOperationError,
    InvalidRecordError,
    MissingColumnError,
)

logger = logging.getLogger("shikshasetu.pipeline")

REQUIRED_COLUMNS: tuple[str, ...] = (
    "student_id",
    "center_id",
    "state",
    "attendance_pct",
    "assessment_score",
)


@dataclass(frozen=True)
class PipelineResult:
    """Summary of a data pipeline execution."""

    total_rows: int
    valid_rows: int
    invalid_rows: int
    cleaned_records: list[dict[str, Any]]
    output_path: Optional[str] = None


def read_csv_records(input_path: Path) -> list[dict[str, str]]:
    """Read and parse raw student log records from a CSV file.

    All file I/O and CSV parsing operations are wrapped in try-except blocks.
    """
    logger.info("Reading input CSV | path=%s", input_path)

    try:
        if not input_path.exists():
            logger.error("Input file not found | path=%s", input_path)
            raise FileOperationError(
                "Input CSV file does not exist",
                file_path=str(input_path),
                operation="read",
            )

        if not input_path.is_file():
            logger.error("Input path is not a regular file | path=%s", input_path)
            raise FileOperationError(
                "Input path is not a file",
                file_path=str(input_path),
                operation="read",
            )
    except OSError as exc:
        logger.error("File stat failure | path=%s error=%s", input_path, exc)
        raise FileOperationError(
            f"Failed to inspect input path: {exc}",
            file_path=str(input_path),
            operation="stat",
        ) from exc

    try:
        with input_path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            if not reader.fieldnames:
                logger.error("CSV file has no header row | path=%s", input_path)
                raise EmptyDataError("CSV file is empty or missing header row")

            normalized_headers = [h.strip() for h in reader.fieldnames if h is not None]
            missing = [col for col in REQUIRED_COLUMNS if col not in normalized_headers]
            if missing:
                logger.error(
                    "Missing required CSV columns | path=%s missing=%s",
                    input_path,
                    missing,
                )
                raise MissingColumnError(missing)

            rows: list[dict[str, str]] = []
            for line_num, row in enumerate(reader, start=2):
                if None in row:
                    logger.error(
                        "Malformed CSV row with extra columns | path=%s line=%d",
                        input_path,
                        line_num,
                    )
                    raise DataParsingError(
                        "CSV row has more fields than header columns",
                        file_path=str(input_path),
                        line_number=line_num,
                    )
                rows.append(row)
    except (EmptyDataError, MissingColumnError, DataParsingError):
        raise
    except csv.Error as exc:
        logger.error("CSV parsing failure | path=%s error=%s", input_path, exc)
        raise DataParsingError(
            f"Failed to parse CSV content: {exc}",
            file_path=str(input_path),
        ) from exc
    except (FileNotFoundError, PermissionError, UnicodeDecodeError, OSError) as exc:
        logger.error("File read failure | path=%s error=%s", input_path, exc)
        raise FileOperationError(
            f"Failed to read CSV file: {exc}",
            file_path=str(input_path),
            operation="read",
        ) from exc

    if not rows:
        logger.error("CSV file contains header but no data rows | path=%s", input_path)
        raise EmptyDataError("CSV file contains no data rows")

    logger.info("Successfully parsed CSV | path=%s rows=%d", input_path, len(rows))
    return rows


def _parse_percentage(raw_value: str, column: str, row_number: int) -> float:
    """Parse and validate a 0-100 numeric percentage/score field."""
    cleaned = raw_value.strip()
    if not cleaned:
        raise InvalidRecordError(
            f"Missing required numeric value for {column}",
            row_number=row_number,
            column=column,
            value=raw_value,
        )
    try:
        numeric = float(cleaned)
    except ValueError as exc:
        raise InvalidRecordError(
            f"Non-numeric value for {column}",
            row_number=row_number,
            column=column,
            value=raw_value,
        ) from exc

    if not 0.0 <= numeric <= 100.0:
        raise InvalidRecordError(
            f"Value for {column} must be between 0 and 100",
            row_number=row_number,
            column=column,
            value=numeric,
        )
    return round(numeric, 2)


def validate_and_clean_record(raw_row: dict[str, str], row_number: int) -> dict[str, Any]:
    """Validate and normalize a single CSV record."""
    cleaned: dict[str, str] = {
        (k.strip() if k else ""): (v.strip() if v is not None else "")
        for k, v in raw_row.items()
    }

    for text_col in ("student_id", "center_id", "state"):
        if not cleaned.get(text_col):
            raise InvalidRecordError(
                f"Missing required text value for {text_col}",
                row_number=row_number,
                column=text_col,
                value=cleaned.get(text_col, ""),
            )

    attendance_pct = _parse_percentage(
        cleaned["attendance_pct"], column="attendance_pct", row_number=row_number
    )
    assessment_score = _parse_percentage(
        cleaned["assessment_score"], column="assessment_score", row_number=row_number
    )

    result: dict[str, Any] = {
        "student_id": cleaned["student_id"],
        "center_id": cleaned["center_id"],
        "state": cleaned["state"].title(),
        "attendance_pct": attendance_pct,
        "assessment_score": assessment_score,
    }
    if "resource_allocated" in cleaned:
        result["resource_allocated"] = cleaned["resource_allocated"] or "unspecified"

    return result


def write_cleaned_csv(records: list[dict[str, Any]], output_path: Path) -> None:
    """Write cleaned records to disk, wrapping all file I/O in try-except."""
    if not records:
        raise EmptyDataError("Cannot write output CSV with zero valid records")

    fieldnames = list(records[0].keys())
    logger.info("Writing cleaned CSV | path=%s rows=%d", output_path, len(records))

    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with output_path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(records)
    except (PermissionError, OSError, csv.Error, TypeError, ValueError) as exc:
        logger.error("File write failure | path=%s error=%s", output_path, exc)
        raise FileOperationError(
            f"Failed to write cleaned CSV file: {exc}",
            file_path=str(output_path),
            operation="write",
        ) from exc

    logger.info("Successfully wrote cleaned CSV | path=%s", output_path)


def run_pipeline(
    input_path: str,
    output_path: Optional[str] = None,
    strict: bool = False,
) -> PipelineResult:
    """Execute the full CSV ingestion, validation, cleaning, and export pipeline."""
    in_path = Path(input_path)
    raw_rows = read_csv_records(in_path)

    cleaned_records: list[dict[str, Any]] = []
    invalid_count = 0

    for idx, raw_row in enumerate(raw_rows, start=2):
        try:
            cleaned = validate_and_clean_record(raw_row, row_number=idx)
            cleaned_records.append(cleaned)
            logger.debug("Validated row | row=%d student_id=%s", idx, cleaned["student_id"])
        except InvalidRecordError as exc:
            invalid_count += 1
            if strict:
                logger.error("Strict validation failed | error=%s", exc)
                raise
            logger.warning("Skipping invalid record | error=%s", exc)

    if not cleaned_records:
        logger.error("All %d rows failed validation | path=%s", len(raw_rows), in_path)
        raise DataValidationError(
            f"All {len(raw_rows)} data rows failed validation"
        )

    written_path: Optional[str] = None
    if output_path:
        out_path = Path(output_path)
        write_cleaned_csv(cleaned_records, out_path)
        written_path = str(out_path)

    logger.info(
        "Pipeline completed | total=%d valid=%d invalid=%d",
        len(raw_rows),
        len(cleaned_records),
        invalid_count,
    )
    return PipelineResult(
        total_rows=len(raw_rows),
        valid_rows=len(cleaned_records),
        invalid_rows=invalid_count,
        cleaned_records=cleaned_records,
        output_path=written_path,
    )
