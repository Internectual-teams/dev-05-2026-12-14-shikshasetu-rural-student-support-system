"""Comprehensive unit tests for ShikshaSetu CSV ingestion and cleaning pipeline."""

from __future__ import annotations

import csv
from pathlib import Path
from unittest.mock import patch

import pytest

from data_pipeline.cleaner import (
    CSV_HEADERS,
    clean_boolean,
    clean_center_id,
    clean_csv_file,
    clean_date,
    clean_grade,
    clean_percentage,
    clean_records,
    clean_state,
    clean_student_id,
    clean_student_name,
    clean_textbooks,
    deduplicate_records,
    generate_sample_csv,
    impute_missing_values,
    is_missing,
)
from data_pipeline.main import main


class TestFieldCleaners:
    """Unit tests for individual column cleaning helpers."""

    @pytest.mark.parametrize("token", ["", "  ", "NA", "n/a", "null", "None", "nan", "-", "--", "MISSING", None])
    def test_is_missing_tokens(self, token):
        assert is_missing(token) is True

    def test_is_missing_valid_value(self):
        assert is_missing("Bihar") is False

    @pytest.mark.parametrize(
        "raw,expected",
        [
            ("STU-1001", "STU-1001"),
            ("  stu-1002 ", "STU-1002"),
            ("stu_1003", "STU-1003"),
            ("stu 1004", "STU-1004"),
            ("STU1005", "STU-1005"),
            ("", None),
            ("NA", None),
            ("??", None),
        ],
    )
    def test_clean_student_id(self, raw, expected):
        assert clean_student_id(raw) == expected

    @pytest.mark.parametrize(
        "raw,expected",
        [
            ("  priya   verma ", "Priya Verma"),
            ("ROHIT KUMAR", "Rohit Kumar"),
            ("Aarav Sharma.", "Aarav Sharma"),
            ("12345", None),
            ("null", None),
        ],
    )
    def test_clean_student_name(self, raw, expected):
        assert clean_student_name(raw) == expected

    @pytest.mark.parametrize(
        "raw,expected",
        [
            ("bihar", "Bihar"),
            ("BR", "Bihar"),
            ("rj", "Rajasthan"),
            ("MP", "Madhya Pradesh"),
            ("M.P.", "Madhya Pradesh"),
            ("madhya pradesh", "Madhya Pradesh"),
            ("uttar pradesh", "Uttar Pradesh"),
            ("NA", None),
        ],
    )
    def test_clean_state(self, raw, expected):
        assert clean_state(raw) == expected

    def test_clean_center_id(self):
        assert clean_center_id(" ctr_bih 01 ") == "CTR-BIH-01"
        assert clean_center_id("--") is None

    @pytest.mark.parametrize(
        "raw,expected",
        [
            ("6", 6),
            ("Grade 7", 7),
            ("8th", 8),
            ("12", 12),
            ("0", None),
            ("15", None),
            ("abc", None),
            ("", None),
        ],
    )
    def test_clean_grade(self, raw, expected):
        assert clean_grade(raw) == expected

    @pytest.mark.parametrize(
        "raw,expected",
        [
            ("88%", 88.0),
            ("79.546%", 79.55),
            ("0", 0.0),
            ("100", 100.0),
            ("-5", None),
            ("112", None),
            ("N/A", None),
            ("abc", None),
        ],
    )
    def test_clean_percentage(self, raw, expected):
        assert clean_percentage(raw) == expected

    @pytest.mark.parametrize(
        "raw,expected",
        [
            ("Yes", "Yes"),
            ("y", "Yes"),
            ("TRUE", "Yes"),
            ("1", "Yes"),
            ("no", "No"),
            ("n", "No"),
            ("0", "No"),
            ("false", "No"),
            ("maybe", None),
            ("", None),
        ],
    )
    def test_clean_boolean(self, raw, expected):
        assert clean_boolean(raw) == expected

    @pytest.mark.parametrize(
        "raw,expected",
        [
            ("5", 5),
            ("4.0", 4),
            ("0", 0),
            ("-1", None),
            ("99", None),
            ("none", None),
        ],
    )
    def test_clean_textbooks(self, raw, expected):
        assert clean_textbooks(raw) == expected

    @pytest.mark.parametrize(
        "raw,expected",
        [
            ("2026-12-01", "2026-12-01"),
            ("01/12/2026", "2026-12-01"),
            ("03-12-2026", "2026-12-03"),
            ("2026.12.02", "2026-12-02"),
            ("2026/12/04", "2026-12-04"),
            ("invalid-date", None),
            ("", None),
        ],
    )
    def test_clean_date(self, raw, expected):
        assert clean_date(raw) == expected


