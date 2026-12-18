"""High-performance vectorized and chunked CSV data pipeline for ShikshaSetu."""

from __future__ import annotations

import csv
import time
import tracemalloc
from pathlib import Path

import numpy as np
import pandas as pd

from shiksha_setu.models import (
    REQUIRED_COLUMNS,
    SUPPORTED_STATES,
    PipelineConfig,
    PipelineStats,
)


def _validate_columns(columns: pd.Index | list[str]) -> None:
    """Ensure all required columns are present in the input dataset."""
    missing = [col for col in REQUIRED_COLUMNS if col not in columns]
    if missing:
        raise ValueError(f"Missing required CSV columns: {', '.join(missing)}")


def _impute_numeric_series(series: pd.Series) -> tuple[pd.Series, int]:
    """Coerce a series to float32 and impute missing values with the median."""
    numeric = pd.to_numeric(series, errors="coerce")
    missing_count = int(numeric.isna().sum())
    if missing_count > 0:
        median_val = numeric.median()
        fill_val = 0.0 if pd.isna(median_val) else float(median_val)
        numeric = numeric.fillna(fill_val)
    return numeric.astype(np.float32), missing_count


def clean_student_logs_dataframe(
    df: pd.DataFrame,
    config: PipelineConfig | None = None,
) -> tuple[pd.DataFrame, PipelineStats]:
    """Clean and enrich a DataFrame of rural education center logs using vectorized ops.

    Args:
        df: Raw input DataFrame containing student attendance, scores, and resources.
        config: Optional pipeline configuration.

    Returns:
        Tuple of (cleaned DataFrame, PipelineStats).
    """
    cfg = config or PipelineConfig()
    _validate_columns(df.columns)

    stats = PipelineStats(rows_read=len(df))
    if df.empty:
        cleaned_empty = df.copy()
        cleaned_empty["risk_score"] = pd.Series(dtype="float32")
        cleaned_empty["dropout_risk_flag"] = pd.Series(dtype="int8")
        return cleaned_empty, stats

    work = df.loc[:, list(REQUIRED_COLUMNS)].copy()

    # Vectorized string normalization (map unique state strings to avoid N regex/title calls)
    work["student_id"] = work["student_id"].astype("string").str.strip()
    work["center_id"] = work["center_id"].astype("string").str.strip()

    raw_states = work["state"].astype("string")
    state_map = {val: val.strip().title() for val in raw_states.dropna().unique()}
    work["state"] = raw_states.map(state_map).astype("string")

    # Drop rows without a valid student_id or allowed state
    valid_id_mask = work["student_id"].notna() & (work["student_id"] != "")
    valid_state_mask = work["state"].isin(cfg.allowed_states)
    work = work.loc[valid_id_mask & valid_state_mask].copy()

    # Parse dates vectorized (fast ISO8601 path with fallback) and drop invalid dates
    work["log_date"] = pd.to_datetime(work["log_date"], format="ISO8601", errors="coerce")
    work = work.loc[work["log_date"].notna()].copy()

    # Deduplicate on (student_id, log_date)
    before_dedup = len(work)
    work = work.drop_duplicates(subset=["student_id", "log_date"], keep="last")
    stats.duplicates_removed = before_dedup - len(work)

    # Vectorized numeric coercion, imputation, and range clipping
    imputed_total = 0
    for col, low, high in (
        ("attendance_pct", cfg.min_attendance_pct, cfg.max_attendance_pct),
        ("assessment_score", cfg.min_score, cfg.max_score),
    ):
        series, imputed = _impute_numeric_series(work[col])
        imputed_total += imputed
        work[col] = np.clip(series.to_numpy(dtype=np.float32), low, high)

    res_series, res_imputed = _impute_numeric_series(work["resources_allocated"])
    imputed_total += res_imputed
    work["resources_allocated"] = np.maximum(
        res_series.to_numpy(dtype=np.float32), np.float32(0.0)
    )
    stats.missing_values_imputed = imputed_total

    # Vectorized dropout risk feature engineering
    att_arr = work["attendance_pct"].to_numpy(dtype=np.float32)
    score_arr = work["assessment_score"].to_numpy(dtype=np.float32)

    risk_score = (
        np.float32(0.6) * (np.float32(100.0) - att_arr)
        + np.float32(0.4) * (np.float32(100.0) - score_arr)
    ).astype(np.float32)

    dropout_flag = (
        (att_arr < cfg.dropout_attendance_threshold)
        | (score_arr < cfg.dropout_score_threshold)
    ).astype(np.int8)

    work["risk_score"] = risk_score
    work["dropout_risk_flag"] = dropout_flag

    # Memory-efficient categorical encoding
    work["state"] = work["state"].astype("category")
    work["center_id"] = work["center_id"].astype("category")

    work.reset_index(drop=True, inplace=True)
    stats.rows_cleaned = len(work)
    stats.rows_dropped = stats.rows_read - stats.rows_cleaned - stats.duplicates_removed
    return work, stats


