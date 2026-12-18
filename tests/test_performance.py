"""Performance and memory benchmark tests for the ShikshaSetu pipeline."""

from pathlib import Path

import pytest

from shiksha_setu.benchmark import run_benchmark
from shiksha_setu.models import PipelineConfig
from shiksha_setu.pipeline import process_csv_file


@pytest.mark.performance
def test_pipeline_throughput_and_memory_on_50k_rows(
    large_sample_csv: Path,
    tmp_path: Path,
) -> None:
    """Assert 50,000 rows are cleaned quickly with bounded peak memory."""
    out_csv = tmp_path / "out_50k.csv"
    cfg = PipelineConfig(chunk_size=25_000)

    _, stats = process_csv_file(large_sample_csv, output_path=out_csv, config=cfg)

    assert stats.rows_read == 50_000
    assert stats.elapsed_seconds < 5.0, (
        f"Pipeline took {stats.elapsed_seconds:.2f}s, expected < 5.0s"
    )
    assert stats.throughput_rows_per_sec >= 10_000, (
        f"Throughput {stats.throughput_rows_per_sec:.0f} rows/s below 10,000 rows/s"
    )
    assert stats.peak_memory_mb < 60.0, (
        f"Peak memory {stats.peak_memory_mb:.2f} MB exceeded 60.0 MB budget"
    )


@pytest.mark.performance
def test_vectorized_pipeline_faster_than_naive_loop(large_sample_csv: Path) -> None:
    """Assert the refactored vectorized pipeline outperforms the naive Python loop."""
    result = run_benchmark(large_sample_csv)

    assert result.num_rows == 50_000
    assert result.vectorized_seconds < result.naive_seconds, (
        f"Vectorized ({result.vectorized_seconds:.4f}s) should be faster than "
        f"naive ({result.naive_seconds:.4f}s)"
    )
    assert result.speedup_factor >= 1.5, (
        f"Expected at least 1.5x speedup, got {result.speedup_factor:.2f}x"
    )
