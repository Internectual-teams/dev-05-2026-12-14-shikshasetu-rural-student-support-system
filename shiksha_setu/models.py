"""Domain models and configuration for the ShikshaSetu data pipeline."""

from dataclasses import dataclass, field


SUPPORTED_STATES: tuple[str, ...] = (
    "Bihar",
    "Jharkhand",
    "Odisha",
)

REQUIRED_COLUMNS: tuple[str, ...] = (
    "student_id",
    "center_id",
    "state",
    "log_date",
    "attendance_pct",
    "assessment_score",
    "resources_allocated",
)

OPTIMIZED_DTYPES: dict[str, str] = {
    "student_id": "string",
    "center_id": "string",
    "state": "category",
    "attendance_pct": "float32",
    "assessment_score": "float32",
    "resources_allocated": "float32",
}


@dataclass(frozen=True)
class PipelineConfig:
    """Configuration for CSV log cleaning and feature engineering."""

    chunk_size: int = 50_000
    min_attendance_pct: float = 0.0
    max_attendance_pct: float = 100.0
    min_score: float = 0.0
    max_score: float = 100.0
    dropout_attendance_threshold: float = 60.0
    dropout_score_threshold: float = 40.0
    allowed_states: tuple[str, ...] = field(default_factory=lambda: SUPPORTED_STATES)


@dataclass
class PipelineStats:
    """Execution metrics collected during a pipeline run."""

    rows_read: int = 0
    rows_cleaned: int = 0
    rows_dropped: int = 0
    duplicates_removed: int = 0
    missing_values_imputed: int = 0
    elapsed_seconds: float = 0.0
    peak_memory_mb: float = 0.0

    @property
    def throughput_rows_per_sec(self) -> float:
        """Return processed rows per second."""
        if self.elapsed_seconds <= 0.0:
            return 0.0
        return self.rows_read / self.elapsed_seconds