def process_csv_file(
    input_path: str | Path,
    output_path: str | Path | None = None,
    config: PipelineConfig | None = None,
) -> tuple[pd.DataFrame | None, PipelineStats]:
    """Stream-process a CSV file in chunks, optionally writing cleaned output to disk.

    Tracks elapsed wall time and peak memory usage via ``tracemalloc``.
    When ``output_path`` is provided, cleaned chunks are streamed directly to CSV
    to keep memory bounded; otherwise the combined DataFrame is returned.
    """
    cfg = config or PipelineConfig()
    src = Path(input_path)
    if not src.exists():
        raise FileNotFoundError(f"Input CSV file not found: {src}")

    dst = Path(output_path) if output_path is not None else None
    if dst is not None:
        dst.parent.mkdir(parents=True, exist_ok=True)

    aggregate = PipelineStats()
    cleaned_chunks: list[pd.DataFrame] = []
    header_written = False

    tracemalloc_was_running = tracemalloc.is_tracing()
    if not tracemalloc_was_running:
        tracemalloc.start()

    start_time = time.perf_counter()
    try:
        reader = pd.read_csv(
            src,
            chunksize=cfg.chunk_size,
            dtype={
                "student_id": "string",
                "center_id": "string",
                "state": "string",
                "log_date": "string",
            },
            na_values=["N/A", "NA", "null", "NULL", ""],
        )
        for chunk in reader:
            cleaned_chunk, chunk_stats = clean_student_logs_dataframe(chunk, cfg)
            aggregate.rows_read += chunk_stats.rows_read
            aggregate.rows_cleaned += chunk_stats.rows_cleaned
            aggregate.rows_dropped += chunk_stats.rows_dropped
            aggregate.duplicates_removed += chunk_stats.duplicates_removed
            aggregate.missing_values_imputed += chunk_stats.missing_values_imputed

            if dst is not None:
                cleaned_chunk.to_csv(
                    dst,
                    mode="w" if not header_written else "a",
                    header=not header_written,
                    index=False,
                    date_format="%Y-%m-%d",
                )
                header_written = True
            else:
                cleaned_chunks.append(cleaned_chunk)
    finally:
        aggregate.elapsed_seconds = time.perf_counter() - start_time
        _, peak_bytes = tracemalloc.get_traced_memory()
        aggregate.peak_memory_mb = peak_bytes / (1024 * 1024)
        if not tracemalloc_was_running:
            tracemalloc.stop()

    if dst is not None:
        return None, aggregate

    if not cleaned_chunks:
        empty_df = pd.DataFrame(columns=list(REQUIRED_COLUMNS))
        return clean_student_logs_dataframe(empty_df, cfg)[0], aggregate

    combined = pd.concat(cleaned_chunks, ignore_index=True)
    # Cross-chunk deduplication when returning in-memory DataFrame
    before = len(combined)
    combined = combined.drop_duplicates(subset=["student_id", "log_date"], keep="last")
    cross_dups = before - len(combined)
    if cross_dups > 0:
        aggregate.duplicates_removed += cross_dups
        aggregate.rows_cleaned = len(combined)
    combined.reset_index(drop=True, inplace=True)
    return combined, aggregate


