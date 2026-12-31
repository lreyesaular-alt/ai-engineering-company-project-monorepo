"""Causal monthly sales forecasting for BrasaLand."""

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor


ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "raw" / "brasaland_sales.csv"

SEED = 42
CUTOFF = pd.Timestamp("2024-01-01")
HORIZON = 24
WARMUP = 12

COLUMNS = [
    "month",
    "revenue_usd",
    "covers_served",
    "avg_ticket_usd",
    "market",
]

FEATURES = [
    "month_sin",
    "month_cos",
    "lag_1",
    "lag_2",
    "lag_3",
    "lag_12",
    "rolling_mean_3",
    "rolling_mean_12",
]

MODEL_PARAMS = {
    "n_estimators": 300,
    "max_depth": 3,
    "min_samples_leaf": 5,
    "random_state": SEED,
    "n_jobs": -1,
}


def load_data(path=DATA_PATH):
    """Load and validate the official monthly dataset."""
    df = pd.read_csv(path)

    if list(df.columns) != COLUMNS:
        raise ValueError("Unexpected dataset columns")

    if len(df) != 120 or df.isna().any().any():
        raise ValueError("Invalid row count or missing values")

    df["month"] = pd.to_datetime(
        df["month"], format="%Y-%m-%d", errors="raise"
    )

    expected = pd.date_range(
        "2016-01-01", "2025-12-01", freq="MS"
    )

    if not pd.DatetimeIndex(df["month"]).equals(expected):
        raise ValueError("Invalid monthly calendar")

    numeric = COLUMNS[1:4]

    for col in numeric:
        df[col] = pd.to_numeric(df[col], errors="raise")

    if not np.isfinite(df[numeric]).all().all():
        raise ValueError("Non-finite numeric values")

    if not (df[numeric] > 0).all().all():
        raise ValueError("Non-positive numeric values")

    if not pd.api.types.is_integer_dtype(df["covers_served"]):
        raise ValueError("Covers must be integers")

    if not df["market"].eq("consolidated").all():
        raise ValueError("Unexpected market")

    return df


def chronological_split(df):
    """Reserve 2016-2023 for training and 2024-2025 for test."""
    train = df.loc[df["month"] < CUTOFF].copy()
    test = df.loc[df["month"] >= CUTOFF].copy()

    if len(train) != 96 or len(test) != 24:
        raise ValueError("Invalid temporal split")

    if train["month"].max() >= test["month"].min():
        raise ValueError("Overlapping train and test")

    return train.reset_index(drop=True), test.reset_index(drop=True)


def feature_row(date, history):
    """Build predictors using only previously available revenue."""
    if len(history) < WARMUP:
        raise ValueError("Insufficient historical observations")

    month = pd.Timestamp(date).month

    return [
        np.sin(2 * np.pi * month / 12),
        np.cos(2 * np.pi * month / 12),
        history[-1],
        history[-2],
        history[-3],
        history[-12],
        np.mean(history[-3:]),
        np.mean(history[-12:]),
    ]


def training_matrix(data):
    """Create causal features and year-over-year growth targets."""
    revenue = data["revenue_usd"].to_numpy(dtype=float)
    dates = data["month"].tolist()

    if len(data) <= WARMUP:
        raise ValueError("Insufficient training data")

    X = pd.DataFrame(
        [
            feature_row(dates[i], revenue[:i])
            for i in range(WARMUP, len(data))
        ],
        columns=FEATURES,
    )

    y = revenue[WARMUP:] / X["lag_12"].to_numpy() - 1

    return X, y


def fit_model(train):
    """Fit the selected Random Forest on historical growth.

    Random Forest was preferred to XGBoost because the small
    training sample (84 supervised rows) favors a restrained
    model with limited tuning complexity. Shallow trees and
    larger leaves help control overfitting.

    Feature importance and averaging across trees support
    stakeholder explainability. A compact nine-configuration
    search limits the tuning workload within the available
    project time. XGBoost was not benchmarked, so no claim
    of superior predictive accuracy is made.

    Tree-based splits do not require feature scaling.
    """
    X, y = training_matrix(train)

    model = RandomForestRegressor(**MODEL_PARAMS)
    model.fit(X, y)

    return model


def recursive_forecast(model, history_data, dates):
    """Forecast from a fixed origin without future actual revenue."""
    dates = pd.DatetimeIndex(dates)

    expected = pd.date_range(
        start=history_data["month"].iloc[-1]
        + pd.offsets.MonthBegin(1),
        periods=len(dates),
        freq="MS",
    )

    if not dates.equals(expected):
        raise ValueError("Forecast dates must follow history")

    history = history_data["revenue_usd"].tolist()
    predictions = []

    for date in dates:
        X = pd.DataFrame(
            [feature_row(date, history)],
            columns=FEATURES,
        )

        growth = float(model.predict(X)[0])
        prediction = history[-12] * (1 + growth)

        if not np.isfinite(prediction) or prediction <= 0:
            raise ValueError("Invalid revenue prediction")

        predictions.append(prediction)
        history.append(prediction)

    return np.array(predictions)


def seasonal_baseline(history_data, dates):
    """Repeat revenue from twelve months earlier recursively."""
    history = history_data["revenue_usd"].tolist()
    predictions = []

    for _ in dates:
        prediction = history[-12]
        predictions.append(prediction)
        history.append(prediction)

    return np.array(predictions)


def main():
    """Verify the training pipeline without evaluating the test."""
    df = load_data()
    train, test = chronological_split(df)
    X, y = training_matrix(train)

    print("BrasaLand Sales Forecast")
    print(f"Training months: {len(train)}")
    print(f"Reserved test months: {len(test)}")
    print(f"Training matrix: {X.shape}")
    print(f"Growth target: {y.shape}")
    print(f"Model parameters: {MODEL_PARAMS}")
    print("Training pipeline ready")
    print("Test evaluation not executed")


if __name__ == "__main__":
    main()
