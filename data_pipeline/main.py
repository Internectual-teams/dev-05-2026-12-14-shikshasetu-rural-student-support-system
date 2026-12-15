"""PY-0002-W4-01: Implement CSV Data Ingestion and Cleaning Script.

CLI Tool for ShikshaSetu Rural Student Support System (Gramin Shiksha Vikas Foundation).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Optional, Sequence

try:
    from data_pipeline.cleaner import CleaningReport, clean_csv_file, generate_sample_csv
except ImportError:  # pragma: no cover - when run directly from inside data_pipeline/
    from cleaner import CleaningReport, clean_csv_file, generate_sample_csv


def build_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="shikshasetu-clean",
        description=(
            "ShikshaSetu Data Pipeline CLI: generate sample student CSV logs if missing, "
            "clean formatting errors, impute missing values, and remove duplicates."
        ),
    )
    parser.add_argument(
        "-i",
        "--input",
        default="student_raw.csv",
        help="Path to the raw student CSV file (default: student_raw.csv).",
    )
    parser.add_argument(
        "-o",
        "--output",
        default="student_cleaned.csv",
        help="Path to write the cleaned CSV file (default: student_cleaned.csv).",
    )
    parser.add_argument(
        "--generate-only",
        action="store_true",
        help="Only generate the sample raw CSV file and exit without cleaning.",
    )
    parser.add_argument(
        "--force-generate",
        action="store_true",
        help="Overwrite the input CSV with a fresh sample file before cleaning.",
    )
    parser.add_argument(
        "--no-auto-generate",
        action="store_true",
        help="Fail with an error if the input CSV does not exist instead of generating one.",
    )
    return parser


def _print_report(report: CleaningReport) -> None:
    """Print a human-readable summary of the cleaning run."""
    print("ShikshaSetu CSV Cleaning Complete")
    print("-" * 40)
    print(f"Input file             : {report.input_path}")
    print(f"Output file            : {report.output_path}")
    print(f"Raw rows read          : {report.raw_row_count}")
    print(f"Cleaned rows written   : {report.cleaned_row_count}")
    print(f"Invalid rows dropped   : {report.dropped_invalid_rows}")
    print(f"Duplicates removed     : {report.duplicates_removed}")
    print(f"Missing values imputed : {report.missing_values_imputed}")
    print(f"Formatting fixes       : {report.formatting_fixes}")


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Run the CLI pipeline and handle file I/O exceptions gracefully."""
    parser = build_parser()
    args = parser.parse_args(argv)

    input_path = Path(args.input)
    output_path = Path(args.output)

    try:
        if args.force_generate or args.generate_only:
            generated = generate_sample_csv(input_path, overwrite=args.force_generate)
            print(f"Generated sample raw CSV at: {generated}")
            if args.generate_only:
                return 0

        report = clean_csv_file(
            input_path=input_path,
            output_path=output_path,
            generate_if_missing=not args.no_auto_generate,
        )
        _print_report(report)
        return 0
    except FileNotFoundError as exc:
        print(f"Error: File not found - {exc}", file=sys.stderr)
        return 1
    except FileExistsError as exc:
        print(f"Error: File already exists (use --force-generate to overwrite) - {exc}", file=sys.stderr)
        return 1
    except IsADirectoryError as exc:
        print(f"Error: Expected a file path, got a directory - {exc}", file=sys.stderr)
        return 1
    except PermissionError as exc:
        print(f"Error: Permission denied accessing file - {exc}", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"Error: Invalid CSV content - {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"Error: File I/O failure - {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
