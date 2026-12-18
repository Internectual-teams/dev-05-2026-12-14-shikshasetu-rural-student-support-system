"""Unit tests for custom exceptions, structured logging, file I/O, and CLI error handling.

Ticket: PY-0002-W4-03
"""

import logging
import re
from pathlib import Path
from unittest.mock import patch

import pytest

from shikshasetu.cli import main
from shikshasetu.exceptions import (
    CLIExecutionError,
    DataParsingError,
    DataPipelineError,
    DataValidationError,
    EmptyDataError,
    FileOperationError,
    InvalidRecordError,
    MissingColumnError,
    ShikshaSetuError,
)
from shikshasetu.logging_config import configure_logging
from shikshasetu.pipeline import (
    read_csv_records,
    run_pipeline,
    validate_and_clean_record,
    write_cleaned_csv,
)


def _write_csv(path: Path, content: str) -> Path:
    path.write_text(content, encoding="utf-8")
    return path


class TestCustomExceptionHierarchy:
    def test_inheritance_hierarchy(self) -> None:
        assert issubclass(DataPipelineError, ShikshaSetuError)
        assert issubclass(FileOperationError, DataPipelineError)
        assert issubclass(DataParsingError, DataPipelineError)
        assert issubclass(DataValidationError, DataPipelineError)
        assert issubclass(MissingColumnError, DataValidationError)
        assert issubclass(EmptyDataError, DataValidationError)
        assert issubclass(InvalidRecordError, DataValidationError)
        assert issubclass(CLIExecutionError, ShikshaSetuError)

    def test_exception_context_formatting(self) -> None:
        err = InvalidRecordError(
            "Out of range",
            row_number=4,
            column="attendance_pct",
            value=120.0,
        )
        msg = str(err)
        assert "Out of range" in msg
        assert "row=4" in msg
        assert "column='attendance_pct'" in msg
        assert "value=120.0" in msg


