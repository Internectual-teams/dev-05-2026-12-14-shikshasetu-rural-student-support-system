from pathlib import Path

import numpy as np
import pandas as pd

DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "student_raw.csv"


def generate_student_data(n_samples=600, random_state=42):
    """Generate synthetic student dropout risk records."""
    rng = np.random.default_rng(random_state)

    attendance = rng.integers(30, 101, size=n_samples)
    test_scores = rng.integers(20, 101, size=n_samples)

    states = rng.choice(["Tamil Nadu", "Kerala", "Karnataka"], size=n_samples)

    # Calculate synthetic dropout probability.
    risk = 0.6 * (1 - attendance / 100) + 0.4 * (1 - test_scores / 100)

    # Add randomness to avoid perfectly predictable labels.
    risk = np.clip(risk + rng.normal(0, 0.1, n_samples), 0, 1)

    dropout_risk = rng.binomial(1, risk)

    return pd.DataFrame(
        {
            "student_id": [f"S{i:04d}" for i in range(1, n_samples + 1)],
            "attendance_rate": attendance,
            "test_score": test_scores,
            "state": states,
            "dropout_risk": dropout_risk,
        }
    )


def main():
    """Generate and save the student dataset."""
    if DATA_PATH.exists():
        print("Dataset already exists. Skipping generation.")
        return

    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)

    data = generate_student_data()
    data.to_csv(DATA_PATH, index=False)

    print(f"Dataset saved to: {DATA_PATH}")
    print(f"Dataset shape: {data.shape}")

    print("\nSample records:")
    print(data.head())

    print("\nClass distribution:")
    print(data["dropout_risk"].value_counts())

    print("\nMissing values:")
    print(data.isnull().sum())


if __name__ == "__main__":
    main()
