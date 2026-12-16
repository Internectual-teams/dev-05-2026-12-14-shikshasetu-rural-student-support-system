"""Unit tests for ShikshaSetu CLI argument parsing and data pipeline commands."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from data_pipeline.cli import build_parser, main, parse_args


@pytest.fixture
def messy_csv(tmp_path: Path) -> Path:
    """Create a sample raw student log CSV with whitespace, duplicates, and outliers."""
    content = (
        "student_id,center_id,state,attendance_pct,assessment_score\n"
        " stu01 , c01 , rajasthan , 82.5 , 74 \n"
        "STU01,C01,Rajasthan,82.5,74\n"
        "stu02,c02,bihar,115,65\n"
        "stu03,c02,bihar,,50\n"
        "stu04,c03,odisha,60,35\n"
    )
    path = tmp_path / "raw_logs.csv"
    path.write_text(content, encoding="utf-8")
    return path


@pytest.fixture
def clean_csv_file(tmp_path: Path) -> Path:
    """Create a valid cleaned student log CSV."""
    content = (
        "student_id,center_id,state,attendance_pct,assessment_score\n"
        "STU01,C01,Rajasthan,85,78\n"
        "STU02,C02,Bihar,70,65\n"
        "STU03,C03,Odisha,90,30\n"
    )
    path = tmp_path / "clean_logs.csv"
    path.write_text(content, encoding="utf-8")
    return path


# ---------------------------------------------------------------------------
# Argument Parsing Tests
# ---------------------------------------------------------------------------


class TestCLIArgumentParsing:
    """Verify argparse configuration, defaults, and invalid argument rejection."""

    def test_clean_defaults(self) -> None:
        args = parse_args(["clean", "logs.csv"])
        assert args.command == "clean"
        assert args.input_file == Path("logs.csv")
        assert args.output is None
        assert args.missing_strategy == "drop"
        assert args.no_deduplicate is False
        assert args.no_clamp is False
        assert args.dry_run is False

    def test_clean_all_options(self) -> None:
        args = parse_args(
            [
                "-v",
                "clean",
                "in.csv",
                "--output",
                "out.csv",
                "--missing-strategy",
                "fill-zero",
                "--no-deduplicate",
                "--no-clamp",
                "--dry-run",
            ]
        )
        assert args.verbose is True
        assert args.output == Path("out.csv")
        assert args.missing_strategy == "fill-zero"
        assert args.no_deduplicate is True
        assert args.no_clamp is True
        assert args.dry_run is True

    def test_validate_defaults_and_flags(self) -> None:
        args = parse_args(
            [
                "validate",
                "data.csv",
                "--required-columns",
                "student_id",
                "state",
                "--strict",
                "-o",
                "val.json",
            ]
        )
        assert args.command == "validate"
        assert args.input_file == Path("data.csv")
        assert args.required_columns == ["student_id", "state"]
        assert args.strict is True
        assert args.output == Path("val.json")

    def test_report_defaults_and_flags(self) -> None:
        args = parse_args(
            [
                "report",
                "clean.csv",
                "--format",
                "json",
                "--group-by",
                "center_id",
                "--attendance-threshold",
                "80",
                "--score-threshold",
                "45.5",
                "--output",
                "summary.json",
            ]
        )
        assert args.command == "report"
        assert args.report_format == "json"
        assert args.group_by == "center_id"
        assert args.attendance_threshold == 80.0
        assert args.score_threshold == 45.5
        assert args.output == Path("summary.json")

    def test_missing_subcommand_exits(self) -> None:
        with pytest.raises(SystemExit) as exc_info:
            parse_args([])
        assert exc_info.value.code == 2

    def test_unknown_subcommand_exits(self) -> None:
        with pytest.raises(SystemExit) as exc_info:
            parse_args(["train", "data.csv"])
        assert exc_info.value.code == 2

    def test_missing_input_file_argument_exits(self) -> None:
        with pytest.raises(SystemExit) as exc_info:
            parse_args(["clean"])
        assert exc_info.value.code == 2

    @pytest.mark.parametrize(
        "argv",
        [
            ["clean", "a.csv", "--missing-strategy", "median"],
            ["report", "a.csv", "--format", "pdf"],
            ["report", "a.csv", "--attendance-threshold", "-1"],
            ["report", "a.csv", "--attendance-threshold", "105"],
            ["report", "a.csv", "--score-threshold", "abc"],
            ["report", "a.csv", "--group-by", "   "],
        ],
    )
    def test_invalid_option_values_rejected(self, argv: list[str]) -> None:
        with pytest.raises(SystemExit) as exc_info:
            parse_args(argv)
        assert exc_info.value.code == 2

    def test_version_flag_exits_cleanly(self, capsys: pytest.CaptureFixture[str]) -> None:
        parser = build_parser()
        with pytest.raises(SystemExit) as exc_info:
            parser.parse_args(["--version"])
        assert exc_info.value.code == 0
        captured = capsys.readouterr()
        assert "shikshasetu" in captured.out


# ---------------------------------------------------------------------------
# End-to-End Execution & Error Handling Tests
# ---------------------------------------------------------------------------


class TestCLIExecution:
    """Verify end-to-end execution of clean, validate, and report commands."""

    def test_nonexistent_file_handled_gracefully(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        missing = tmp_path / "does_not_exist.csv"
        exit_code = main(["validate", str(missing)])
        assert exit_code == 2
        captured = capsys.readouterr()
        assert "Input file not found" in captured.err

    def test_non_csv_extension_rejected(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        txt_file = tmp_path / "notes.txt"
        txt_file.write_text("hello", encoding="utf-8")
        exit_code = main(["clean", str(txt_file)])
        assert exit_code == 2
        captured = capsys.readouterr()
        assert "Unsupported file type" in captured.err

    def test_clean_command_writes_normalized_csv(
        self, messy_csv: Path, tmp_path: Path
    ) -> None:
        out_path = tmp_path / "out" / "cleaned.csv"
        exit_code = main(["-v", "clean", str(messy_csv), "--output", str(out_path)])
        assert exit_code == 0
        assert out_path.exists()
        lines = out_path.read_text(encoding="utf-8").strip().splitlines()
        # Header + 3 valid unique rows (1 duplicate removed, 1 missing dropped)
        assert len(lines) == 4
        assert "STU01,C01,Rajasthan,82.5,74" in lines[1]
        assert "STU02,C02,Bihar,100,65" in lines[2]

    def test_clean_dry_run_does_not_write_file(
        self, messy_csv: Path, tmp_path: Path
    ) -> None:
        out_path = tmp_path / "should_not_exist.csv"
        exit_code = main(["clean", str(messy_csv), "--output", str(out_path), "--dry-run"])
        assert exit_code == 0
        assert not out_path.exists()

    def test_validate_clean_file_succeeds(self, clean_csv_file: Path) -> None:
        exit_code = main(["validate", str(clean_csv_file)])
        assert exit_code == 0

    def test_validate_strict_fails_on_duplicates_and_writes_json(
        self, messy_csv: Path, tmp_path: Path
    ) -> None:
        report_path = tmp_path / "validation.json"
        exit_code = main(
            ["validate", str(messy_csv), "--strict", "--output", str(report_path)]
        )
        assert exit_code == 1
        data = json.loads(report_path.read_text(encoding="utf-8"))
        assert data["is_valid"] is False
        assert len(data["errors"]) >= 2

    def test_report_json_output(
        self, clean_csv_file: Path, tmp_path: Path
    ) -> None:
        out_json = tmp_path / "report.json"
        exit_code = main(
            [
                "report",
                str(clean_csv_file),
                "--format",
                "json",
                "--group-by",
                "state",
                "--output",
                str(out_json),
            ]
        )
        assert exit_code == 0
        payload = json.loads(out_json.read_text(encoding="utf-8"))
        assert payload["overall"]["records"] == 3
        assert payload["overall"]["at_risk_count"] == 2
        assert "Rajasthan" in payload["groups"]
        assert "Bihar" in payload["groups"]
        assert "Odisha" in payload["groups"]

    def test_report_invalid_group_by_column_returns_error(
        self, clean_csv_file: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        exit_code = main(["report", str(clean_csv_file), "--group-by", "nonexistent"])
        assert exit_code == 2
        captured = capsys.readouterr()
        assert "column not found" in captured.err
