"""Generate reproducible BrasaLand forecasting visualizations."""

import json

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.ticker import FuncFormatter

import numpy as np
import pandas as pd

from scripts.sales_forecast import ROOT


OUTPUT = ROOT / "reports" / "sales_forecast"

BLUE = "#2563EB"
GREEN = "#15803D"
ORANGE = "#D97706"
GRAY = "#64748B"
RED = "#DC2626"

FILENAMES = [
    "01_sales_forecast.png",
    "02_monthly_errors.png",
    "03_psi_distribution.png",
    "04_feature_importance.png",
]

plt.rcParams.update({
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.titleweight": "bold",
    "font.size": 11,
    "axes.grid": True,
    "grid.alpha": 0.18,
    "axes.axisbelow": True,
})


def usd_formatter(value, position):
    return f"${value:,.0f}"


def save_figure(fig, filename):
    path = OUTPUT / filename

    with path.open("xb") as stream:
        fig.savefig(
            stream,
            format="png",
            dpi=180,
            bbox_inches="tight",
            facecolor="white",
        )

    plt.close(fig)

    print(f"Created: {filename} ({path.stat().st_size} bytes)")


def format_dates(ax):
    ax.xaxis.set_major_locator(
        mdates.MonthLocator(interval=2)
    )

    ax.xaxis.set_major_formatter(
        mdates.DateFormatter("%b %Y")
    )

    plt.setp(
        ax.get_xticklabels(),
        rotation=45,
        ha="right",
    )


def plot_forecast(predictions, metrics):
    fig, ax = plt.subplots(figsize=(13, 6))

    dates = predictions["month"]

    ax.fill_between(
        dates,
        predictions["lower_usd"],
        predictions["upper_usd"],
        color=BLUE,
        alpha=0.15,
        label="Empirical variability band",
    )

    ax.plot(
        dates,
        predictions["actual_usd"],
        color=GREEN,
        linewidth=2.4,
        marker="o",
        markersize=4,
        label="Actual revenue",
    )

    ax.plot(
        dates,
        predictions["predicted_usd"],
        color=BLUE,
        linewidth=2.2,
        marker="o",
        markersize=4,
        label="Random Forest forecast",
    )

    ax.plot(
        dates,
        predictions["baseline_usd"],
        color=GRAY,
        linestyle="--",
        linewidth=1.6,
        label="Seasonal baseline",
    )

    outside = ~predictions["covered"]

    ax.scatter(
        dates[outside],
        predictions.loc[outside, "actual_usd"],
        color=RED,
        marker="x",
        s=65,
        zorder=5,
        label="Outside variability band",
    )

    ax.axvline(
        pd.Timestamp("2025-01-01"),
        color=GRAY,
        linestyle=":",
        alpha=0.7,
    )

    coverage = metrics["variability"]["observed_coverage_pct"]
    mape = metrics["random_forest"]["mape_pct"]

    ax.set_title(
        "BrasaLand | Monthly sales forecast 2024-2025",
        loc="left",
        pad=18,
    )

    ax.set_ylabel("Revenue (USD)")
    ax.yaxis.set_major_formatter(
        FuncFormatter(usd_formatter)
    )

    format_dates(ax)

    ax.legend(
        loc="upper left",
        frameon=False,
        ncol=2,
    )

    fig.text(
        0.12,
        0.015,
        f"Fixed origin: Dec 2023 | MAPE: {mape:.2f}% | "
        f"Observed band coverage: {coverage:.1f}% | "
        "Band is not a calibrated prediction interval.",
        fontsize=9,
        color=GRAY,
    )

    fig.tight_layout(rect=(0, 0.06, 1, 1))
    save_figure(fig, FILENAMES[0])


