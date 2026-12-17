from unittest.mock import Mock, patch

import numpy as np
import pytest

from ml_service.inference import (
    generate_recommendation,
    mock_predict,
    predict_dropout,
    validate_record,
)


@pytest.fixture
def student_record():
    return {
        "student_id": "S0001",
        "attendance_rate": 40,
        "test_score": 30,
        "state": "Tamil Nadu",
    }


def test_valid_record(student_record):
    result = validate_record(student_record)

    assert result["attendance_rate"] == 40
    assert result["test_score"] == 30
    assert result["state"] == "Tamil Nadu"


def test_model_prediction(student_record):
    model = Mock()
    model.classes_ = np.array([0, 1])
    model.predict_proba.return_value = np.array([[0.2, 0.8]])

    with patch("ml_service.inference.load_model", return_value=model):
        result = predict_dropout(student_record)

    assert result["risk_score"] == 0.8
    assert "High risk" in result["recommendation"]


def test_missing_model(student_record):
    with patch("ml_service.inference.joblib.load", side_effect=FileNotFoundError):
        result = predict_dropout(student_record)

    assert result["risk_score"] == 0.64
    assert "Medium risk" in result["recommendation"]


def test_corrupted_model(student_record):
    with patch(
        "ml_service.inference.joblib.load", side_effect=ValueError("Corrupted model")
    ):
        result = predict_dropout(student_record)

    assert result["risk_score"] == 0.64


def test_model_inference_failure(student_record):
    model = Mock()
    model.classes_ = np.array([0, 1])
    model.predict_proba.side_effect = RuntimeError("Prediction failed")

    with patch("ml_service.inference.load_model", return_value=model):
        result = predict_dropout(student_record)

    assert result["risk_score"] == 0.64


def test_missing_attributes():
    with pytest.raises(ValueError, match="Missing"):
        predict_dropout({"attendance_rate": 80})


def test_invalid_input_type():
    with pytest.raises(TypeError, match="dictionary"):
        predict_dropout([])


@pytest.mark.parametrize("value", [-10, 120, "invalid", None, float("nan"), True])
def test_invalid_attendance(student_record, value):
    student_record["attendance_rate"] = value

    with pytest.raises(ValueError):
        predict_dropout(student_record)


def test_invalid_test_score(student_record):
    student_record["test_score"] = 150

    with pytest.raises(ValueError):
        predict_dropout(student_record)


def test_empty_state(student_record):
    student_record["state"] = ""

    with pytest.raises(ValueError):
        predict_dropout(student_record)


def test_mock_prediction(student_record):
    assert mock_predict(student_record) == pytest.approx(0.64)


@pytest.mark.parametrize(
    "score, expected",
    [
        (0.0, "Low risk"),
        (0.34, "Low risk"),
        (0.35, "Medium risk"),
        (0.69, "Medium risk"),
        (0.70, "High risk"),
        (1.0, "High risk"),
    ],
)
def test_recommendation(score, expected):
    assert expected in generate_recommendation(score)
