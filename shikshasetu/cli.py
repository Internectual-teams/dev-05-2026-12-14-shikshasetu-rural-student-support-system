"""CLI entrypoint for the ShikshaSetu Data Pipeline Tool.

Ticket: PY-0002-W4-03
"""

import argparse
import logging
import sys
from typing import Optional, Sequence

from shikshasetu.exceptions import CLIExecutionError, ShikshaSetuError
from shikshasetu.logging_config import configure_logging
from shikshasetu.pipeline import run_pipeline


def build_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="shikshasetu-cli",
        description=(
            "ShikshaSetu Data Pipeline CLI: clean and validate rural education "
            "center CSV logs with structured logging and error handling."
        ),
    )
    parser.add_argument(
        "-i",
        "--input",
        required=True,
        help="Path to the raw input CSV log file.",
    )
    parser.add_argument(
        "-o",
        "--output",
        default=None,
        help="Optional path to write the cleaned output CSV file.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Fail immediately on the first invalid record instead of skipping.",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"],
        help="Logging verbosity level (default: INFO).",
    )
    parser.add_argument(
        "--log-file",
        default=None,
        help="Optional path to write structured logs to a file.",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Run the ShikshaSetu CLI and return an OS exit code."""
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 2

    try:
        logger = configure_logging(level=args.log_level, log_file=args.log_file)
    except (ValueError, ShikshaSetuError) as exc:
        print(f"CRITICAL: Failed to configure logging: {exc}", file=sys.stderr)
        return 2

    logger.info(
        "CLI execution started | input=%s output=%s strict=%s log_level=%s",
        args.input,
        args.output,
        args.strict,
        args.log_level,
    )

    try:
        if not args.input.strip():
            raise CLIExecutionError("Input path cannot be empty")
        result = run_pipeline(
            input_path=args.input,
            output_path=args.output,
            strict=args.strict,
        )
    except ShikshaSetuError as exc:
        logger.error("CLI execution failed | error_type=%s message=%s", type(exc).__name__, exc)
        return 1
    except Exception as exc:  # pragma: no cover - defensive boundary
        logger.critical("Unexpected unhandled error | error=%s", exc, exc_info=True)
        return 1

    logger.info(
        "CLI execution succeeded | valid_rows=%d invalid_rows=%d",
        result.valid_rows,
        result.invalid_rows,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
