import numpy as np
import pandas as pd
import pytest

from ml_service.generate_dataset import generate_student_data
from ml_service.train_model import prepare_data, train_model


@pytest.fixture(scope="module")
def training_result():
    """Train the model once for multiple tests."""
    data = generate_student_data(n_samples=100)
    return train_model(data)


def test_prepare_data():
    """Verify feature and target separation."""
    data = generate_student_data(n_samples=100)
    X, y = prepare_data(data)

    assert X.shape == (100, 3)
    assert y.shape == (100,)
    assert set(y.unique()) == {0, 1}


def test_cross_validation(training_result):
    """Verify stratified cross-validation results."""
    _, report = training_result
    metrics = report["metrics"]

    assert metrics["n_splits"] == 5
    assert len(metrics["accuracy_per_fold"]) == 5
    assert len(metrics["f1_per_fold"]) == 5


def test_evaluation_metrics(training_result):
    """Verify accuracy and F1-score ranges."""
    _, report = training_result
    metrics = report["metrics"]

    assert 0 <= metrics["accuracy_mean"] <= 1
    assert 0 <= metrics["f1_mean"] <= 1


def test_feature_importance(training_result):
    """Verify feature importance extraction."""
    _, report = training_result
    importance = report["feature_importance"]

    assert len(importance) == 5

    scores = [item["importance"] for item in importance]

    assert all(score >= 0 for score in scores)
    assert np.isclose(sum(scores), 1.0)


def test_model_prediction(training_result):
    """Verify prediction on a new student record."""
    model, _ = training_result

    student = pd.DataFrame(
        {"attendance_rate": [65], "test_score": [55], "state": ["Tamil Nadu"]}
    )

    prediction = model.predict(student)
    probability = model.predict_proba(student)

    assert prediction.shape == (1,)
    assert prediction[0] in [0, 1]
    assert probability.shape == (1, 2)
    assert np.isclose(probability.sum(), 1.0)


def test_empty_dataset():
    """Verify empty dataset handling."""
    with pytest.raises(ValueError, match="empty"):
        prepare_data(pd.DataFrame())


def test_single_class():
    """Verify single-class dataset handling."""
    data = generate_student_data(n_samples=100)
    data["dropout_risk"] = 0

    with pytest.raises(ValueError, match="Both target classes"):
        prepare_data(data)


def test_insufficient_samples():
    """Verify insufficient minority class handling."""
    data = generate_student_data(n_samples=10)
    data["dropout_risk"] = 0
    data.loc[0, "dropout_risk"] = 1

    with pytest.raises(ValueError, match="at least two samples"):
        prepare_data(data)


def test_missing_columns():
    """Verify missing feature handling."""
    data = generate_student_data(n_samples=100)
    data = data.drop(columns=["attendance_rate"])

    with pytest.raises(ValueError, match="Missing required columns"):
        prepare_data(data)


def test_invalid_target():
    """Verify invalid target handling."""
    data = generate_student_data(n_samples=100)
    data.loc[0, "dropout_risk"] = 2

    with pytest.raises(ValueError, match="only 0 and 1"):
        prepare_data(data)
