"""Reproducible evaluation of the BrasaLand sales forecast."""

import hashlib
import json

import numpy as np
import pandas as pd

from sklearn.metrics import (
    mean_squared_error,
    mean_absolute_error,
    mean_absolute_percentage_error,
    r2_score,
)

from scripts.sales_forecast import (
    ROOT,
    DATA_PATH,
    FEATURES,
    MODEL_PARAMS,
    load_data,
    chronological_split,
    fit_model,
    recursive_forecast,
    seasonal_baseline,
)


OUTPUT = ROOT / "reports" / "sales_forecast"

EXPECTED_SHA256 = (
    "a3e082d2a7161ef03b97c681e80083d952"
    "c6fc2629b54bfe994f144660fa130d"
)


def regression_metrics(actual, predicted):
    """Calculate regression errors in original revenue units."""
    mse = mean_squared_error(actual, predicted)

    return {
        "mse_usd2": float(mse),
        "rmse_usd": float(np.sqrt(mse)),
        "mae_usd": float(mean_absolute_error(actual, predicted)),
        "mape_pct": float(
            mean_absolute_percentage_error(actual, predicted) * 100
        ),
        "r2": float(r2_score(actual, predicted)),
        "bias_usd": float(np.mean(predicted - actual)),
    }


def population_stability_index(reference, current, bins=5):
    """Measure revenue distribution shift using train quantiles."""
    edges = np.unique(
        np.quantile(reference, np.linspace(0, 1, bins + 1))
    )

    if len(edges) < 3:
        raise ValueError("Insufficient distinct PSI quantiles")

    edges[0] = -np.inf
    edges[-1] = np.inf

    ref_counts = np.histogram(reference, bins=edges)[0]
    cur_counts = np.histogram(current, bins=edges)[0]

    alpha = 0.5
    k = len(ref_counts)

    ref_pct = (
        (ref_counts + alpha)
        / (len(reference) + alpha * k)
    )

    cur_pct = (
        (cur_counts + alpha)
        / (len(current) + alpha * k)
    )

    contributions = (
        (cur_pct - ref_pct)
        * np.log(cur_pct / ref_pct)
    )

    details = pd.DataFrame({
        "lower_usd": edges[:-1],
        "upper_usd": edges[1:],
        "train_count": ref_counts,
        "test_count": cur_counts,
        "train_pct": ref_pct * 100,
        "test_pct": cur_pct * 100,
        "psi_component": contributions,
    })

    return float(contributions.sum()), details


def normalized_gini(actual, scores):
    """Measure revenue ranking quality with average ranks for ties."""
    actual = np.asarray(actual, dtype=float)
    scores = np.asarray(scores, dtype=float)

    def concentration(values, ranking):
        ranks = pd.Series(ranking).rank(
            method="average"
        ).to_numpy()

        n = len(values)

        return (
            2 * np.sum(ranks * values)
            / (n * np.sum(values))
            - (n + 1) / n
        )

    denominator = concentration(actual, actual)

    if np.isclose(denominator, 0):
        raise ValueError("Undefined normalized Gini")

    return float(
        concentration(actual, scores) / denominator
    )


def validation_errors(train):
    """Collect fixed-origin errors using training periods only."""
    frames = []

    for fold, end in enumerate([48, 60, 72], start=1):
        fit_data = train.iloc[:end].copy()
        validation = train.iloc[end:end + 24].copy()

        if len(validation) != 24:
            raise ValueError("Invalid validation horizon")

        if validation["month"].max() >= pd.Timestamp("2024-01-01"):
            raise ValueError("Test leakage in validation")

        model = fit_model(fit_data)

        predicted = recursive_forecast(
            model,
            fit_data,
            validation["month"].tolist(),
        )

        actual = validation["revenue_usd"].to_numpy()

        frames.append(pd.DataFrame({
            "fold": fold,
            "month": validation["month"].to_numpy(),
            "horizon": np.arange(1, 25),
            "actual_usd": actual,
            "predicted_usd": predicted,
            "absolute_error_usd": np.abs(actual - predicted),
        }))

    return pd.concat(frames, ignore_index=True)


def variability_widths(errors):
    """Estimate descriptive bands from validation absolute errors."""
    first = errors.loc[
        errors["horizon"] <= 12,
        "absolute_error_usd",
    ]

    second = errors.loc[
        errors["horizon"] > 12,
        "absolute_error_usd",
    ]

    if len(first) != 36 or len(second) != 36:
        raise ValueError("Unexpected validation sample count")

    return (
        float(np.quantile(first, 0.90)),
        float(np.quantile(second, 0.90)),
    )


