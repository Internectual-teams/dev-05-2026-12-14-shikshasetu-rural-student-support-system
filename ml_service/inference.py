import logging
import math
import pickle
from pathlib import Path
from typing import Any

import joblib
import pandas as pd

logger = logging.getLogger(__name__)

MODEL_PATH = Path(__file__).resolve().parent / "models" / "dropout_model.joblib"


def validate_record(record: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize incoming student attributes."""

    if not isinstance(record, dict):
        raise TypeError("Student record must be a dictionary.")

    required_fields = ["attendance_rate", "test_score", "state"]

    missing_fields = [field for field in required_fields if field not in record]

    if missing_fields:
        raise ValueError(f"Missing required fields: {missing_fields}")

    validated = {}

    for field in ["attendance_rate", "test_score"]:
        try:
            if isinstance(record[field], bool):
                raise TypeError("Boolean values are not allowed.")

            value = float(record[field])

        except (ValueError, TypeError, OverflowError) as error:
            raise ValueError(f"{field} must be numeric.") from error

        if not math.isfinite(value) or not 0 <= value <= 100:
            raise ValueError(f"{field} must be between 0 and 100.")

        validated[field] = value

    state = record["state"]

    if not isinstance(state, str) or not state.strip():
        raise ValueError("State must be a non-empty string.")

    validated["state"] = state.strip()

    return validated


def load_model() -> Any:
    """Load the trained model artifact."""

    try:
        model = joblib.load(MODEL_PATH)

        if not callable(getattr(model, "predict_proba", None)):
            raise TypeError("Invalid model artifact.")

        return model

    except (
        OSError,
        ValueError,
        TypeError,
        EOFError,
        pickle.UnpicklingError,
        ImportError,
        AttributeError,
        KeyError,
        IndexError,
    ) as error:
        logger.warning("Model loading failed: %s", error)
        return None


def mock_predict(record: dict[str, Any]) -> float:
    """Calculate fallback risk using predefined rules."""

    attendance = record["attendance_rate"]
    test_score = record["test_score"]

    risk = 0.6 * (1 - attendance / 100) + 0.4 * (1 - test_score / 100)

    return float(max(0.0, min(1.0, risk)))


def generate_recommendation(risk_score: float) -> str:
    """Generate an actionable recommendation."""

    if risk_score >= 0.70:
        return (
            "High risk: Arrange teacher intervention, "
            "contact parents and provide academic support."
        )

    if risk_score >= 0.35:
        return (
            "Medium risk: Monitor attendance and provide additional learning support."
        )

    return "Low risk: Continue regular monitoring and encourage academic progress."


def predict_dropout(record: dict[str, Any]) -> dict[str, Any]:
    """Predict student dropout risk with mock fallback."""

    validated = validate_record(record)

    model = load_model()

    if model is None:
        risk_score = mock_predict(validated)

    else:
        try:
            features = pd.DataFrame([validated])

            class_index = list(model.classes_).index(1)

            risk_score = float(model.predict_proba(features)[0][class_index])

            if not math.isfinite(risk_score):
                raise ValueError("Invalid prediction score.")

            if not 0 <= risk_score <= 1:
                raise ValueError("Prediction is outside valid range.")

        except (
            ValueError,
            TypeError,
            AttributeError,
            RuntimeError,
            IndexError,
            KeyError,
        ) as error:
            logger.warning("Model inference failed: %s", error)
            risk_score = mock_predict(validated)

    risk_score = round(risk_score, 4)

    return {
        "risk_score": risk_score,
        "recommendation": generate_recommendation(risk_score),
    }

