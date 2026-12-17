# ML service contract

Status: built (`ml/`), 2026-12-06. The backend uses it through `MlClient`.

The ML service trains and serves scikit-learn models. It knows nothing about basketball. The backend owns every basketball detail: table names, column names, targets and seasons. It sends them to the ML service in each request.

| | Backend | ML service |
|---|---|---|
| Folder | `backend/` | `ml/` |
| Port | 8000 | 8001 |
| Knows basketball | yes | no |
| Reads PostgreSQL | yes | yes, the table that a request names |
| Writes PostgreSQL | yes (preparation) | no |
| Stores models | no | yes, in `models/` |
| scikit-learn | no | yes |

## Shared types

`split`: how to split the rows of a table by one ordered column.

```json
{"column": "season_start", "validation": 2024, "test": 2025, "first": 2004, "exclude": []}
```

- Train rows have `column < validation`. When `first` is set, they also have `column >= first`. The values in `exclude` are left out of the train rows. `first` and `exclude` are optional.
- Validation rows have `column == validation`.
- Test rows have `column == test`.

`technique`: one of `logistic_regression`, `decision_tree`, `random_forest`, `k_nearest_neighbours`, `linear_regression`, `ridge`, `lasso`.

The task comes from the technique:
- `logistic_regression`: classification only.
- `linear_regression`, `ridge`, `lasso`: regression only.
- `decision_tree`, `random_forest`, `k_nearest_neighbours`: classification when the target is one 0/1 column, regression in all other cases.

`logistic_regression` with a target that is not one 0/1 column gives status 400. `parameters` is passed to the scikit-learn estimator as keyword arguments. Every pipeline starts with a mean imputer; scaled techniques (logistic regression, k-nearest neighbours, linear, ridge, lasso) add a standard scaler.

Metrics:
- Classification: `log_loss`, `accuracy`, `brier_score`, `roc_auc`.
- Regression: `mean_mae`, and for each target `mae_<target>`, `rmse_<target>`, `r2_<target>`.

## Endpoints

### POST /train

Trains one model on the train rows and scores it on the validation rows. Then it trains the model again on the train and validation rows together (the final rows), scores that final model on the test rows and stores it under its name. A model with the same name is replaced. The `name` must match `^[a-z0-9_]+$`. A name that does not match, an unknown `technique` or a missing field gives status 422.

```json
{
  "name": "game_result",
  "table": "game_features",
  "features": ["home_win_pct_last10", "..."],
  "target": ["home_win"],
  "technique": "logistic_regression",
  "parameters": {},
  "split": {"column": "season_start", "validation": 2024, "test": 2025}
}
```

Response: a `ModelSummary`. It holds the `split` of the request.

```json
{
  "name": "game_result",
  "table": "game_features",
  "features": ["..."],
  "target": ["home_win"],
  "technique": "logistic_regression",
  "parameters": {},
  "task": "classification",
  "split": {"column": "season_start", "validation": 2024, "test": 2025},
  "rows": {"train": 6000, "validation": 1200, "final": 7200, "test": 1230},
  "validation": {"log_loss": 0.61, "accuracy": 0.66, "brier_score": 0.21, "roc_auc": 0.70},
  "test": {"log_loss": 0.61, "accuracy": 0.67, "brier_score": 0.21, "roc_auc": 0.71},
  "residual_std": {},
  "coefficients": {"home_win": {"intercept": 0.21, "home_win_pct_last10": 1.3}},
  "feature_means": {"home_win_pct_last10": 0.5}
}
```

- `residual_std`: for a regressor, the standard deviation of the validation errors of each target. Empty for a classifier.
- `coefficients`: for a linear technique (logistic, linear, ridge, lasso), the intercept and one weight for each feature, for each target. They are in the units of the features: the scaler is folded in. A missing feature counts as its train mean. Empty for the other techniques.
- `feature_means`: the train mean of each feature of the final model. The imputer fills a missing value with it.

### GET /models and GET /models/{name}

The list of `ModelSummary`, or one. A folder in `models/` counts as a model only when it holds `metrics.json`. An unknown name gives 404. A name in the path must match `^[a-z0-9_]+$`, or the status is 422.

### POST /models/{name}/predict

```json
{"rows": [{"home_win_pct_last10": 0.6, "...": null}]}
```

Each row holds the model's features. A missing value is `null`; the imputer fills it.

```json
{"name": "game_result", "technique": "logistic_regression", "target": ["home_win"], "predictions": [[0.59]]}
```

One list per row. A classifier gives the chance of class 1. A regressor gives one value per target, in the `target` order.

## Storage

- A model: `models/<name>/model.joblib` and `models/<name>/metrics.json` (the `ModelSummary`).
- The ML service reads only the columns that a request names, and only the rows with `column <= test`. It drops the rows with a missing target. It quotes table and column names with `psycopg.sql.Identifier`.

## How the backend uses it

- `python src/train.py` (backend) sends the default `/train` requests from `config.yaml`.
- `POST /training` (backend) forwards one spec to `/train`.
- Predictions build the feature rows in the backend (`features/`) and call `/models/{name}/predict`.
- The Models page reads `GET /training/models`, which forwards `/models`, and adds the season labels.
