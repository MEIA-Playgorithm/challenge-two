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

## Errors

The service answers status 400 with a `detail` message when the request makes no sense: no rows, a row with the wrong number of values, or a different number of inputs and outputs. It answers status 422 for a wrong type or an unknown algorithm.
