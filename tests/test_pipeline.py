"""Unit and integration tests for the ShikshaSetu data pipeline."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from shiksha_setu.models import PipelineConfig
from shiksha_setu.pipeline import (
    clean_student_logs_dataframe,
    generate_sample_csv,
    process_csv_file,
)


def test_clean_dataframe_handles_dirty_records(dirty_dataframe: pd.DataFrame) -> None:
    """Verify whitespace trimming, deduplication, clipping, imputation, and risk flags."""
    cleaned, stats = clean_student_logs_dataframe(dirty_dataframe)

    assert stats.rows_read == 7
    assert stats.duplicates_removed == 1
    assert stats.rows_cleaned == 3
    assert stats.rows_dropped == 3  # blank student_id, invalid state, invalid date
    assert stats.missing_values_imputed == 2  # STU-003 attendance_pct & assessment_score

    # STU-001 kept the latest duplicate (90.0 attendance, 75.0 score)
    stu1 = cleaned.loc[cleaned["student_id"] == "STU-001"].iloc[0]
    assert stu1["state"] == "Bihar"
    assert stu1["attendance_pct"] == pytest.approx(90.0)
    assert stu1["assessment_score"] == pytest.approx(75.0)
    assert stu1["dropout_risk_flag"] == 0

    # STU-002 values were clipped to [0, 100] and resources >= 0
    stu2 = cleaned.loc[cleaned["student_id"] == "STU-002"].iloc[0]
    assert stu2["attendance_pct"] == pytest.approx(100.0)
    assert stu2["assessment_score"] == pytest.approx(0.0)
    assert stu2["resources_allocated"] == pytest.approx(0.0)
    assert stu2["dropout_risk_flag"] == 1  # score < 40

    # Optimized dtypes
    assert cleaned["attendance_pct"].dtype == np.float32
    assert cleaned["assessment_score"].dtype == np.float32
    assert cleaned["dropout_risk_flag"].dtype == np.int8
    assert isinstance(cleaned["state"].dtype, pd.CategoricalDtype)


def test_missing_required_columns_raises() -> None:
    """Ensure ValueError is raised when required CSV columns are absent."""
    df = pd.DataFrame({"student_id": ["STU-1"], "state": ["Bihar"]})
    with pytest.raises(ValueError, match="Missing required CSV columns"):
        clean_student_logs_dataframe(df)


def test_empty_dataframe_returns_empty_with_schema() -> None:
    """Ensure an empty DataFrame with valid columns returns cleanly."""
    cols = [
        "student_id",
        "center_id",
        "state",
        "log_date",
        "attendance_pct",
        "assessment_score",
        "resources_allocated",
    ]
    empty_df = pd.DataFrame(columns=cols)
    cleaned, stats = clean_student_logs_dataframe(empty_df)

    assert cleaned.empty
    assert "risk_score" in cleaned.columns
    assert "dropout_risk_flag" in cleaned.columns
    assert stats.rows_read == 0
    assert stats.rows_cleaned == 0


def test_process_csv_file_chunked_streaming(tmp_path: Path) -> None:
    """Verify chunked streaming writes cleaned CSV output to disk."""
    raw_csv = tmp_path / "raw.csv"
    out_csv = tmp_path / "cleaned.csv"
    generate_sample_csv(raw_csv, num_rows=1_200, seed=7)

    cfg = PipelineConfig(chunk_size=300)
    result_df, stats = process_csv_file(raw_csv, output_path=out_csv, config=cfg)

    assert result_df is None
    assert out_csv.exists()
    assert stats.rows_read == 1_200
    assert stats.rows_cleaned > 0
    assert stats.elapsed_seconds > 0.0
    assert stats.peak_memory_mb > 0.0

    written = pd.read_csv(out_csv)
    assert len(written) == stats.rows_cleaned
    assert "risk_score" in written.columns
    assert "dropout_risk_flag" in written.columns


def test_process_csv_file_missing_file_raises(tmp_path: Path) -> None:
    """Verify FileNotFoundError for nonexistent input CSV."""
    with pytest.raises(FileNotFoundError):
        process_csv_file(tmp_path / "does_not_exist.csv")


def test_generate_sample_csv_negative_rows_raises(tmp_path: Path) -> None:
    """Verify ValueError when negative row count is requested."""
    with pytest.raises(ValueError, match="non-negative"):
        generate_sample_csv(tmp_path / "bad.csv", num_rows=-5)
