"""Temporal regression evaluation for BrasaLand."""

from hashlib import sha256

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from sklearn.model_selection import TimeSeriesSplit
from sklearn.metrics import (
    mean_absolute_error,
    root_mean_squared_error,
)

from scripts.sales_forecast import (
    ROOT,
    DATA_PATH,
    CUTOFF,
    WARMUP,
    load_data,
    chronological_split,
    training_matrix,
    fit_model,
    recursive_forecast,
    seasonal_baseline,
)

OUTPUT = ROOT / "data" / "eval"

DATA_SHA256 = (
    "a3e082d2a7161ef03b97c681e80083d952"
    "c6fc2629b54bfe994f144660fa130d"
)

N_SPLITS = 5
VALIDATION_SIZE = 12
LEARNING_SIZES = (24, 27, 30, 33, 36)

OUTPUT_FILES = (
    "cv_metrics.csv",
    "cv_summary.csv",
    "learning_curve_metrics.csv",
    "learning_curve_summary.csv",
    "learning_curve.png",
)


def temporal_folds(train):
    """Return expanding chronological folds, without shuffling."""
    dates = pd.DatetimeIndex(train["month"])

    expected = pd.date_range(
        "2016-01-01", periods=96, freq="MS"
    )

    if not dates.equals(expected):
        raise ValueError("Invalid training calendar")

    splitter = TimeSeriesSplit(
        n_splits=N_SPLITS,
        test_size=VALIDATION_SIZE,
    )

    previous_end = -1

    for tr_idx, val_idx in splitter.split(train):
        if tr_idx.max() >= val_idx.min():
            raise ValueError("Training-validation overlap")

        if val_idx.min() <= previous_end:
            raise ValueError("Invalid validation order")

        if dates[val_idx].max() >= CUTOFF:
            raise ValueError("Reserved test contamination")

        previous_end = val_idx.max()

        yield tr_idx, val_idx


def error_metrics(actual, predicted, prefix):
    """Calculate revenue errors in USD."""
    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)

    if actual.shape != predicted.shape:
        raise ValueError("Incompatible prediction shape")

    if not np.isfinite(predicted).all():
        raise ValueError("Non-finite predictions")

    return {
        f"{prefix}_mae": mean_absolute_error(
            actual, predicted
        ),
        f"{prefix}_rmse": root_mean_squared_error(
            actual, predicted
        ),
    }


def fitted_predictions(model, data):
    """Reconstruct fitted revenue from predicted annual growth."""
    X, _ = training_matrix(data)

    return X["lag_12"].to_numpy() * (
        1 + model.predict(X)
    )


def one_step_predictions(model, train, validation):
    """Diagnostic using actual revenue available before each month."""
    combined = pd.concat(
        [train, validation], ignore_index=True
    )

    X, _ = training_matrix(combined)

    X_val = X.iloc[-len(validation):]

    return X_val["lag_12"].to_numpy() * (
        1 + model.predict(X_val)
    )


def evaluate_window(train, validation, diagnostics=False):
    """Fit exclusively on historical training observations."""
    if train["month"].max() >= validation["month"].min():
        raise ValueError("Temporal leakage")

    if validation["month"].max() >= CUTOFF:
        raise ValueError("Reserved test contamination")

    model = fit_model(train)

    train_actual = train["revenue_usd"].to_numpy()[WARMUP:]
    val_actual = validation["revenue_usd"].to_numpy()

    train_pred = fitted_predictions(model, train)

    val_pred = recursive_forecast(
        model, train, validation["month"]
    )

    row = {
        "train_months": len(train),
        "supervised_rows": len(train) - WARMUP,
        "train_start": train["month"].min(),
        "train_end": train["month"].max(),
        "validation_start": validation["month"].min(),
        "validation_end": validation["month"].max(),
        **error_metrics(train_actual, train_pred, "train"),
        **error_metrics(val_actual, val_pred, "val"),
    }

    if diagnostics:
        baseline = seasonal_baseline(
            train, validation["month"]
        )

        one_step = one_step_predictions(
            model, train, validation
        )

        row.update(
            error_metrics(val_actual, baseline, "baseline")
        )

        row.update(
            error_metrics(val_actual, one_step, "one_step")
        )

        residuals = val_pred - val_actual

        row["val_bias"] = float(residuals.mean())
        row["overestimate_count"] = int(
            (residuals > 0).sum()
        )
        row["underestimate_count"] = int(
            (residuals < 0).sum()
        )

        row["overestimate_mae_component"] = float(
            np.maximum(residuals, 0).mean()
        )

        row["underestimate_mae_component"] = float(
            np.maximum(-residuals, 0).mean()
        )

    return row


