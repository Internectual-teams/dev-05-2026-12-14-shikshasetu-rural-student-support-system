"""CSV Data Ingestion, Sample Generation, and Cleaning Pipeline for ShikshaSetu.

Ticket: PY-0002-W4-01
Project: ShikshaSetu Rural Student Support System (Gramin Shiksha Vikas Foundation)
Author: Jeswanth Kumar (Team-gamma)
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from statistics import median
from typing import Dict, List, Optional, Sequence, Tuple

CSV_HEADERS: Tuple[str, ...] = (
    "student_id",
    "student_name",
    "state",
    "center_id",
    "grade",
    "attendance_pct",
    "assessment_score",
    "midday_meal_received",
    "textbooks_allocated",
    "last_updated",
)

MISSING_TOKENS = frozenset({"", "na", "n/a", "null", "none", "nan", "-", "--", "missing"})

STATE_ALIASES: Dict[str, str] = {
    "bihar": "Bihar",
    "br": "Bihar",
    "bih": "Bihar",
    "rajasthan": "Rajasthan",
    "rj": "Rajasthan",
    "raj": "Rajasthan",
    "madhya pradesh": "Madhya Pradesh",
    "mp": "Madhya Pradesh",
    "m.p.": "Madhya Pradesh",
    "m.p": "Madhya Pradesh",
}

TRUE_TOKENS = frozenset({"yes", "y", "true", "1", "t"})
FALSE_TOKENS = frozenset({"no", "n", "false", "0", "f"})

DATE_FORMATS: Tuple[str, ...] = (
    "%Y-%m-%d",
    "%d/%m/%Y",
    "%d-%m-%Y",
    "%Y/%m/%d",
    "%Y.%m.%d",
    "%m/%d/%Y",
)


@dataclass
class CleaningReport:
    """Summary metrics from a CSV ingestion and cleaning run."""

    input_path: str
    output_path: str
    raw_row_count: int = 0
    cleaned_row_count: int = 0
    dropped_invalid_rows: int = 0
    duplicates_removed: int = 0
    missing_values_imputed: int = 0
    formatting_fixes: int = 0
    warnings: List[str] = field(default_factory=list)


def is_missing(value: Optional[str]) -> bool:
    """Return True if a raw CSV cell represents a missing value."""
    if value is None:
        return True
    return value.strip().lower() in MISSING_TOKENS


def _collapse_spaces(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip())


def clean_student_id(raw: Optional[str]) -> Optional[str]:
    """Normalize student ID to uppercase `STU-XXXX` format, or None if invalid."""
    if is_missing(raw):
        return None
    cleaned = _collapse_spaces(raw).upper().replace(" ", "-")
    match = re.fullmatch(r"STU[-_]?(\d{3,6})", cleaned)
    if match:
        return f"STU-{match.group(1)}"
    if re.fullmatch(r"[A-Z0-9][A-Z0-9_-]{2,20}", cleaned):
        return cleaned
    return None


def clean_student_name(raw: Optional[str]) -> Optional[str]:
    """Normalize student name with collapsed whitespace and title casing."""
    if is_missing(raw):
        return None
    cleaned = _collapse_spaces(raw)
    # Remove stray punctuation at ends while preserving internal hyphens/apostrophes
    cleaned = cleaned.strip(".,;:")
    if not cleaned or not any(ch.isalpha() for ch in cleaned):
        return None
    return cleaned.title()


def clean_state(raw: Optional[str]) -> Optional[str]:
    """Normalize state name against known Gramin Shiksha operational states."""
    if is_missing(raw):
        return None
    normalized = _collapse_spaces(raw).lower()
    if normalized in STATE_ALIASES:
        return STATE_ALIASES[normalized]
    return _collapse_spaces(raw).title()


def clean_center_id(raw: Optional[str]) -> Optional[str]:
    """Normalize center ID to uppercase `CTR-XXX-NN` style."""
    if is_missing(raw):
        return None
    cleaned = _collapse_spaces(raw).upper().replace("_", "-").replace(" ", "-")
    return cleaned


def clean_grade(raw: Optional[str]) -> Optional[int]:
    """Parse grade level as an integer between 1 and 12."""
    if is_missing(raw):
        return None
    text = _collapse_spaces(raw).lower()
    match = re.search(r"(\d+)", text)
    if not match:
        return None
    value = int(match.group(1))
    if 1 <= value <= 12:
        return value
    return None


def clean_percentage(raw: Optional[str]) -> Optional[float]:
    """Parse percentage/score in [0.0, 100.0], stripping `%` signs."""
    if is_missing(raw):
        return None
    text = _collapse_spaces(raw).rstrip("%").strip()
    try:
        value = float(text)
    except ValueError:
        return None
    if 0.0 <= value <= 100.0:
        return round(value, 2)
    return None


def clean_boolean(raw: Optional[str]) -> Optional[str]:
    """Normalize boolean indicator to `'Yes'` or `'No'`."""
    if is_missing(raw):
        return None
    token = _collapse_spaces(raw).lower()
    if token in TRUE_TOKENS:
        return "Yes"
    if token in FALSE_TOKENS:
        return "No"
    return None


def clean_textbooks(raw: Optional[str]) -> Optional[int]:
    """Parse non-negative integer count of allocated textbooks."""
    if is_missing(raw):
        return None
    text = _collapse_spaces(raw)
    try:
        value = int(float(text))
    except ValueError:
        return None
    if value < 0 or value > 50:
        return None
    return value


def clean_date(raw: Optional[str]) -> Optional[str]:
    """Parse multiple common date formats and return ISO `YYYY-MM-DD`."""
    if is_missing(raw):
        return None
    text = _collapse_spaces(raw)
    for fmt in DATE_FORMATS:
        try:
            dt = datetime.strptime(text, fmt)
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            continue
    return None


def generate_sample_csv(file_path: str | Path, overwrite: bool = False) -> Path:
    """Generate a sample `student_raw.csv` with 40 rows including intentional messy data.

    Creates parent directories if needed. Raises OSError on write failure,
    or FileExistsError if `overwrite=False` and the file already exists.
    """
    path = Path(file_path)
    if path.exists() and not overwrite:
        raise FileExistsError(f"Sample file already exists: {path}")

    path.parent.mkdir(parents=True, exist_ok=True)

    # 40 rows: 34 unique students + 6 duplicate/near-duplicate rows, with intentional
    # missing values, casing issues, extra spaces, '%' symbols, date variants, and invalid values.
    rows: List[List[str]] = [
        ["STU-1001", "Aarav Sharma", "Bihar", "CTR-BIH-01", "6", "92.5", "84.0", "Yes", "5", "2026-12-01"],
        ["stu-1002", "  priya   verma ", "bihar", "ctr-bih-01", "Grade 6", "88%", "79.5%", "y", "5", "01/12/2026"],
        ["STU-1003", "ROHIT KUMAR", "Rajasthan", "CTR-RAJ-01", "7", "76.0", "NA", "True", "4", "2026.12.02"],
        ["STU-1004", "Ananya Singh", "MP", "CTR-MP-01", "5", "N/A", "91.0", "1", "6", "2026-12-02"],
        ["  STU-1005 ", "Kiran Patel", "Madhya Pradesh", "CTR-MP-01", "8th", "64.5", "58.0", "no", "3", "03-12-2026"],
        ["STU-1006", "Meera Devi", "RJ", "CTR-RAJ-02", "4", "95.0", "88.5", "Yes", "5", "2026-12-03"],
        ["STU-1007", "Vikram Yadav", "Bihar", "CTR-BIH-02", "9", "-5", "72.0", "0", "4", "2026-12-03"],
        ["STU-1008", "Sita Kumari", "bihar", "CTR-BIH-02", "6", "81.0", "105", "Yes", "-1", "2026/12/04"],
        ["STU-1009", "Arjun Meena", "Rajasthan", "CTR-RAJ-01", "10", "54.0", "49.5", "n", "2", "2026-12-04"],
        ["STU-1010", "Neha Gupta", "M.P.", "CTR-MP-02", "7", "89.0", "82.0", "YES", "5", "2026-12-04"],
        # Exact duplicate of STU-1001
        ["STU-1001", "Aarav Sharma", "Bihar", "CTR-BIH-01", "6", "92.5", "84.0", "Yes", "5", "2026-12-01"],
        ["STU-1011", "Deepak Joshi", "Rajasthan", "CTR-RAJ-02", "5", "73.5", "--", "Yes", "4", "2026-12-05"],
        ["STU-1012", "Pooja Rani", "Bihar", "CTR-BIH-01", "8", "null", "67.0", "No", "3", "05/12/2026"],
        ["STU-1013", "Suresh Chauhan", "Madhya Pradesh", "ctr-mp-02", "9", "45.0", "41.5", "false", "2", "2026-12-05"],
        ["STU-1014", "Kavita Nair", "Rajasthan", "CTR-RAJ-01", "6", "91.0", "86.0", "Yes", "5", "2026-12-06"],
        ["STU-1015", "manoj tiwari", "BIHAR", "CTR-BIH-02", "7", "68%", "62.5", "y", "4", "2026-12-06"],
        ["STU-1016", "Sunita Bai", "MP", "CTR-MP-01", "4", "84.5", "77.0", "Yes", "", "2026-12-06"],
        ["STU-1017", "Rameshwar Das", "Bihar", "CTR-BIH-01", "", "79.0", "71.0", "Yes", "4", "2026-12-07"],
        ["STU-1018", "Geeta Kumari", "Rajasthan", "CTR-RAJ-02", "8", "112", "90.0", "Yes", "6", "2026-12-07"],
        ["STU-1019", "Nitin Verma", "Madhya Pradesh", "CTR-MP-02", "5", "61.0", "55.0", "", "3", "2026-12-07"],
        # Near-duplicate of STU-1003 with more complete score
        ["stu-1003", "Rohit Kumar", "Rajasthan", "CTR-RAJ-01", "7", "76.0", "70.5", "Yes", "4", "2026-12-08"],
        ["STU-1020", "Lakshmi Devi", "Bihar", "CTR-BIH-02", "6", "93.0", "89.0", "Yes", "5", "2026-12-08"],
        ["STU-1021", "Harish Choudhary", "Rajasthan", "CTR-RAJ-01", "10", "58.5", "52.0", "No", "3", "08/12/2026"],
        ["STU-1022", "Rekha Sahu", "MP", "CTR-MP-01", "7", "86.0", "80.0", "Yes", "5", "2026-12-09"],
        ["STU-1023", "Vivek Mishra", "Bihar", "CTR-BIH-01", "9", "71.0", "65.5", "Yes", "4", "2026-12-09"],
        # Completely missing student_id (should be dropped)
        ["", "Unknown Student", "Bihar", "CTR-BIH-01", "5", "50.0", "50.0", "No", "1", "2026-12-09"],
        ["STU-1024", "Asha Kumari", "Rajasthan", "CTR-RAJ-02", "4", "94.0", "92.0", "Yes", "6", "2026-12-10"],
        ["STU-1025", "Dinesh Rathore", "Rajasthan", "CTR-RAJ-01", "8", "62.0", "59.0", "No", "3", "2026-12-10"],
        ["STU-1026", "  sanju   patel ", "madhya pradesh", "CTR-MP-02", "Grade 6", "77.5%", "74.0", "Yes", "4", "2026-12-10"],
        ["STU-1027", "Ritu Sharma", "Bihar", "CTR-BIH-02", "5", "88.0", "85.5", "Yes", "5", "2026-12-11"],
        # Duplicate of STU-1010 with lowercase id
        ["stu-1010", "Neha Gupta", "Madhya Pradesh", "CTR-MP-02", "7", "89.0", "82.0", "Yes", "5", "2026-12-04"],
        ["STU-1028", "Pankaj Meena", "RJ", "CTR-RAJ-02", "9", "49.5", "44.0", "No", "2", "2026-12-11"],
        ["STU-1029", "Seema Yadav", "Bihar", "CTR-BIH-01", "6", "83.0", "78.0", "Yes", "5", "2026-12-11"],
        ["STU-1030", "Gaurav Tiwari", "MP", "CTR-MP-01", "8", "74.0", "69.0", "Yes", "4", "12/12/2026"],
        # Duplicate of STU-1015
        ["STU-1015", "Manoj Tiwari", "Bihar", "CTR-BIH-02", "7", "68.0", "62.5", "Yes", "4", "2026-12-06"],
        ["STU-1031", "Bhavna Joshi", "Rajasthan", "CTR-RAJ-01", "5", "90.5", "87.0", "Yes", "5", "2026-12-12"],
        ["STU-1032", "Keshav Verma", "Madhya Pradesh", "CTR-MP-02", "10", "52.0", "48.0", "No", "3", "2026-12-13"],
        ["STU-1033", "Nandini Singh", "Bihar", "CTR-BIH-02", "4", "96.0", "93.5", "Yes", "6", "2026-12-13"],
        # Duplicate of STU-1020 with extra spaces
        ["  STU-1020 ", "Lakshmi Devi", "Bihar", "CTR-BIH-02", "6", "93.0", "89.0", "Yes", "5", "2026-12-08"],
        # Missing name and score
        ["STU-1034", "", "Rajasthan", "CTR-RAJ-02", "7", "70.0", "NA", "Yes", "4", "invalid-date"],
    ]

    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(CSV_HEADERS)
        writer.writerows(rows)

    return path


def _clean_single_row(raw_row: Dict[str, Optional[str]]) -> Tuple[Optional[Dict[str, object]], int]:
    """Clean and normalize a single raw CSV row dictionary.

    Returns (cleaned_row_or_None, formatting_fix_count).
    Rows without a valid `student_id` are dropped (returns None).
    """
    student_id = clean_student_id(raw_row.get("student_id"))
    if student_id is None:
        return None, 0

    fixes = 0
    if raw_row.get("student_id") != student_id:
        fixes += 1

    cleaned: Dict[str, object] = {
        "student_id": student_id,
        "student_name": clean_student_name(raw_row.get("student_name")),
        "state": clean_state(raw_row.get("state")),
        "center_id": clean_center_id(raw_row.get("center_id")),
        "grade": clean_grade(raw_row.get("grade")),
        "attendance_pct": clean_percentage(raw_row.get("attendance_pct")),
        "assessment_score": clean_percentage(raw_row.get("assessment_score")),
        "midday_meal_received": clean_boolean(raw_row.get("midday_meal_received")),
        "textbooks_allocated": clean_textbooks(raw_row.get("textbooks_allocated")),
        "last_updated": clean_date(raw_row.get("last_updated")),
    }

    for col in CSV_HEADERS:
        if col == "student_id":
            continue
        raw_val = raw_row.get(col)
        new_val = cleaned[col]
        if raw_val is not None and new_val is not None and str(new_val) != raw_val:
            fixes += 1

    return cleaned, fixes


def _completeness_score(row: Dict[str, object]) -> Tuple[int, str]:
    """Score a cleaned row by non-null fields and recency for deduplication."""
    non_null = sum(1 for col in CSV_HEADERS if row.get(col) is not None)
    date_val = str(row.get("last_updated") or "")
    return (non_null, date_val)


def deduplicate_records(rows: Sequence[Dict[str, object]]) -> Tuple[List[Dict[str, object]], int]:
    """Eliminate duplicate records by `student_id`, keeping the most complete/recent row."""
    best_by_id: Dict[str, Dict[str, object]] = {}
    order: List[str] = []
    duplicates = 0

    for row in rows:
        sid = str(row["student_id"])
        if sid not in best_by_id:
            best_by_id[sid] = row
            order.append(sid)
        else:
            duplicates += 1
            if _completeness_score(row) > _completeness_score(best_by_id[sid]):
                best_by_id[sid] = row

    return [best_by_id[sid] for sid in order], duplicates


def impute_missing_values(rows: List[Dict[str, object]]) -> int:
    """Impute missing values in-place using medians for numeric fields and sensible defaults.

    Returns the total number of fields imputed.
    """
    if not rows:
        return 0

    imputed_count = 0

    # Compute medians for numeric columns
    grades = [int(r["grade"]) for r in rows if r["grade"] is not None]
    attendances = [float(r["attendance_pct"]) for r in rows if r["attendance_pct"] is not None]
    scores = [float(r["assessment_score"]) for r in rows if r["assessment_score"] is not None]
    textbooks = [int(r["textbooks_allocated"]) for r in rows if r["textbooks_allocated"] is not None]

    default_grade = int(round(median(grades))) if grades else 6
    default_attendance = round(float(median(attendances)), 2) if attendances else 75.0
    default_score = round(float(median(scores)), 2) if scores else 70.0
    default_textbooks = int(round(median(textbooks))) if textbooks else 4

    valid_dates = sorted(str(r["last_updated"]) for r in rows if r["last_updated"] is not None)
    default_date = valid_dates[-1] if valid_dates else "2026-12-01"

    defaults: Dict[str, object] = {
        "student_name": "Unknown Student",
        "state": "Unknown",
        "center_id": "CTR-UNK-00",
        "grade": default_grade,
        "attendance_pct": default_attendance,
        "assessment_score": default_score,
        "midday_meal_received": "No",
        "textbooks_allocated": default_textbooks,
        "last_updated": default_date,
    }

    for row in rows:
        for col, fallback in defaults.items():
            if row.get(col) is None:
                row[col] = fallback
                imputed_count += 1

    return imputed_count


def clean_records(raw_rows: Sequence[Dict[str, Optional[str]]]) -> Tuple[List[Dict[str, object]], CleaningReport]:
    """Run full cleaning, deduplication, and imputation on in-memory raw row dicts."""
    report = CleaningReport(input_path="<memory>", output_path="<memory>", raw_row_count=len(raw_rows))

    cleaned_rows: List[Dict[str, object]] = []
    for raw_row in raw_rows:
        cleaned, fixes = _clean_single_row(raw_row)
        if cleaned is None:
            report.dropped_invalid_rows += 1
            continue
        report.formatting_fixes += fixes
        cleaned_rows.append(cleaned)

    deduped, dup_count = deduplicate_records(cleaned_rows)
    report.duplicates_removed = dup_count
    report.missing_values_imputed = impute_missing_values(deduped)
    report.cleaned_row_count = len(deduped)

    return deduped, report


def clean_csv_file(
    input_path: str | Path = "student_raw.csv",
    output_path: str | Path = "student_cleaned.csv",
    generate_if_missing: bool = True,
) -> CleaningReport:
    """Read raw student CSV, clean records, and write cleaned CSV with graceful I/O handling."""
    in_path = Path(input_path)
    out_path = Path(output_path)

    if not in_path.exists():
        if generate_if_missing:
            generate_sample_csv(in_path, overwrite=False)
        else:
            raise FileNotFoundError(f"Input CSV file not found: {in_path}")

    if in_path.is_dir():
        raise IsADirectoryError(f"Input path is a directory, expected a CSV file: {in_path}")

    raw_rows: List[Dict[str, Optional[str]]] = []
    try:
        with in_path.open("r", newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            if reader.fieldnames is None:
                raise ValueError(f"Input CSV file is empty or missing headers: {in_path}")
            missing_cols = [col for col in CSV_HEADERS if col not in reader.fieldnames]
            if missing_cols:
                raise ValueError(f"Input CSV is missing required columns: {', '.join(missing_cols)}")
            for row in reader:
                raw_rows.append(dict(row))
    except UnicodeDecodeError as exc:
        raise ValueError(f"Unable to decode '{in_path}' as UTF-8: {exc}") from exc
    except csv.Error as exc:
        raise ValueError(f"Malformed CSV in '{in_path}': {exc}") from exc

    cleaned_rows, report = clean_records(raw_rows)
    report.input_path = str(in_path)
    report.output_path = str(out_path)

    if out_path.exists() and out_path.is_dir():
        raise IsADirectoryError(f"Output path is a directory, expected a file path: {out_path}")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_HEADERS)
        writer.writeheader()
        writer.writerows(cleaned_rows)

    return report

if __name__ == "__main__":
    from data_pipeline.main import main as _cli_main  # type: ignore

    raise SystemExit(_cli_main())