def main():
    """Evaluate the frozen model and export reproducible results."""
    if OUTPUT.exists():
        raise FileExistsError(
            f"Output already exists: {OUTPUT}"
        )

    digest = hashlib.sha256(DATA_PATH.read_bytes()).hexdigest()

    if digest != EXPECTED_SHA256:
        raise ValueError("Official dataset checksum mismatch")

    df = load_data()
    train, test = chronological_split(df)

    errors = validation_errors(train)
    q1, q2 = variability_widths(errors)

    model = fit_model(train)
    dates = test["month"].tolist()

    predicted = recursive_forecast(model, train, dates)
    baseline = seasonal_baseline(train, dates)

    widths = np.repeat([q1, q2], 12)

    lower = np.maximum(0, predicted - widths)
    upper = predicted + widths

    # Actual test revenue is used only for evaluation.
    actual = test["revenue_usd"].to_numpy(dtype=float)
    reference = train["revenue_usd"].to_numpy(dtype=float)

    covered = (actual >= lower) & (actual <= upper)

    rf_metrics = regression_metrics(actual, predicted)
    baseline_metrics = regression_metrics(actual, baseline)

    psi, psi_details = population_stability_index(
        reference, actual
    )

    rf_metrics["normalized_gini"] = normalized_gini(
        actual, predicted
    )

    baseline_metrics["normalized_gini"] = normalized_gini(
        actual, baseline
    )

    predictions = pd.DataFrame({
        "month": dates,
        "actual_usd": actual,
        "predicted_usd": predicted,
        "baseline_usd": baseline,
        "error_usd": predicted - actual,
        "absolute_error_pct": (
            np.abs(predicted - actual) / actual * 100
        ),
        "lower_usd": lower,
        "upper_usd": upper,
        "covered": covered,
    })

    importance = pd.DataFrame({
        "feature": FEATURES,
        "importance": model.feature_importances_,
    }).sort_values("importance", ascending=False)

    metrics = {
        "dataset_sha256": digest,
        "train_months": len(train),
        "test_months": len(test),
        "forecast_origin": "2023-12-01",
        "forecast_strategy": "fixed_origin_recursive",
        "model": "RandomForestRegressor",
        "target": "year_over_year_revenue_growth",
        "model_params": MODEL_PARAMS,
        "random_forest": rf_metrics,
        "seasonal_baseline": baseline_metrics,
        "mse_reduction_pct": float(
            100 * (
                1 - rf_metrics["mse_usd2"]
                / baseline_metrics["mse_usd2"]
            )
        ),
        "psi": {
            "value": psi,
            "reference": "train_actual_revenue",
            "current": "test_actual_revenue",
            "bins": 5,
            "smoothing": 0.5,
        },
        "k2": {
            "value": rf_metrics["r2"],
            "interpretation": "R2_score",
            "status": "provisional_assumption",
            "note": (
                "The assignment does not define K2. "
                "R2 is used provisionally pending instructor confirmation."
            ),
        },
        "variability": {
            "method": "validation_absolute_error_quantile",
            "quantile": 0.90,
            "months_1_12_half_width_usd": q1,
            "months_13_24_half_width_usd": q2,
            "validation_error_count": len(errors),
            "covered_2024": int(covered[:12].sum()),
            "covered_2025": int(covered[12:].sum()),
            "covered_total": int(covered.sum()),
            "observed_coverage_pct": float(covered.mean() * 100),
            "mean_width_usd": float(np.mean(upper - lower)),
            "calibrated_prediction_interval": False,
        },
    }

    # Verify the original dataset again before exporting.
    if hashlib.sha256(DATA_PATH.read_bytes()).hexdigest() != digest:
        raise ValueError("Dataset changed during evaluation")

    OUTPUT.mkdir(parents=True, exist_ok=False)

    predictions.to_csv(
        OUTPUT / "predictions.csv", index=False
    )

    psi_details.to_csv(
        OUTPUT / "psi_distribution.csv", index=False
    )

    importance.to_csv(
        OUTPUT / "feature_importance.csv", index=False
    )

    errors.to_csv(
        OUTPUT / "validation_errors.csv", index=False
    )

    (OUTPUT / "metrics.json").write_text(
        json.dumps(metrics, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )

    print("\n=== FINAL EVALUATION ===")
    print(json.dumps(metrics, indent=2, allow_nan=False))

    print("\n=== EXPORTED FILES ===")

    for path in sorted(OUTPUT.iterdir()):
        print(f"{path.name}: {path.stat().st_size} bytes")

    print("\nEVALUATION PIPELINE COMPLETED")


if __name__ == "__main__":
    main()