class TestDeduplicationAndImputation:
    """Unit tests for deduplication, imputation, and record-level cleaning."""

    def test_deduplicate_keeps_most_complete_and_recent(self):
        rows = [
            {
                "student_id": "STU-1003",
                "student_name": "Rohit Kumar",
                "state": "Rajasthan",
                "center_id": "CTR-RAJ-01",
                "grade": 7,
                "attendance_pct": 76.0,
                "assessment_score": None,
                "midday_meal_received": "Yes",
                "textbooks_allocated": 4,
                "last_updated": "2026-12-02",
            },
            {
                "student_id": "STU-1003",
                "student_name": "Rohit Kumar",
                "state": "Rajasthan",
                "center_id": "CTR-RAJ-01",
                "grade": 7,
                "attendance_pct": 76.0,
                "assessment_score": 70.5,
                "midday_meal_received": "Yes",
                "textbooks_allocated": 4,
                "last_updated": "2026-12-08",
            },
        ]
        deduped, dup_count = deduplicate_records(rows)
        assert dup_count == 1
        assert len(deduped) == 1
        assert deduped[0]["assessment_score"] == 70.5
        assert deduped[0]["last_updated"] == "2026-12-08"

    def test_impute_missing_values_uses_medians_and_defaults(self):
        rows = [
            {
                "student_id": "STU-1",
                "student_name": "Asha",
                "state": "Bihar",
                "center_id": "CTR-BIH-01",
                "grade": 6,
                "attendance_pct": 80.0,
                "assessment_score": 70.0,
                "midday_meal_received": "Yes",
                "textbooks_allocated": 4,
                "last_updated": "2026-12-01",
            },
            {
                "student_id": "STU-2",
                "student_name": "Ravi",
                "state": "Bihar",
                "center_id": "CTR-BIH-01",
                "grade": 8,
                "attendance_pct": 90.0,
                "assessment_score": 90.0,
                "midday_meal_received": "No",
                "textbooks_allocated": 6,
                "last_updated": "2026-12-05",
            },
            {
                "student_id": "STU-3",
                "student_name": None,
                "state": None,
                "center_id": None,
                "grade": None,
                "attendance_pct": None,
                "assessment_score": None,
                "midday_meal_received": None,
                "textbooks_allocated": None,
                "last_updated": None,
            },
        ]
        imputed = impute_missing_values(rows)
        assert imputed == 9
        assert rows[2]["student_name"] == "Unknown Student"
        assert rows[2]["grade"] == 7
        assert rows[2]["attendance_pct"] == 85.0
        assert rows[2]["assessment_score"] == 80.0
        assert rows[2]["textbooks_allocated"] == 5
        assert rows[2]["midday_meal_received"] == "No"
        assert rows[2]["last_updated"] == "2026-12-05"

    def test_impute_empty_list(self):
        assert impute_missing_values([]) == 0

    def test_clean_records_drops_missing_student_id(self):
        raw_rows = [
            {
                "student_id": "",
                "student_name": "No Id",
                "state": "Bihar",
                "center_id": "CTR-BIH-01",
                "grade": "5",
                "attendance_pct": "80",
                "assessment_score": "75",
                "midday_meal_received": "Yes",
                "textbooks_allocated": "4",
                "last_updated": "2026-12-01",
            },
            {
                "student_id": "stu-1001",
                "student_name": "  aarav  sharma ",
                "state": "mp",
                "center_id": "ctr_mp_01",
                "grade": "Grade 6",
                "attendance_pct": "85%",
                "assessment_score": "NA",
                "midday_meal_received": "y",
                "textbooks_allocated": "5",
                "last_updated": "01/12/2026",
            },
        ]
        cleaned, report = clean_records(raw_rows)
        assert report.raw_row_count == 2
        assert report.dropped_invalid_rows == 1
        assert report.cleaned_row_count == 1
        assert cleaned[0]["student_id"] == "STU-1001"
        assert cleaned[0]["student_name"] == "Aarav Sharma"
        assert cleaned[0]["state"] == "Madhya Pradesh"
        assert cleaned[0]["attendance_pct"] == 85.0
        assert cleaned[0]["last_updated"] == "2026-12-01"