def cross_validate(train):
    """Evaluate the frozen model on five expanding folds."""
    rows = []

    for fold, (tr_idx, val_idx) in enumerate(
        temporal_folds(train), start=1
    ):
        tr = train.iloc[tr_idx].reset_index(drop=True)
        val = train.iloc[val_idx].reset_index(drop=True)

        row = evaluate_window(tr, val, diagnostics=True)
        rows.append({"fold": fold, **row})

        print(f"OK | Cross-validation fold {fold}")

    return pd.DataFrame(rows)


def learning_curve(train):
    """Compare nested historical windows at fixed validation origins."""
    rows = []

    for fold, (tr_idx, val_idx) in enumerate(
        temporal_folds(train), start=1
    ):
        available = train.iloc[tr_idx]
        val = train.iloc[val_idx].reset_index(drop=True)

        for size in LEARNING_SIZES:
            tr = available.tail(size).reset_index(drop=True)

            if len(tr) != size:
                raise ValueError("Insufficient training history")

            row = evaluate_window(tr, val)
            rows.append({"fold": fold, **row})

        print(f"OK | Learning curve fold {fold}")

    return pd.DataFrame(rows)


def plot_learning_curve(summary, path):
    """Plot mean errors and one sample standard deviation."""
    fig, axes = plt.subplots(
        1, 2, figsize=(12, 5), sharex=True
    )

    x = summary["train_months"].to_numpy()

    for ax, metric in zip(axes, ("mae", "rmse")):
        for prefix, label, color in (
            ("train", "Training (in-sample)", "#2563eb"),
            ("val", "Validation (recursive)", "#ea580c"),
        ):
            mean = summary[
                f"{prefix}_{metric}_mean"
            ].to_numpy()

            std = summary[
                f"{prefix}_{metric}_std"
            ].to_numpy()

            ax.plot(
                x, mean, marker="o",
                label=label, color=color
            )

            ax.fill_between(
                x, np.maximum(mean - std, 0),
                mean + std, alpha=0.15, color=color
            )

        ax.set_title(metric.upper())
        ax.set_xlabel("Historical training months")
        ax.set_ylabel("Error (USD)")
        ax.set_xticks(x)
        ax.grid(alpha=0.25)
        ax.legend()

    fig.suptitle(
        "BrasaLand | Temporal learning curves\n"
        "Five validation origins, mean +/- sample SD"
    )

    fig.tight_layout()

    with path.open("xb") as output:
        fig.savefig(output, format="png", dpi=180)

    plt.close(fig)


def main():
    if sha256(DATA_PATH.read_bytes()).hexdigest() != DATA_SHA256:
        raise ValueError("Official dataset checksum mismatch")

    for name in OUTPUT_FILES:
        if (OUTPUT / name).exists():
            raise FileExistsError(OUTPUT / name)

    train, _ = chronological_split(load_data())

    cv = cross_validate(train)
    curves = learning_curve(train)

    assert len(cv) == N_SPLITS
    assert len(curves) == N_SPLITS * len(LEARNING_SIZES)

    assert curves.groupby("train_months").size().eq(
        N_SPLITS
    ).all()

    cv_columns = [
        "train_mae", "train_rmse",
        "val_mae", "val_rmse",
        "baseline_mae", "baseline_rmse",
        "one_step_mae", "one_step_rmse",
        "val_bias",
        "overestimate_mae_component",
        "underestimate_mae_component",
    ]

    curve_columns = [
        "train_mae", "train_rmse",
        "val_mae", "val_rmse",
    ]

    cv_summary = cv[cv_columns].agg(
        ["mean", "std"]
    ).T.rename_axis("metric").reset_index()

    curve_summary = curves.groupby(
        "train_months"
    )[curve_columns].agg(["mean", "std"])

    curve_summary.columns = [
        f"{metric}_{stat}"
        for metric, stat in curve_summary.columns
    ]

    curve_summary = curve_summary.reset_index()

    OUTPUT.mkdir(parents=True, exist_ok=True)

    for frame, name in (
        (cv, "cv_metrics.csv"),
        (cv_summary, "cv_summary.csv"),
        (curves, "learning_curve_metrics.csv"),
        (curve_summary, "learning_curve_summary.csv"),
    ):
        frame.to_csv(
            OUTPUT / name, index=False, mode="x"
        )

    plot_learning_curve(
        curve_summary, OUTPUT / "learning_curve.png"
    )

    print("\n=== CROSS-VALIDATION SUMMARY ===")
    print(cv_summary.round(2).to_string(index=False))

    print("\n=== LEARNING CURVE SUMMARY ===")
    print(curve_summary.round(2).to_string(index=False))

    print("\nOK | 30 model fits")
    print("OK | Original model unchanged")
    print("OK | Reserved test excluded")
    print("OK | Evaluation artifacts generated")


if __name__ == "__main__":
    main()
