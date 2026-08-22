from pathlib import Path

import joblib
import pandas as pd

from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


BASE_DIR = Path(__file__).resolve().parent

DATA_PATH = BASE_DIR / "training_data.csv"
MODEL_DIR = BASE_DIR / "models"
MODEL_PATH = MODEL_DIR / "recovery_model.joblib"


def main():
    print("Loading training data...")

    df = pd.read_csv(DATA_PATH)

    target = "recovery_success"

    features = [
        "amount",
        "attempt_count",
        "customer_success_rate",
        "customer_total_payments",
        "failure_classification",
        "payment_method",
    ]

    X = df[features]
    y = df[target]

    # ---------------------------------------------------------
    # Train / test split
    # ---------------------------------------------------------

    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=0.20,
        random_state=42,
        stratify=y,
    )

    # ---------------------------------------------------------
    # Feature types
    # ---------------------------------------------------------

    numerical_features = [
        "amount",
        "attempt_count",
        "customer_success_rate",
        "customer_total_payments",
    ]

    categorical_features = [
        "failure_classification",
        "payment_method",
    ]

    preprocessor = ColumnTransformer(
        transformers=[
            (
                "numerical",
                StandardScaler(),
                numerical_features,
            ),
            (
                "categorical",
                OneHotEncoder(
                    handle_unknown="ignore"
                ),
                categorical_features,
            ),
        ]
    )

    # ---------------------------------------------------------
    # Model
    # ---------------------------------------------------------

    model = LogisticRegression(
        max_iter=1000,
        random_state=42,
    )

    pipeline = Pipeline(
        steps=[
            (
                "preprocessor",
                preprocessor,
            ),
            (
                "model",
                model,
            ),
        ]
    )

    # ---------------------------------------------------------
    # Train
    # ---------------------------------------------------------

    print("Training ML model...")

    pipeline.fit(
        X_train,
        y_train,
    )

    # ---------------------------------------------------------
    # Evaluation
    # ---------------------------------------------------------

    predictions = pipeline.predict(
        X_test
    )

    probabilities = pipeline.predict_proba(
        X_test
    )[:, 1]

    accuracy = accuracy_score(
        y_test,
        predictions,
    )

    auc = roc_auc_score(
        y_test,
        probabilities,
    )

    print()
    print("MODEL EVALUATION")
    print("--------------------------------")
    print(
        f"Accuracy : {accuracy:.4f}"
    )
    print(
        f"ROC-AUC  : {auc:.4f}"
    )

    print()
    print(
        classification_report(
            y_test,
            predictions,
        )
    )

    # ---------------------------------------------------------
    # Save model
    # ---------------------------------------------------------

    MODEL_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    joblib.dump(
        pipeline,
        MODEL_PATH,
    )

    print(
        f"Model saved to: {MODEL_PATH}"
    )


if __name__ == "__main__":
    main()