"""Temporal regression evaluation tests for BrasaLand."""

import numpy as np
import pandas as pd
import pytest

from scripts.sales_forecast import (
    CUTOFF,
    WARMUP,
    load_data,
    chronological_split,
    training_matrix,
    recursive_forecast,
)

from scripts.evaluate_regression_model import (
    temporal_folds,
    one_step_predictions,
    evaluate_window,
    error_metrics,
    LEARNING_SIZES,
)


@pytest.fixture(scope="module")
def train():
    historical, _ = chronological_split(load_data())
    return historical


class LagSensitiveModel:
    """Deterministic model sensitive to historical features."""

    def predict(self, X):
        return (
            0.02
            + 0.01 * (
                X["lag_1"].to_numpy()
                / X["lag_12"].to_numpy()
            )
            + 0.01 * (
                X["rolling_mean_3"].to_numpy()
                / X["rolling_mean_12"].to_numpy()
            )
        )


def test_five_chronological_folds(train):
    folds = list(temporal_folds(train))

    assert len(folds) == 5

    previous_validation_end = -1

    for tr_idx, val_idx in folds:
        assert np.all(np.diff(tr_idx) == 1)
        assert np.all(np.diff(val_idx) == 1)

        assert tr_idx.max() < val_idx.min()
        assert val_idx.min() > previous_validation_end

        assert np.intersect1d(tr_idx, val_idx).size == 0

        assert (
            train.iloc[tr_idx]["month"].max()
            < train.iloc[val_idx]["month"].min()
        )

        previous_validation_end = val_idx.max()


def test_expanding_training_and_reserved_test(train):
    folds = list(temporal_folds(train))

    assert [len(tr) for tr, _ in folds] == [
        36, 48, 60, 72, 84
    ]

    for tr_idx, val_idx in folds:
        assert len(val_idx) == 12

        np.testing.assert_array_equal(
            tr_idx, np.arange(len(tr_idx))
        )

        assert train.iloc[val_idx]["month"].max() < CUTOFF

    all_validation = np.concatenate(
        [val for _, val in folds]
    )

    np.testing.assert_array_equal(
        all_validation, np.arange(36, 96)
    )


def test_shuffled_calendar_rejected(train):
    shuffled = train.sample(
        frac=1, random_state=42
    ).reset_index(drop=True)

    with pytest.raises(ValueError, match="calendar"):
        list(temporal_folds(shuffled))


def test_training_features_ignore_validation_revenue(train):
    for tr_idx, val_idx in temporal_folds(train):
        original_X, original_y = training_matrix(
            train.iloc[tr_idx]
        )

        modified = train.copy()

        modified.loc[
            val_idx, "revenue_usd"
        ] *= 10

        changed_X, changed_y = training_matrix(
            modified.iloc[tr_idx]
        )

        np.testing.assert_allclose(
            original_X, changed_X
        )

        np.testing.assert_allclose(
            original_y, changed_y
        )


def test_recursive_forecast_ignores_validation_actuals(train):
    model = LagSensitiveModel()

    for tr_idx, val_idx in temporal_folds(train):
        history = train.iloc[tr_idx].reset_index(drop=True)
        validation = train.iloc[val_idx].copy()

        expected = recursive_forecast(
            model, history, validation["month"]
        )

        validation["revenue_usd"] *= 10

        actual = recursive_forecast(
            model, history, validation["month"]
        )

        np.testing.assert_allclose(expected, actual)


def test_one_step_features_are_causal(train):
    model = LagSensitiveModel()

    for tr_idx, val_idx in temporal_folds(train):
        history = train.iloc[tr_idx].reset_index(drop=True)
        validation = train.iloc[val_idx].reset_index(drop=True)

        original = one_step_predictions(
            model, history, validation
        )

        for idx in range(len(validation)):
            modified = validation.copy()

            modified.loc[
                idx:, "revenue_usd"
            ] *= 10

            changed = one_step_predictions(
                model, history, modified
            )

            np.testing.assert_allclose(
                original[:idx + 1],
                changed[:idx + 1],
            )


def test_learning_windows_remain_historical(train):
    for tr_idx, val_idx in temporal_folds(train):
        available = train.iloc[tr_idx]
        validation = train.iloc[val_idx]

        for size in LEARNING_SIZES:
            window = available.tail(size)

            assert len(window) == size
            assert len(window) > WARMUP

            assert (
                window["month"].max()
                < validation["month"].min()
            )

            X, y = training_matrix(window)

            assert len(X) == len(y) == size - WARMUP


def test_metrics_and_leakage_guard(train):
    result = error_metrics(
        [100, 200], [90, 220], "example"
    )

    assert result["example_mae"] == pytest.approx(15)
    assert result["example_rmse"] == pytest.approx(
        np.sqrt(250)
    )

    with pytest.raises(ValueError, match="Temporal leakage"):
        evaluate_window(
            train.iloc[:36],
            train.iloc[35:47],
        )

    future = train.iloc[-12:].copy()

    future["month"] = pd.date_range(
        CUTOFF, periods=12, freq="MS"
    )

    with pytest.raises(ValueError, match="Reserved test"):
        evaluate_window(train, future)