def process_records_naive(
    input_path: str | Path,
    config: PipelineConfig | None = None,
) -> list[dict[str, object]]:
    """Baseline unoptimized row-by-row Python loop for benchmark comparison."""
    cfg = config or PipelineConfig()
    allowed = set(cfg.allowed_states)
    seen: dict[tuple[str, str], dict[str, object]] = {}

    with open(input_path, mode="r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            student_id = (row.get("student_id") or "").strip()
            state = (row.get("state") or "").strip().title()
            log_date = (row.get("log_date") or "").strip()
            if not student_id or state not in allowed or not log_date:
                continue

            try:
                attendance = float(row.get("attendance_pct") or 0.0)
            except ValueError:
                attendance = 0.0
            attendance = max(cfg.min_attendance_pct, min(cfg.max_attendance_pct, attendance))

            try:
                score = float(row.get("assessment_score") or 0.0)
            except ValueError:
                score = 0.0
            score = max(cfg.min_score, min(cfg.max_score, score))

            try:
                resources = max(0.0, float(row.get("resources_allocated") or 0.0))
            except ValueError:
                resources = 0.0

            risk_score = 0.6 * (100.0 - attendance) + 0.4 * (100.0 - score)
            dropout_flag = int(
                attendance < cfg.dropout_attendance_threshold
                or score < cfg.dropout_score_threshold
            )
            seen[(student_id, log_date)] = {
                "student_id": student_id,
                "center_id": (row.get("center_id") or "").strip(),
                "state": state,
                "log_date": log_date,
                "attendance_pct": attendance,
                "assessment_score": score,
                "resources_allocated": resources,
                "risk_score": risk_score,
                "dropout_risk_flag": dropout_flag,
            }

    return list(seen.values())


def generate_sample_csv(
    output_path: str | Path,
    num_rows: int = 10_000,
    seed: int = 42,
    dirty_ratio: float = 0.05,
) -> Path:
    """Generate a realistic synthetic CSV log dataset with controlled anomalies."""
    if num_rows < 0:
        raise ValueError("num_rows must be non-negative")

    rng = np.random.default_rng(seed)
    dst = Path(output_path)
    dst.parent.mkdir(parents=True, exist_ok=True)

    states = np.array(SUPPORTED_STATES)
    base_date = np.datetime64("2026-01-01")

    student_nums = rng.integers(1, max(2, num_rows // 3), size=num_rows)
    center_nums = rng.integers(1, 50, size=num_rows)
    state_vals = rng.choice(states, size=num_rows)
    day_offsets = rng.integers(0, 180, size=num_rows)
    dates = (base_date + day_offsets.astype("timedelta64[D]")).astype(str)

    attendance = np.round(rng.normal(76.0, 18.0, size=num_rows), 2)
    scores = np.round(rng.normal(64.0, 20.0, size=num_rows), 2)
    resources = np.round(rng.integers(1, 15, size=num_rows).astype(float), 1)

    df = pd.DataFrame(
        {
            "student_id": [f"STU-{n:06d}" for n in student_nums],
            "center_id": [f"CTR-{c:03d}" for c in center_nums],
            "state": state_vals,
            "log_date": dates,
            "attendance_pct": attendance.astype(object),
            "assessment_score": scores.astype(object),
            "resources_allocated": resources.astype(object),
        }
    )

    # Inject realistic anomalies (missing values, whitespace, out-of-range values)
    dirty_count = int(num_rows * dirty_ratio)
    if dirty_count > 0:
        dirty_idx = rng.choice(num_rows, size=dirty_count, replace=False)
        half = dirty_count // 2
        df.loc[dirty_idx[:half], "attendance_pct"] = ""
        df.loc[dirty_idx[half:], "assessment_score"] = "N/A"
        df.loc[dirty_idx[: max(1, half // 2)], "state"] = "  bihar "

    df.to_csv(dst, index=False)
    return dst
