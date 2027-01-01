# ML service contract

The ML service trains and runs 2 algorithms: linear regression and ridge regression. It knows nothing about basketball. It has no database, stores no files and has no settings to tune. The backend sends the data in each request, and it saves the trained model.

| | Backend | ML service |
|---|---|---|
| Folder | `backend/` | `ml/` |
| Port | 8000 | 8001 |
| Chooses the data, the features and the targets | yes | no |
| Trains and predicts | no | yes |
| Scores, saves and versions the models | yes | no |

## POST /train

```json
{
  "algorithm": "ridge",
  "features": ["x1", "x2"],
  "targets": ["points"],
  "inputs": [[1.0, 2.0], [2.0, null], [3.0, 1.0]],
  "outputs": [[5.0], [7.0], [10.0]]
}
```

- `algorithm`: `linear_regression` or `ridge`.
- `inputs`: one list for each row, with one value for each feature, in the order of `features`. A missing value is `null`.
- `outputs`: one list for each row, with one value for each target, in the order of `targets`. A target is never missing.

The service fills each missing input with the mean of its feature, scales the features and fits the algorithm. Ridge uses the scikit-learn default strength (`alpha` = 1), which is a constant in the code.

The answer is the model. It is plain JSON, in the units of the features, so you can read it as an equation:

```json
{
  "algorithm": "ridge",
  "features": ["x1", "x2"],
  "targets": ["points"],
  "feature_means": [2.0, 1.5],
  "intercepts": [1.0],
  "coefficients": [[2.5, 0.5]]
}
```

`coefficients` has one list for each target, with one value for each feature. A prediction is the intercept plus the sum of each coefficient times its feature.

## POST /predict

```json
{
  "model": {"algorithm": "ridge", "features": ["x1", "x2"], "...": "the answer of POST /train"},
  "inputs": [[1.0, 2.0], [null, 3.0]]
}
```

```json
{"predictions": [[4.5], [7.5]]}
```

`predictions` has one list for each row, with one value for each target. A missing input counts as the mean in `feature_means`.

## POST /clusters/train

This route groups rows that look alike. It needs no target:

```json
{"features": ["x1", "x2"], "inputs": [[1.0, 2.0], [1.1, 2.1], [8.0, 9.0], [8.2, 9.1]], "clusters": 2}
```

The service turns each feature into z-scores, fits k-means (the best of 10 starts, seed 42) and fits PCA (principal component analysis) with 2 axes. A missing value is not allowed. The answer is plain JSON:

| Field | What it is |
|---|---|
| `algorithm`, `features` | `k_means` and the names of the features |
| `means`, `scales` | The scaling: (value - mean) / scale |
| `centres` | 1 list for each group, in scaled units |
| `axes`, `explained` | The weights of the 2 axes of the map, and the part of the variance of each axis |
| `silhouette`, `sizes` | How separate the groups of the training rows are (-1 to 1), and their number of rows |

## POST /clusters/predict

The body holds `model` (the answer of `/clusters/train`) and `inputs`. The answer holds 1 item for each row: `clusters`, the number of the nearest centre, and `places`, the place on the 2 axes.

```json
{"clusters": [0, 1], "places": [[-1.4, 0.0], [1.4, 0.0]]}
```

## Errors

The service answers status 400 with a `detail` message when the request makes no sense: no rows, a row with the wrong number of values, or a different number of inputs and outputs. It answers status 422 for a wrong type or an unknown algorithm.


## Report-model extension: Part 1 foundation

The original linear and ridge requests remain compatible. The service also accepts binary classifiers and forest regression.
The backend still chooses training rows, selects models and saves their numeric JSON state.

| Algorithm | Task | Settings |
| --- | --- | --- |
| logistic_regression | classification | C: 0.1, 1 or 10; max_iter: 2000; random_state: 42 |
| elastic_net | classification | logistic regression with half L1 and half L2 penalty; C: 0.03 or 0.1; solver: saga; max_iter: 5000; random_state: 42 |
| decision_tree | classification | max_depth: 3 or 4; min_samples_leaf: 50; random_state: 42 |
| random_forest | classification | 300 trees; max_depth: 10; min_samples_leaf: 15; max_features: sqrt; random_state: 42; n_jobs: 2 |
| gradient_boosting | classification | HistGradientBoostingClassifier; max_iter: 200; learning_rate: 0.05; max_depth: 3 or 5; L2: 1 or 10; early_stopping: false; random_state: 42 |
| random_forest | regression | 80 trees; max_depth: 12; min_samples_leaf: 30; max_features: 0.8; random_state: 42; n_jobs: 2 |