def plot_errors(predictions, metrics):
    fig, ax = plt.subplots(figsize=(13, 5))

    errors = predictions["error_usd"]
    colors = np.where(errors >= 0, ORANGE, BLUE)

    ax.bar(
        predictions["month"],
        errors,
        width=20,
        color=colors,
    )

    bias = metrics["random_forest"]["bias_usd"]

    ax.axhline(0, color=GRAY, linewidth=1)

    ax.axhline(
        bias,
        color=RED,
        linestyle="--",
        label=f"Mean bias: ${bias:,.0f}",
    )

    ax.set_title(
        "BrasaLand | Monthly forecast errors",
        loc="left",
        pad=15,
    )

    ax.set_ylabel("Prediction minus actual (USD)")
    ax.yaxis.set_major_formatter(
        FuncFormatter(usd_formatter)
    )

    format_dates(ax)
    ax.legend(frameon=False)

    fig.text(
        0.12,
        0.015,
        "Positive errors indicate overestimation; "
        "negative errors indicate underestimation.",
        fontsize=9,
        color=GRAY,
    )

    fig.tight_layout(rect=(0, 0.06, 1, 1))
    save_figure(fig, FILENAMES[1])


def plot_psi(distribution, metrics):
    fig, ax = plt.subplots(figsize=(10, 5))

    x = np.arange(len(distribution))

    labels = []

    for row in distribution.itertuples():
        lower = row.lower_usd
        upper = row.upper_usd

        if np.isneginf(lower):
            label = f"< ${upper / 1000:.1f}k"
        elif np.isposinf(upper):
            label = f">= ${lower / 1000:.1f}k"
        else:
            label = (
                f"${lower / 1000:.1f}k-"
                f"${upper / 1000:.1f}k"
            )

        labels.append(label)

    ax.bar(
        x - 0.18,
        distribution["train_pct"],
        width=0.36,
        color=GRAY,
        label="Train 2016-2023",
    )

    ax.bar(
        x + 0.18,
        distribution["test_pct"],
        width=0.36,
        color=BLUE,
        label="Test 2024-2025",
    )

    psi = metrics["psi"]["value"]

    ax.set_title(
        f"BrasaLand | Revenue distribution shift (PSI = {psi:.4f})",
        loc="left",
        pad=15,
    )

    ax.set_xticks(x, labels)
    ax.set_ylabel("Smoothed distribution (%)")
    ax.set_xlabel("Revenue intervals defined from training quantiles")
    ax.legend(frameon=False)

    fig.tight_layout()
    save_figure(fig, FILENAMES[2])


def plot_importance(importance):
    fig, ax = plt.subplots(figsize=(9, 5))

    ordered = importance.sort_values("importance")
    values = ordered["importance"] * 100

    bars = ax.barh(
        ordered["feature"],
        values,
        color=BLUE,
    )

    ax.bar_label(
        bars,
        fmt="%.2f%%",
        padding=5,
    )

    ax.set_xlim(0, values.max() * 1.25)

    ax.set_title(
        "BrasaLand | Random Forest feature importance",
        loc="left",
        pad=15,
    )

    ax.set_xlabel("Impurity-based importance (%)")

    fig.text(
        0.12,
        0.015,
        "Feature importance describes model behavior, "
        "not economic causality.",
        fontsize=9,
        color=GRAY,
    )

    fig.tight_layout(rect=(0, 0.06, 1, 1))
    save_figure(fig, FILENAMES[3])


def main():
    for filename in FILENAMES:
        if (OUTPUT / filename).exists():
            raise FileExistsError(filename)

    metrics = json.loads(
        (OUTPUT / "metrics.json").read_text(
            encoding="utf-8"
        )
    )

    predictions = pd.read_csv(
        OUTPUT / "predictions.csv",
        parse_dates=["month"],
    )

    distribution = pd.read_csv(
        OUTPUT / "psi_distribution.csv"
    )

    importance = pd.read_csv(
        OUTPUT / "feature_importance.csv"
    )

    assert len(predictions) == 24
    assert len(distribution) == 5
    assert len(importance) == 8

    assert np.isclose(
        importance["importance"].sum(), 1
    )

    assert predictions["covered"].sum() == (
        metrics["variability"]["covered_total"]
    )

    plot_forecast(predictions, metrics)
    plot_errors(predictions, metrics)
    plot_psi(distribution, metrics)
    plot_importance(importance)

    print("\nALL FOUR VISUALIZATIONS GENERATED")


if __name__ == "__main__":
    main()
