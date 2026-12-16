"""PY-0002-W4-02: Command-Line Interface (CLI) for ShikshaSetu Data Operations."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

try:
    from data_pipeline.pipeline import (
        DEFAULT_REQUIRED_COLUMNS,
        VALID_MISSING_STRATEGIES,
        VALID_REPORT_FORMATS,
        PipelineError,
        clean_csv,
        generate_report,
        validate_csv,
    )
except ImportError:  # pragma: no cover - when run directly from inside data_pipeline/
    from pipeline import (
        DEFAULT_REQUIRED_COLUMNS,
        VALID_MISSING_STRATEGIES,
        VALID_REPORT_FORMATS,
        PipelineError,
        clean_csv,
        generate_report,
        validate_csv,
    )

__version__ = "1.0.0"


def _percentage_type(raw_value: str) -> float:
    """Parse and validate a percentage threshold in the inclusive range [0, 100]."""
    try:
        value = float(raw_value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"'{raw_value}' is not a valid number."
        ) from exc
    if value < 0.0 or value > 100.0:
        raise argparse.ArgumentTypeError(
            f"Value {value} must be between 0 and 100."
        )
    return value


def _non_empty_str(raw_value: str) -> str:
    """Ensure a string argument is not blank."""
    stripped = raw_value.strip()
    if not stripped:
        raise argparse.ArgumentTypeError("Value cannot be empty.")
    return stripped


def build_parser() -> argparse.ArgumentParser:
    """Build and configure the top-level ShikshaSetu CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="shikshasetu",
        description=(
            "ShikshaSetu Data Pipeline CLI — offline-capable tool for Gramin Shiksha "
            "Vikas Foundation field coordinators to clean, validate, and summarize "
            "rural education center CSV logs."
        ),
        epilog=(
            "Examples:\n"
            "  python main.py clean data/logs.csv --output data/logs_clean.csv\n"
            "  python main.py validate data/logs_clean.csv --strict\n"
            "  python main.py report data/logs_clean.csv --format json --group-by state"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Enable detailed diagnostic output.",
    )

    subparsers = parser.add_subparsers(
        title="subcommands",
        dest="command",
        required=True,
        metavar="{clean,validate,report}",
        help="Data pipeline operation to run.",
    )

    # --- clean subcommand ---
    clean_parser = subparsers.add_parser(
        "clean",
        help="Clean and normalize an incoming student log CSV file.",
        description=(
            "Trim whitespace, standardize IDs/state names, handle missing values, "
            "clamp out-of-range metrics, and remove duplicate student entries."
        ),
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    clean_parser.add_argument(
        "input_file",
        type=Path,
        help="Path to the raw input CSV file.",
    )
    clean_parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Destination path for the cleaned CSV (defaults to <input>_cleaned.csv).",
    )
    clean_parser.add_argument(
        "--missing-strategy",
        choices=VALID_MISSING_STRATEGIES,
        default="drop",
        help="How to handle rows with missing numeric fields.",
    )
    clean_parser.add_argument(
        "--no-deduplicate",
        action="store_true",
        help="Keep duplicate (student_id, center_id) rows instead of removing them.",
    )
    clean_parser.add_argument(
        "--no-clamp",
        action="store_true",
        help="Do not clamp attendance_pct or assessment_score values to [0, 100].",
    )
    clean_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simulate cleaning and print summary counts without writing an output file.",
    )

    # --- validate subcommand ---
    validate_parser = subparsers.add_parser(
        "validate",
        help="Run schema and data-quality checks on a CSV file.",
        description=(
            "Verify required columns, numeric types, [0, 100] bounds, and duplicate "
            "student records. Exits with code 1 if validation errors are found."
        ),
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    validate_parser.add_argument(
        "input_file",
        type=Path,
        help="Path to the CSV file to validate.",
    )
    validate_parser.add_argument(
        "--required-columns",
        nargs="+",
        type=_non_empty_str,
        default=list(DEFAULT_REQUIRED_COLUMNS),
        help="Space-separated list of column names required in the CSV header.",
    )
    validate_parser.add_argument(
        "--strict",
        action="store_true",
        help="Treat warnings (such as duplicate records) as validation errors.",
    )
    validate_parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Optional path to save the validation result as a JSON file.",
    )

    # --- report subcommand ---
    report_parser = subparsers.add_parser(
        "report",
        help="Export summary statistics and at-risk student counts.",
        description=(
            "Aggregate attendance and assessment metrics from a student log CSV "
            "and export a summary report in txt, json, or csv format."
        ),
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    report_parser.add_argument(
        "input_file",
        type=Path,
        help="Path to the cleaned CSV file to summarize.",
    )
    report_parser.add_argument(
        "-f",
        "--format",
        dest="report_format",
        choices=VALID_REPORT_FORMATS,
        default="txt",
        help="Output format for the summary report.",
    )
    report_parser.add_argument(
        "--group-by",
        type=_non_empty_str,
        default="state",
        help="Column name to group summary metrics by (e.g., state, center_id).",
    )
    report_parser.add_argument(
        "--no-group",
        action="store_true",
        help="Disable grouped breakdown and compute overall metrics only.",
    )
    report_parser.add_argument(
        "--attendance-threshold",
        type=_percentage_type,
        default=75.0,
        help="Minimum attendance percentage [0-100] before a student is flagged at-risk.",
    )
    report_parser.add_argument(
        "--score-threshold",
        type=_percentage_type,
        default=40.0,
        help="Minimum assessment score [0-100] before a student is flagged at-risk.",
    )
    report_parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Optional file path to write the report (prints to stdout if omitted).",
    )

    return parser


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments using the ShikshaSetu parser."""
    parser = build_parser()
    return parser.parse_args(argv)


def _run_clean(args: argparse.Namespace) -> int:
    result = clean_csv(
        args.input_file,
        args.output,
        missing_strategy=args.missing_strategy,
        deduplicate=not args.no_deduplicate,
        clamp_ranges=not args.no_clamp,
        dry_run=args.dry_run,
    )
    mode = "DRY-RUN" if result.dry_run else "CLEANED"
    print(f"[{mode}] Input rows: {result.input_rows} -> Output rows: {result.output_rows}")
    if args.verbose or result.dry_run:
        print(
            f"  Duplicates removed: {result.duplicates_removed}, "
            f"Missing handled: {result.missing_handled}, "
            f"Values clamped: {result.values_clamped}"
        )
    if result.output_path is not None:
        print(f"  Saved to: {result.output_path}")
    return 0


def _run_validate(args: argparse.Namespace) -> int:
    result = validate_csv(
        args.input_file,
        required_columns=args.required_columns,
        strict=args.strict,
        output_path=args.output,
    )
    status = "VALID" if result.is_valid else "INVALID"
    print(f"[{status}] Checked {result.total_rows} rows in '{result.input_path}'.")
    if result.warnings:
        print(f"Warnings ({len(result.warnings)}):")
        for warning in result.warnings:
            print(f"  - {warning}")
    if result.errors:
        print(f"Errors ({len(result.errors)}):", file=sys.stderr)
        for error in result.errors:
            print(f"  - {error}", file=sys.stderr)
    if result.output_path is not None:
        print(f"Validation report written to: {result.output_path}")
    return 0 if result.is_valid else 1


def _run_report(args: argparse.Namespace) -> int:
    group_col = None if args.no_group else args.group_by
    result = generate_report(
        args.input_file,
        report_format=args.report_format,
        group_by=group_col,
        attendance_threshold=args.attendance_threshold,
        score_threshold=args.score_threshold,
        output_path=args.output,
    )
    if result.output_path is not None:
        print(f"[REPORT] Exported {result.report_format} report to: {result.output_path}")
    else:
        print(result.rendered_output)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point returning an integer process exit code."""
    args = parse_args(argv)
    try:
        if args.command == "clean":
            return _run_clean(args)
        if args.command == "validate":
            return _run_validate(args)
        if args.command == "report":
            return _run_report(args)
    except PipelineError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"File system error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
