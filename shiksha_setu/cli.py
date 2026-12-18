"""Offline-capable CLI tool for the ShikshaSetu Rural Student Support System."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from shiksha_setu.benchmark import run_benchmark
from shiksha_setu.models import PipelineConfig
from shiksha_setu.pipeline import generate_sample_csv, process_csv_file


def build_parser() -> argparse.ArgumentParser:
    """Create the argument parser for the ShikshaSetu CLI."""
    parser = argparse.ArgumentParser(
        prog="shikshasetu",
        description=(
            "ShikshaSetu Data Pipeline CLI - Offline CSV log cleaning, "
            "dropout risk feature engineering, and benchmarking."
        ),
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # process subcommand
    proc = subparsers.add_parser("process", help="Clean and process an input CSV log file.")
    proc.add_argument("-i", "--input", required=True, help="Path to raw input CSV file.")
    proc.add_argument("-o", "--output", required=True, help="Path to write cleaned CSV file.")
    proc.add_argument(
        "--chunk-size",
        type=int,
        default=50_000,
        help="Number of rows per chunk for streaming (default: 50000).",
    )
    proc.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Emit execution statistics as JSON.",
    )

    # generate-sample subcommand
    gen = subparsers.add_parser(
        "generate-sample",
        help="Generate a synthetic sample CSV dataset for offline testing.",
    )
    gen.add_argument("-o", "--output", required=True, help="Path to output sample CSV.")
    gen.add_argument("--rows", type=int, default=10_000, help="Number of rows (default: 10000).")
    gen.add_argument("--seed", type=int, default=42, help="Random seed (default: 42).")

    # benchmark subcommand
    bench = subparsers.add_parser(
        "benchmark",
        help="Benchmark vectorized pipeline vs naive Python loop.",
    )
    bench.add_argument("-i", "--input", required=True, help="Path to CSV file to benchmark.")
    bench.add_argument("--chunk-size", type=int, default=50_000, help="Chunk size.")
    bench.add_argument("--json", action="store_true", dest="as_json", help="Output JSON.")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the ShikshaSetu CLI and return an exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "process":
        config = PipelineConfig(chunk_size=args.chunk_size)
        _, stats = process_csv_file(args.input, args.output, config=config)
        payload = {
            "rows_read": stats.rows_read,
            "rows_cleaned": stats.rows_cleaned,
            "rows_dropped": stats.rows_dropped,
            "duplicates_removed": stats.duplicates_removed,
            "missing_values_imputed": stats.missing_values_imputed,
            "elapsed_seconds": round(stats.elapsed_seconds, 4),
            "peak_memory_mb": round(stats.peak_memory_mb, 3),
            "throughput_rows_per_sec": round(stats.throughput_rows_per_sec, 1),
        }
        if args.as_json:
            print(json.dumps(payload, indent=2))
        else:
            print(f"Processed {stats.rows_read} rows -> {stats.rows_cleaned} cleaned")
            print(
                f"Dropped: {stats.rows_dropped}, Duplicates removed: "
                f"{stats.duplicates_removed}, Imputed: {stats.missing_values_imputed}"
            )
            print(
                f"Time: {stats.elapsed_seconds:.4f}s | "
                f"Peak Memory: {stats.peak_memory_mb:.2f} MB | "
                f"Throughput: {stats.throughput_rows_per_sec:,.0f} rows/s"
            )
        return 0

    if args.command == "generate-sample":
        out_path = generate_sample_csv(args.output, num_rows=args.rows, seed=args.seed)
        print(f"Generated {args.rows} sample rows at {Path(out_path)}")
        return 0

    if args.command == "benchmark":
        config = PipelineConfig(chunk_size=args.chunk_size)
        res = run_benchmark(args.input, config=config)
        payload = {
            "num_rows": res.num_rows,
            "naive_seconds": round(res.naive_seconds, 4),
            "vectorized_seconds": round(res.vectorized_seconds, 4),
            "speedup_factor": round(res.speedup_factor, 2),
            "vectorized_peak_memory_mb": round(res.vectorized_peak_memory_mb, 3),
            "naive_peak_memory_mb": round(res.naive_peak_memory_mb, 3),
        }
        if args.as_json:
            print(json.dumps(payload, indent=2))
        else:
            print(f"Benchmark ({res.num_rows} rows):")
            print(
                f"  Naive loop:   {res.naive_seconds:.4f}s "
                f"(peak {res.naive_peak_memory_mb:.2f} MB)"
            )
            print(
                f"  Vectorized:   {res.vectorized_seconds:.4f}s "
                f"(peak {res.vectorized_peak_memory_mb:.2f} MB)"
            )
            print(f"  Speedup:      {res.speedup_factor:.2f}x")
        return 0

    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