class TestSampleGenerationAndFileIO:
    """Unit tests for sample CSV generation, file I/O, and CLI behavior."""

    def test_generate_sample_csv_row_count_and_headers(self, tmp_path: Path):
        sample_path = tmp_path / "student_raw.csv"
        generate_sample_csv(sample_path)
        assert sample_path.exists()

        with sample_path.open("r", newline="", encoding="utf-8") as handle:
            rows = list(csv.reader(handle))

        assert tuple(rows[0]) == CSV_HEADERS
        data_rows = rows[1:]
        assert 30 <= len(data_rows) <= 50

    def test_generate_sample_csv_does_not_overwrite_by_default(self, tmp_path: Path):
        sample_path = tmp_path / "student_raw.csv"
        generate_sample_csv(sample_path)
        with pytest.raises(FileExistsError):
            generate_sample_csv(sample_path, overwrite=False)

    def test_clean_csv_file_auto_generates_and_cleans(self, tmp_path: Path):
        in_path = tmp_path / "student_raw.csv"
        out_path = tmp_path / "nested" / "student_cleaned.csv"

        report = clean_csv_file(in_path, out_path, generate_if_missing=True)

        assert in_path.exists()
        assert out_path.exists()
        assert 30 <= report.raw_row_count <= 50
        assert report.duplicates_removed >= 5
        assert report.dropped_invalid_rows >= 1
        assert report.missing_values_imputed > 0

        with out_path.open("r", newline="", encoding="utf-8") as handle:
            cleaned_rows = list(csv.DictReader(handle))

        assert len(cleaned_rows) == report.cleaned_row_count
        ids = [row["student_id"] for row in cleaned_rows]
        assert len(ids) == len(set(ids))
        for row in cleaned_rows:
            assert 0.0 <= float(row["attendance_pct"]) <= 100.0
            assert 0.0 <= float(row["assessment_score"]) <= 100.0
            assert row["midday_meal_received"] in {"Yes", "No"}

    def test_missing_file_raises_when_auto_generate_disabled(self, tmp_path: Path):
        with pytest.raises(FileNotFoundError):
            clean_csv_file(tmp_path / "missing.csv", tmp_path / "out.csv", generate_if_missing=False)

    def test_directory_as_input_raises(self, tmp_path: Path):
        with pytest.raises(IsADirectoryError):
            clean_csv_file(tmp_path, tmp_path / "out.csv", generate_if_missing=False)

    def test_invalid_utf8_raises_value_error(self, tmp_path: Path):
        bad_file = tmp_path / "bad.csv"
        bad_file.write_bytes(b"\xff\xfe\x00\x00")
        with pytest.raises(ValueError, match="UTF-8"):
            clean_csv_file(bad_file, tmp_path / "out.csv", generate_if_missing=False)

    def test_missing_required_headers_raises_value_error(self, tmp_path: Path):
        bad_csv = tmp_path / "bad_headers.csv"
        bad_csv.write_text("col_a,col_b\n1,2\n", encoding="utf-8")
        with pytest.raises(ValueError, match="missing required columns"):
            clean_csv_file(bad_csv, tmp_path / "out.csv", generate_if_missing=False)

    def test_cli_returns_zero_on_success(self, tmp_path: Path):
        in_path = tmp_path / "raw.csv"
        out_path = tmp_path / "clean.csv"
        exit_code = main(["--input", str(in_path), "--output", str(out_path)])
        assert exit_code == 0
        assert in_path.exists()
        assert out_path.exists()

    def test_cli_handles_permission_error_gracefully(self, tmp_path: Path, capsys):
        with patch("data_pipeline.main.clean_csv_file", side_effect=PermissionError("Access denied")):
            exit_code = main(["--input", str(tmp_path / "raw.csv"), "--output", str(tmp_path / "clean.csv")])
        captured = capsys.readouterr()
        assert exit_code == 1
        assert "Permission denied" in captured.err

