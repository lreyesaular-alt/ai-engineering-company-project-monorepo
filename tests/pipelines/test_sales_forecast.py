"""Unit tests for the causal BrasaLand forecasting pipeline."""

import numpy as np
import pandas as pd
import pytest

from scripts.sales_forecast import (
    COLUMNS,
    FEATURES,
    load_data,
    chronological_split,
    feature_row,
    training_matrix,
    recursive_forecast,
    seasonal_baseline,
)


@pytest.fixture(scope="module")
def dataset():
    return load_data()


@pytest.fixture(scope="module")
def train_data(dataset):
    train, _ = chronological_split(dataset)
    return train


def test_load_data(dataset):
    assert dataset.shape == (120, 5)
    assert list(dataset.columns) == COLUMNS
    assert not dataset.isna().any().any()
    assert not dataset["month"].duplicated().any()
    assert dataset["month"].is_monotonic_increasing


def test_chronological_split(dataset):
    train, test = chronological_split(dataset)

    assert len(train) == 96
    assert len(test) == 24

    assert train["month"].min() == pd.Timestamp("2016-01-01")
    assert train["month"].max() == pd.Timestamp("2023-12-01")
    assert test["month"].min() == pd.Timestamp("2024-01-01")
    assert test["month"].max() == pd.Timestamp("2025-12-01")

    assert not train["month"].isin(test["month"]).any()
    assert train["month"].max() < test["month"].min()


def test_training_matrix(train_data):
    X, y = training_matrix(train_data)

    assert X.shape == (84, 8)
    assert y.shape == (84,)
    assert list(X.columns) == FEATURES
    assert np.isfinite(X).all().all()
    assert np.isfinite(y).all()

    assert "revenue_usd" not in X.columns
    assert "covers_served" not in X.columns
    assert "avg_ticket_usd" not in X.columns

    expected = (
        train_data["revenue_usd"].to_numpy()[12:]
        / X["lag_12"].to_numpy()
        - 1
    )

    np.testing.assert_allclose(y, expected)


def test_feature_causality(train_data):
    original_X, _ = training_matrix(train_data)

    for idx in range(12, len(train_data)):
        modified = train_data.copy()
        modified.loc[idx:, "revenue_usd"] *= 10

        modified_X, _ = training_matrix(modified)

        np.testing.assert_allclose(
            original_X.iloc[idx - 12].to_numpy(),
            modified_X.iloc[idx - 12].to_numpy(),
        )


def test_rolling_windows():
    history = np.arange(1, 13, dtype=float)

    row = dict(zip(
        FEATURES,
        feature_row(pd.Timestamp("2017-01-01"), history),
    ))

    assert row["lag_1"] == 12
    assert row["lag_2"] == 11
    assert row["lag_3"] == 10
    assert row["lag_12"] == 1
    assert row["rolling_mean_3"] == 11
    assert row["rolling_mean_12"] == 6.5


class ConstantGrowthModel:
    """Deterministic model used to test recursive forecasting."""

    def predict(self, X):
        return np.full(len(X), 0.05)


def test_recursive_forecast(train_data):
    dates = pd.date_range(
        "2024-01-01", periods=24, freq="MS"
    )

    predicted = recursive_forecast(
        ConstantGrowthModel(),
        train_data,
        dates,
    )

    previous_year = (
        train_data["revenue_usd"]
        .tail(12)
        .to_numpy()
    )

    assert predicted.shape == (24,)
    assert np.isfinite(predicted).all()
    assert (predicted > 0).all()

    np.testing.assert_allclose(
        predicted[:12],
        previous_year * 1.05,
    )

    np.testing.assert_allclose(
        predicted[12:],
        previous_year * 1.05 ** 2,
    )


def test_forecast_rejects_invalid_dates(train_data):
    dates = pd.date_range(
        "2024-02-01", periods=24, freq="MS"
    )

    with pytest.raises(ValueError, match="Forecast dates"):
        recursive_forecast(
            ConstantGrowthModel(),
            train_data,
            dates,
        )


def test_seasonal_baseline(train_data):
    dates = pd.date_range(
        "2024-01-01", periods=24, freq="MS"
    )

    predicted = seasonal_baseline(train_data, dates)

    previous_year = (
        train_data["revenue_usd"]
        .tail(12)
        .to_numpy()
    )

    np.testing.assert_allclose(
        predicted,
        np.tile(previous_year, 2),
    )
