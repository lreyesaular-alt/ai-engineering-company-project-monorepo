"""Reproduce temporal model selection without using test revenue."""

from itertools import product

import numpy as np
import pandas as pd

from sklearn.ensemble import RandomForestRegressor

from scripts.sales_forecast import (
    ROOT,
    CUTOFF,
    MODEL_PARAMS,
    load_data,
    chronological_split,
    training_matrix,
    recursive_forecast,
    seasonal_baseline,
)

from scripts.evaluate_sales_forecast import regression_metrics


OUTPUT = ROOT / "reports" / "sales_forecast" / "model_selection.csv"


def main():
    if OUTPUT.exists():
        raise FileExistsError(OUTPUT)

    train, _ = chronological_split(load_data())

    assert len(train) == 96
    assert train["month"].max() < CUTOFF

    records = []

    for depth, leaf in product([3, 5, 7], [2, 3, 5]):
        params = {
            **MODEL_PARAMS,
            "max_depth": depth,
            "min_samples_leaf": leaf,
        }

        for fold, end in enumerate([48, 60, 72], start=1):
            fit_data = train.iloc[:end].copy()
            validation = train.iloc[end:end + 24].copy()

            assert len(validation) == 24
            assert fit_data["month"].max() < validation["month"].min()
            assert validation["month"].max() < CUTOFF

            X, y = training_matrix(fit_data)

            model = RandomForestRegressor(**params)
            model.fit(X, y)

            dates = validation["month"].tolist()
            actual = validation["revenue_usd"].to_numpy()

            predicted = recursive_forecast(
                model, fit_data, dates
            )

            baseline = seasonal_baseline(fit_data, dates)

            metrics = regression_metrics(actual, predicted)
            base_metrics = regression_metrics(actual, baseline)

            records.append({
                "max_depth": depth,
                "min_samples_leaf": leaf,
                "fold": fold,
                "train_end": fit_data["month"].max(),
                "validation_start": validation["month"].min(),
                "validation_end": validation["month"].max(),
                "mse_usd2": metrics["mse_usd2"],
                "rmse_usd": metrics["rmse_usd"],
                "mape_pct": metrics["mape_pct"],
                "baseline_mse_usd2": base_metrics["mse_usd2"],
            })

    results = pd.DataFrame(records)

    assert len(results) == 27

    ranking = (
        results.groupby(
            ["max_depth", "min_samples_leaf"],
            as_index=False,
        )
        .agg(
            mean_mse_usd2=("mse_usd2", "mean"),
            mean_rmse_usd=("rmse_usd", "mean"),
            mean_mape_pct=("mape_pct", "mean"),
        )
        .sort_values("mean_mse_usd2")
        .reset_index(drop=True)
    )

    winner = ranking.iloc[0]

    assert int(winner["max_depth"]) == MODEL_PARAMS["max_depth"]
    assert int(winner["min_samples_leaf"]) == MODEL_PARAMS["min_samples_leaf"]

    baseline_mse = results["baseline_mse_usd2"].mean()

    reduction = 100 * (
        1 - winner["mean_mse_usd2"] / baseline_mse
    )

    print("\n=== TEMPORAL VALIDATION RANKING ===")
    print(ranking.to_string(index=False))

    print("\n=== SELECTED CONFIGURATION ===")
    print(f"Max depth: {int(winner['max_depth'])}")
    print(f"Min samples leaf: {int(winner['min_samples_leaf'])}")
    print(f"Mean MSE: {winner['mean_mse_usd2']:,.2f}")
    print(f"Mean RMSE: {winner['mean_rmse_usd']:,.2f}")
    print(f"Mean MAPE: {winner['mean_mape_pct']:.2f}%")
    print(f"Baseline MSE: {baseline_mse:,.2f}")
    print(f"MSE reduction vs baseline: {reduction:.2f}%")

    results.to_csv(OUTPUT, index=False, mode="x")

    print("\n=== SECURITY CHECKS ===")
    print("OK | 9 configurations")
    print("OK | 3 temporal folds")
    print("OK | 27 model fits")
    print("OK | No test revenue used")
    print("OK | Frozen parameters reproduced")
    print("OK | Model selection exported")


if __name__ == "__main__":
    main()
