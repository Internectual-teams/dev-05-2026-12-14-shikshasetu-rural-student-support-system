"""Benchmarking utilities for comparing naive vs vectorized pipeline performance."""

from __future__ import annotations

import time
import tracemalloc
from dataclasses import dataclass
from pathlib import Path

from shiksha_setu.models import PipelineConfig
from shiksha_setu.pipeline import process_csv_file, process_records_naive


@dataclass(frozen=True)
class BenchmarkResult:
    """Comparison metrics between the naive loop and vectorized pipeline."""

    num_rows: int
    naive_seconds: float
    vectorized_seconds: float
    speedup_factor: float
    vectorized_peak_memory_mb: float
    naive_peak_memory_mb: float


def run_benchmark(
    csv_path: str | Path,
    config: PipelineConfig | None = None,
) -> BenchmarkResult:
    """Run both naive and vectorized pipelines on ``csv_path`` and compare metrics."""
    cfg = config or PipelineConfig()

    tracemalloc.start()
    t0 = time.perf_counter()
    naive_records = process_records_naive(csv_path, cfg)
    naive_elapsed = time.perf_counter() - t0
    _, naive_peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    _, vec_stats = process_csv_file(csv_path, output_path=None, config=cfg)

    speedup = naive_elapsed / vec_stats.elapsed_seconds if vec_stats.elapsed_seconds > 0 else 0.0
    return BenchmarkResult(
        num_rows=max(vec_stats.rows_read, len(naive_records)),
        naive_seconds=naive_elapsed,
        vectorized_seconds=vec_stats.elapsed_seconds,
        speedup_factor=speedup,
        vectorized_peak_memory_mb=vec_stats.peak_memory_mb,
        naive_peak_memory_mb=naive_peak / (1024 * 1024),
    )