Classifier preprocessing uses median imputation, missing-value indicators and keep_empty_features.
Logistic regression also standardizes features. Preprocessing fits only on training inputs.
Forest regression follows scripts/train_performance.py: mean imputation without indicators or scaling.
The existing linear and ridge models retain mean imputation and scaling.

New training requests add task and parameters. New algorithms default to classification.
For forest regression, set task to regression. Classification accepts one binary target with both 0 and 1 present.
Regression accepts one or several targets. Classification predictions have one column: P(target = 1).

```json
{
  "algorithm": "logistic_regression",
  "task": "classification",
  "parameters": {"C": 1.0},
  "features": ["x"],
  "targets": ["label"],
  "inputs": [[0], [1], [2], [3]],
  "outputs": [[0], [0], [1], [1]]
}
```

Only C is configurable for logistic regression and elastic net. Only max_depth is configurable for the decision tree. Only l2_regularization and max_depth are configurable for gradient boosting.
The documented grids are enforced. Forest settings are fixed to the report scripts.
The returned model contains algorithm, task, feature and target names, fills, indicator indices and learned numeric state.
Logistic scaling is folded into its exported coefficients. Forests export tree nodes and leaf predictions.
Histogram boosting exports initial log odds and numeric trees; its leaf values already include the learning rate.
The exporter reads the estimator state of the pinned scikit-learn 1.9.1 implementation.
Parity tests compare every supported classifier setting and multi-output forest regression with native scikit-learn predictions.
The prediction endpoint accepts numeric JSON, not pickle or another executable model payload.
Validation rejects cyclic tree links, invalid dimensions, unsupported parameters and non-binary classification targets.

### Verification on December 29, 2026

- 21 ML tests passed, including the 9 original linear-model tests.
- ML and backend Ruff, formatting and type checks passed.
- 236 backend tests passed against an isolated PostgreSQL 18.6 instance, including preparation with the new columns.
- This earlier run covered the foundations. The integration below supersedes its implementation status.
- The isolated database verifies the PostgreSQL contract, but does not replace a Docker Compose test on PostgreSQL 17.
- No model version or database volume of the original Mac project was changed by these cloud tests.


### Live application verification

A separate test database and the actual ML and backend HTTP servers passed this sequence:

1. POST /preparation wrote 48 fixture games, 96 team games and 48 game-feature rows.
2. Both Elo columns were non-null in every prepared game-feature row.
3. The backend trained and activated game_result and player_performance through the real ML service.
4. The margin win-chance route answered successfully using the active margin model.
5. Each new generic algorithm trained and predicted through HTTP, including a two-target regression forest.

These are fixture smoke results, not NBA performance estimates. No test fixture accuracy is reported as model quality.
The Docker Compose / PostgreSQL 17 run remains pending because Docker is unavailable in this cloud environment.

### Integrated report families

MlClient.train now forwards optional parameters and task. Omitting both preserves the original body. The extension was authorized by the user. Backend models remain generic numeric models fitted by this service.

Ridge accepts optional parameters {"alpha": 1} or {"alpha": 100} on POST /train. Its default remains alpha 1 with mean imputation and scaling. The report player comparison fits three targets with 17 inputs, separately from the four-output planner model.

POST /train/sparse-ridge accepts inputs (a list of string-keyed numeric indicator maps), outputs (one number per row) and alpha (10, 100 or 1000). It fits unscaled ridge with the lsqr solver and a vocabulary learned only from the fit rows. It returns LinearModel numeric state. POST /predict/sparse accepts that model and sparse input maps and returns the usual predictions matrix. Unknown feature names contribute zero. No executable model format is accepted. SciPy 1.18.1 is now pinned as a direct dependency for sparse matrix construction; the resolved version was already transitive.

Backend orchestration selects the binary grid on the mean log loss of 4 rolling seasons, player production on validation mean absolute error across points, rebounds and assists, and starting fives on validation margin RMSE. Baselines participate in the player and lineup selections. Every winner is frozen before test scoring; fitted candidates then learn from train plus validation.

See MODELS.md and PERFORMANCE_EVALUATION.md for current verification and the distinction between fixture tests and recorded NBA script results. Docker Compose with PostgreSQL 17 remains unverified in this environment; the running-service checks use an isolated PostgreSQL 18.6 database.
