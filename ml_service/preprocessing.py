from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from ml_service.sample_data import load_student_data

NUMERICAL_FEATURES = ["attendance_rate", "test_score"]
CATEGORICAL_FEATURES = ["state"]


def build_preprocessor():
    """Build the student feature preprocessing pipeline."""

    numerical_pipeline = Pipeline(
        [("imputer", SimpleImputer(strategy="median")), ("scaler", StandardScaler())]
    )

    categorical_pipeline = Pipeline(
        [
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("encoder", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ]
    )

    preprocessor = ColumnTransformer(
        [
            ("numerical", numerical_pipeline, NUMERICAL_FEATURES),
            ("categorical", categorical_pipeline, CATEGORICAL_FEATURES),
        ],
        remainder="drop",
    )

    return preprocessor


def main():
    """Demonstrate the preprocessing pipeline."""
    data = load_student_data()

    preprocessor = build_preprocessor()
    transformed_data = preprocessor.fit_transform(data)

    print("Original data:")
    print(data)

    print("\nTransformed data:")
    print(transformed_data)

    print("\nFeature names:")
    print(preprocessor.get_feature_names_out())

    print("\nOriginal shape:", data.shape)
    print("Transformed shape:", transformed_data.shape)


if __name__ == "__main__":
    main()
