"""Shared pytest fixtures for ShikshaSetu tests."""

from pathlib import Path

import pandas as pd
import pytest

from shiksha_setu.pipeline import generate_sample_csv


@pytest.fixture
def dirty_dataframe() -> pd.DataFrame:
    """Return a small DataFrame containing realistic dirty rural center logs."""
    return pd.DataFrame(
        [
            {
                "student_id": " STU-001 ",
                "center_id": " CTR-01 ",
                "state": " bihar ",
                "log_date": "2026-01-10",
                "attendance_pct": "85.0",
                "assessment_score": "72.0",
                "resources_allocated": "4",
            },
            {
                "student_id": "STU-001",
                "center_id": "CTR-01",
                "state": "Bihar",
                "log_date": "2026-01-10",
                "attendance_pct": "90.0",
                "assessment_score": "75.0",
                "resources_allocated": "5",
            },
            {
                "student_id": "STU-002",
                "center_id": "CTR-02",
                "state": "Jharkhand",
                "log_date": "2026-01-11",
                "attendance_pct": "120.0",
                "assessment_score": "-10.0",
                "resources_allocated": "-2",
            },
            {
                "student_id": "STU-003",
                "center_id": "CTR-03",
                "state": "Odisha",
                "log_date": "2026-01-12",
                "attendance_pct": "",
                "assessment_score": "N/A",
                "resources_allocated": "3",
            },
            {
                "student_id": "",
                "center_id": "CTR-04",
                "state": "Bihar",
                "log_date": "2026-01-12",
                "attendance_pct": "80.0",
                "assessment_score": "70.0",
                "resources_allocated": "2",
            },
            {
                "student_id": "STU-004",
                "center_id": "CTR-04",
                "state": "UnknownState",
                "log_date": "2026-01-12",
                "attendance_pct": "80.0",
                "assessment_score": "70.0",
                "resources_allocated": "2",
            },
            {
                "student_id": "STU-005",
                "center_id": "CTR-05",
                "state": "Odisha",
                "log_date": "not-a-date",
                "attendance_pct": "80.0",
                "assessment_score": "70.0",
                "resources_allocated": "2",
            },
        ]
    )


@pytest.fixture
def large_sample_csv(tmp_path: Path) -> Path:
    """Generate a 50,000-row CSV file for performance and memory tests."""
    csv_path = tmp_path / "large_logs.csv"
    return generate_sample_csv(csv_path, num_rows=50_000, seed=123, dirty_ratio=0.05)
