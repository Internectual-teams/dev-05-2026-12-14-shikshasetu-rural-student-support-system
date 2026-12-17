import json
import logging
from pathlib import Path

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import StratifiedKFold, cross_validate
from sklearn.pipeline import Pipeline

from ml_service.preprocessing import build_preprocessor
from ml_service.sample_data import load_student_data

BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "models" / "dropout_model.joblib"
REPORT_PATH = BASE_DIR / "reports" / "training_summary.json"

FEATURES = ["attendance_rate", "test_score", "state"]
TARGET = "dropout_risk"

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

logger = logging.getLogger(__name__)


def prepare_data(data):
    """Validate and separate features and target."""

    if data.empty:
        raise ValueError("Student dataset is empty.")

    required_columns = FEATURES + [TARGET]

    missing_columns = [
        column for column in required_columns if column not in data.columns
    ]

    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    X = data[FEATURES]
    y = pd.to_numeric(data[TARGET], errors="coerce")

    if y.isna().any() or not y.isin([0, 1]).all():
        raise ValueError("Target must contain only 0 and 1.")

    y = y.astype(int)

    if y.nunique() < 2:
        raise ValueError("Both target classes are required.")

    if y.value_counts().min() < 2:
        raise ValueError("Each class must contain at least two samples.")

    return X, y


def build_model():
    """Build preprocessing and classification pipeline."""

    return Pipeline(
        [
            ("preprocessor", build_preprocessor()),
            (
                "classifier",
                RandomForestClassifier(
                    n_estimators=100,
                    max_depth=6,
                    class_weight="balanced",
                    random_state=42,
                ),
            ),
        ]
    )


def evaluate_model(model, X, y):
    """Evaluate model using stratified cross-validation."""

    n_splits = min(5, int(y.value_counts().min()))

    if n_splits < 2:
        raise ValueError("Insufficient samples for cross-validation.")

    cv = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=42)

    scores = cross_validate(
        model, X, y, cv=cv, scoring=["accuracy", "f1"], error_score="raise"
    )

    metrics = {
        "n_splits": n_splits,
        "accuracy_mean": float(scores["test_accuracy"].mean()),
        "accuracy_std": float(scores["test_accuracy"].std()),
        "f1_mean": float(scores["test_f1"].mean()),
        "f1_std": float(scores["test_f1"].std()),
        "accuracy_per_fold": scores["test_accuracy"].tolist(),
        "f1_per_fold": scores["test_f1"].tolist(),
    }

    logger.info("Cross-validation folds: %d", n_splits)
    logger.info("Mean accuracy: %.4f", metrics["accuracy_mean"])
    logger.info("Mean F1-score: %.4f", metrics["f1_mean"])

    return metrics


def extract_feature_importance(model):
    """Extract and rank feature importance scores."""

    preprocessor = model.named_steps["preprocessor"]
    classifier = model.named_steps["classifier"]

    feature_names = preprocessor.get_feature_names_out()
    importance_scores = classifier.feature_importances_

    importance = [
        {"feature": str(name), "importance": float(score)}
        for name, score in zip(feature_names, importance_scores)
    ]

    return sorted(importance, key=lambda item: item["importance"], reverse=True)


def train_model(data):
    """Train, evaluate and summarize the classifier."""

    X, y = prepare_data(data)

    model = build_model()

    metrics = evaluate_model(model, X, y)

    # Train the final model using the complete dataset.
    model.fit(X, y)

    importance = extract_feature_importance(model)

    report = {
        "model": "RandomForestClassifier",
        "total_samples": len(data),
        "class_distribution": {
            str(label): int(count) for label, count in y.value_counts().items()
        },
        "metrics": metrics,
        "feature_importance": importance,
    }

    return model, report


def save_outputs(model, report):
    """Save the trained model and summary report."""

    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)

    joblib.dump(model, MODEL_PATH)

    with REPORT_PATH.open("w", encoding="utf-8") as file:
        json.dump(report, file, indent=4)

    logger.info("Model saved: %s", MODEL_PATH)
    logger.info("Report saved: %s", REPORT_PATH)


def main():
    """Run the complete model training workflow."""

    try:
        data = load_student_data()

        model, report = train_model(data)

        save_outputs(model, report)

        print("\nFeature importance:")

        for item in report["feature_importance"]:
            print(f"{item['feature']}: {item['importance']:.4f}")

        return 0

    except (ValueError, TypeError, OSError) as error:
        logger.error("Training failed: %s", error)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
