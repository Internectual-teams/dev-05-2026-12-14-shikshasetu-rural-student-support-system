from pathlib import Path

import pandas as pd

DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "student_raw.csv"


def create_sample_data():
    """Create synthetic student records."""
    return pd.DataFrame(
        {
            "student_id": ["S001", "S002", "S003", "S004", "S005", "S006"],
            "attendance_rate": [95, 45, 80, 60, 90, 35],
            "test_score": [88, 40, 75, 55, 92, 30],
            "state": [
                "Tamil Nadu",
                "Kerala",
                "Karnataka",
                "Tamil Nadu",
                "Kerala",
                "Karnataka",
            ],
            "dropout_risk": [0, 1, 0, 1, 0, 1],
        }
    )


def load_student_data(path=DATA_PATH):
    """Load shared data or use synthetic sample data."""
    path = Path(path)

    if path.exists():
        return pd.read_csv(path)

    print("Shared dataset not found. Using sample data.")
    return create_sample_data()
