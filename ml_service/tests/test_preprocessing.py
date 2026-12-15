import numpy as np
import pandas as pd

from ml_service.preprocessing import build_preprocessor
from ml_service.sample_data import create_sample_data


def test_output_shape():
    """Verify the transformed output shape."""
    data = create_sample_data()
    preprocessor = build_preprocessor()
    result = preprocessor.fit_transform(data)

    assert isinstance(result, np.ndarray)
    assert result.shape == (6, 5)


def test_numerical_scaling():
    """Verify numerical scaling."""
    data = create_sample_data()
    preprocessor = build_preprocessor()
    result = preprocessor.fit_transform(data)

    numerical_data = result[:, :2]

    assert np.allclose(numerical_data.mean(axis=0), 0)
    assert np.allclose(numerical_data.std(axis=0), 1)


def test_categorical_encoding():
    """Verify one-hot encoding."""
    data = create_sample_data()
    preprocessor = build_preprocessor()
    result = preprocessor.fit_transform(data)

    categorical_data = result[:, 2:]

    assert np.isin(categorical_data, [0, 1]).all()
    assert np.allclose(categorical_data.sum(axis=1), 1)


def test_unknown_state():
    """Verify handling of unseen categories."""
    preprocessor = build_preprocessor()
    preprocessor.fit(create_sample_data())

    new_data = pd.DataFrame(
        {"attendance_rate": [75], "test_score": [65], "state": ["Andhra Pradesh"]}
    )

    result = preprocessor.transform(new_data)

    assert result.shape == (1, 5)
    assert np.allclose(result[:, 2:], 0)


def test_missing_values():
    """Verify missing-value handling."""
    data = create_sample_data()

    data.loc[0, "attendance_rate"] = np.nan
    data.loc[1, "test_score"] = np.nan
    data.loc[2, "state"] = np.nan

    preprocessor = build_preprocessor()
    result = preprocessor.fit_transform(data)

    assert np.isfinite(result).all()
