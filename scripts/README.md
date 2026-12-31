# `scripts` folder

This folder contains **helper scripts** for the monorepo: development automation, maintenance utilities, repetitive tasks (setup, lint, migrations, data generation, etc.), and internal tooling.

- **Main purpose**: group support tools that do not belong to a specific app, agent, or pipeline but make the team’s work easier.
- **Recommendation**: document each script (what it does, parameters, requirements, usage examples) and keep them reproducible (and safe) across environments.

> _Spanish version: [README.es.md](./README.es.md)._


## BrasaLand: sales forecasting

Monthly revenue forecasting using Random Forest.

### Scripts

- `sales_forecast.py`: data validation, causal features and model.
- `evaluate_sales_forecast.py`: final evaluation and exports.
- `validate_sales_forecast.py`: temporal hyperparameter selection.
- `plot_sales_forecast.py`: visualization generation.

### Algorithm selection

Random Forest was preferred to XGBoost because of the
small sample (84 supervised rows), stakeholder
explainability requirements and available tuning time.

Model complexity was restricted through tree depth
and minimum leaf size. Nine configurations were
evaluated across three temporal folds.

XGBoost was not empirically benchmarked.

### Test metrics

| Metric | Result | Interpretation |
|---|---:|---|
| MSE | 3,514,804,303.34 USD^2 | Penalizes large errors |
| PSI | 2.240983 | Distribution shift between train and test |
| Normalized Gini | 0.808671 | Revenue ranking performance |
| K2 (provisional R2) | 0.354218 | Squared error relative to the test mean |
| RMSE | 59,285.79 USD | Error magnitude in monetary units |
| MAPE | 6.5034% | Mean absolute percentage error |

A low MSE alone is insufficient because it does not
directly describe bias, distribution stability,
ranking performance or variability-band coverage.

Random Forest improves test MSE by only 0.28%
against the seasonal baseline, while producing
a higher MAPE and positive bias of 45,354.14 USD.

Empirical variability-band coverage is 62.50%.
The band is not a calibrated 90% prediction interval.

K2 is provisionally interpreted as R2 because the
assignment does not define its formula. This assumption
requires instructor confirmation.

### Documentation and execution

See the [complete technical report](../docs/sales-forecast.md)
for methodology, plots, tests, limitations and
reproduction instructions.

Export scripts refuse to overwrite existing results.
Follow the report instructions to reproduce them
in an independent project copy.