class TestStructuredLogging:
    def test_structured_format_contains_timestamp_and_level(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        logger = configure_logging(level="DEBUG")
        logger.info("Pipeline started | rows=10")
        logger.warning("Skipping bad row | row=3")

        captured = capsys.readouterr()
        lines = [line for line in captured.err.strip().splitlines() if line]
        assert len(lines) == 2

        # Format: YYYY-MM-DDTHH:MM:SS+HHMM | LEVEL    | logger | message
        pattern = re.compile(
            r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{4} \| (INFO|WARNING)\s+\| shikshasetu \| .+"
        )
        assert pattern.match(lines[0])
        assert pattern.match(lines[1])

    def test_log_file_creation_and_output(self, tmp_path: Path) -> None:
        log_file = tmp_path / "logs" / "pipeline.log"
        logger = configure_logging(level="INFO", log_file=str(log_file))
        logger.error("Simulated error event")

        for handler in logger.handlers:
            handler.flush()

        content = log_file.read_text(encoding="utf-8")
        assert "ERROR" in content
        assert "Simulated error event" in content

    def test_invalid_log_level_raises_value_error(self) -> None:
        with pytest.raises(ValueError, match="Invalid log level"):
            configure_logging(level="NOT_A_LEVEL")

    def test_unwritable_log_file_raises_file_operation_error(self, tmp_path: Path) -> None:
        # Passing an existing directory as log_file triggers OSError on FileHandler
        with pytest.raises(FileOperationError):
            configure_logging(level="INFO", log_file=str(tmp_path))


class TestFileIOErrorHandling:
    def test_missing_input_file_raises_file_operation_error(self, tmp_path: Path) -> None:
        missing = tmp_path / "does_not_exist.csv"
        with pytest.raises(FileOperationError, match="does not exist"):
            read_csv_records(missing)

    def test_directory_as_input_raises_file_operation_error(self, tmp_path: Path) -> None:
        with pytest.raises(FileOperationError, match="not a file"):
            read_csv_records(tmp_path)

    def test_stat_os_error_raises_file_operation_error(self, tmp_path: Path) -> None:
        target = tmp_path / "restricted.csv"
        with patch.object(Path, "exists", side_effect=OSError("Permission denied")):
            with pytest.raises(FileOperationError, match="Failed to inspect input path"):
                read_csv_records(target)

    def test_invalid_utf8_encoding_raises_file_operation_error(self, tmp_path: Path) -> None:
        bad_file = tmp_path / "binary.csv"
        bad_file.write_bytes(b"\xff\xfe\x00\x00invalid_utf8")
        with pytest.raises(FileOperationError, match="Failed to read CSV file"):
            read_csv_records(bad_file)

    def test_malformed_csv_extra_columns_raises_data_parsing_error(
        self, tmp_path: Path
    ) -> None:
        csv_file = _write_csv(
            tmp_path / "malformed.csv",
            "student_id,center_id,state,attendance_pct,assessment_score\n"
            "S01,C01,Bihar,85,78,EXTRA_COL\n",
        )
        with pytest.raises(DataParsingError, match="more fields than header"):
            read_csv_records(csv_file)

    def test_write_csv_os_error_raises_file_operation_error(self, tmp_path: Path) -> None:
        records = [
            {
                "student_id": "S01",
                "center_id": "C01",
                "state": "Bihar",
                "attendance_pct": 90.0,
                "assessment_score": 82.0,
            }
        ]
        out_path = tmp_path / "out.csv"
        with patch.object(Path, "open", side_effect=PermissionError("Access denied")):
            with pytest.raises(FileOperationError, match="Failed to write cleaned CSV"):
                write_cleaned_csv(records, out_path)


class TestDataValidationAndPipeline:
    def test_missing_required_columns_raises_missing_column_error(
        self, tmp_path: Path
    ) -> None:
        csv_file = _write_csv(
            tmp_path / "missing_cols.csv",
            "student_id,center_id,state\nS01,C01,Bihar\n",
        )
        with pytest.raises(MissingColumnError) as exc_info:
            read_csv_records(csv_file)
        assert "attendance_pct" in exc_info.value.missing_columns
        assert "assessment_score" in exc_info.value.missing_columns

    def test_empty_file_raises_empty_data_error(self, tmp_path: Path) -> None:
        csv_file = _write_csv(tmp_path / "empty.csv", "")
        with pytest.raises(EmptyDataError):
            read_csv_records(csv_file)

    def test_header_only_raises_empty_data_error(self, tmp_path: Path) -> None:
        csv_file = _write_csv(
            tmp_path / "header_only.csv",
            "student_id,center_id,state,attendance_pct,assessment_score\n",
        )
        with pytest.raises(EmptyDataError):
            read_csv_records(csv_file)

    def test_utf8_bom_csv_is_parsed_cleanly(self, tmp_path: Path) -> None:
        csv_file = tmp_path / "bom.csv"
        csv_file.write_bytes(
            "\ufeffstudent_id,center_id,state,attendance_pct,assessment_score\n"
            "S01,C01,Bihar,90,85\n".encode("utf-8")
        )
        rows = read_csv_records(csv_file)
        assert len(rows) == 1
        assert rows[0]["student_id"] == "S01"

    @pytest.mark.parametrize(
        "bad_row,expected_col",
        [
            (
                {
                    "student_id": "",
                    "center_id": "C01",
                    "state": "Odisha",
                    "attendance_pct": "80",
                    "assessment_score": "75",
                },
                "student_id",
            ),
            (
                {
                    "student_id": "S02",
                    "center_id": "C01",
                    "state": "Odisha",
                    "attendance_pct": "105",
                    "assessment_score": "75",
                },
                "attendance_pct",
            ),
            (
                {
                    "student_id": "S03",
                    "center_id": "C01",
                    "state": "Jharkhand",
                    "attendance_pct": "85",
                    "assessment_score": "abc",
                },
                "assessment_score",
            ),
        ],
    )
    def test_invalid_record_raises_invalid_record_error(
        self, bad_row: dict[str, str], expected_col: str
    ) -> None:
        with pytest.raises(InvalidRecordError) as exc_info:
            validate_and_clean_record(bad_row, row_number=2)
        assert exc_info.value.column == expected_col

    def test_pipeline_non_strict_skips_invalid_rows_and_writes_output(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        csv_file = _write_csv(
            tmp_path / "mixed.csv",
            "student_id,center_id,state,attendance_pct,assessment_score\n"
            "S01,C01,bihar,92.5,81\n"
            "S02,C01,bihar,-5,70\n"
            "S03,C02,odisha,88,79.25\n",
        )
        out_file = tmp_path / "cleaned.csv"

        with caplog.at_level(logging.WARNING, logger="shikshasetu.pipeline"):
            result = run_pipeline(str(csv_file), str(out_file), strict=False)

        assert result.total_rows == 3
        assert result.valid_rows == 2
        assert result.invalid_rows == 1
        assert out_file.exists()
        assert "Skipping invalid record" in caplog.text

    def test_pipeline_strict_fails_fast(self, tmp_path: Path) -> None:
        csv_file = _write_csv(
            tmp_path / "mixed.csv",
            "student_id,center_id,state,attendance_pct,assessment_score\n"
            "S01,C01,bihar,92.5,81\n"
            "S02,C01,bihar,150,70\n",
        )
        with pytest.raises(InvalidRecordError):
            run_pipeline(str(csv_file), strict=True)

    def test_pipeline_all_rows_invalid_raises_validation_error(self, tmp_path: Path) -> None:
        csv_file = _write_csv(
            tmp_path / "all_bad.csv",
            "student_id,center_id,state,attendance_pct,assessment_score\n"
            "S01,C01,bihar,bad,81\n",
        )
        with pytest.raises(DataValidationError, match="All 1 data rows failed"):
            run_pipeline(str(csv_file), strict=False)


class TestCLIExecution:
    def test_cli_success_exit_code_zero(self, tmp_path: Path) -> None:
        in_csv = _write_csv(
            tmp_path / "valid.csv",
            "student_id,center_id,state,attendance_pct,assessment_score\n"
            "S01,C01,jharkhand,91,84\n",
        )
        out_csv = tmp_path / "out.csv"
        log_file = tmp_path / "cli.log"

        exit_code = main(
            [
                "--input",
                str(in_csv),
                "--output",
                str(out_csv),
                "--log-file",
                str(log_file),
                "--log-level",
                "INFO",
            ]
        )
        assert exit_code == 0
        assert out_csv.exists()
        assert "CLI execution succeeded" in log_file.read_text(encoding="utf-8")

    def test_cli_missing_file_returns_nonzero(self, tmp_path: Path) -> None:
        exit_code = main(["--input", str(tmp_path / "nope.csv")])
        assert exit_code == 1

    def test_cli_empty_input_arg_returns_nonzero(self) -> None:
        exit_code = main(["--input", "   "])
        assert exit_code == 1

    def test_cli_strict_validation_error_returns_nonzero(self, tmp_path: Path) -> None:
        in_csv = _write_csv(
            tmp_path / "bad.csv",
            "student_id,center_id,state,attendance_pct,assessment_score\n"
            "S01,C01,bihar,999,84\n",
        )
        exit_code = main(["--input", str(in_csv), "--strict"])
        assert exit_code == 1
