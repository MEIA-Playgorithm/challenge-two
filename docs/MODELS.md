# Models: training, versions and evidence

The app has 2 models. The backend decides what to train, scores it and keeps every version. The [ML service](ML_SERVICE.md) only fits and predicts.

| Model | Algorithm | Predicts | Used for |
|---|---|---|---|
| `game_result` | Linear regression | The margin of the home team, in points | The win chance |
| `player_performance` | Ridge | Points, rebounds, assists and minutes of a player | The production, the plan and the roles |

## Versions

`POST /training/models/{name}` trains a model on the settings of `training.models` in `backend/config.yaml` and saves a new version. A version is never changed or deleted. At most 1 version of a model is active, and the app predicts with it. You activate a version with `POST /training/models/{name}/versions/{version}/activate`.

The seasons split the data: the seasons before the validation season train the trial model, the validation season scores it, and the test season scores the saved model.

## Evidence

The training also measures how good the version is and saves it in the field `evidence` of the version. It holds 1 entry for each target:

```
Evidence {
  target: string
  baselines:    { name, mae, gap_interval: [low, high] }[]
  algorithms:   { algorithm, fold_a, fold_b, mean }[]
  ablation:     { group, score }[]
  coefficients: { feature, value }[]
  leakage:      { test, passed, detail }[]
  residuals:    { predicted, residual }[]
  forward:      null | { season, rows, mae, winner_right: number | null, baselines: { name, mae, gap_interval }[] }
  outcome:      null | { calibration: { bins: { predicted, observed, n }[], ece }, confusion: [[number, number], [number, number]], roc: [number, number][] }
}
```

| Field | What it is | Rows |
|---|---|---|
| `baselines` | The error of 2 simple rules: the average of the train rows, and 1 column that already looks like the answer (the season margin, or the average of the last 10 games), moved by its average error on the train rows. `gap_interval` is the 95% interval of the error of the model minus the error of the baseline, from 1,000 random draws of game days. Below 0 means that the model is better. | Test |
| `algorithms` | The error of linear regression and of ridge, each on the season before the validation season and on the validation season. Each one trains on the earlier seasons. | 2 folds |
| `ablation` | The error with all the features, then without each group of features. The groups are in `config.yaml`. | Validation |
| `coefficients` | The 6 largest pushes on the prediction: the coefficient times the spread (standard deviation) of the feature. | Final train |
| `leakage` | The 3 checks below. | |
| `residuals` | The real value minus the prediction, for 160 random rows. | Test |
| `forward` | The error of the saved model and of the same 2 simple rules on the season after the test season. No choice was ever made on these games, so it is the cleanest test. `winner_right` is the share of the games with the right winner, only for `home_margin`. It is null when the data has no such season. | Next season |
| `outcome` | Only for `home_margin`, which gives a win chance: how often the said chances happen, the confusion of the winners and the ROC curve. | Test |

Every error is the MAE (mean absolute error) of the target.

The leakage checks run on each training:

1. **Season order:** every train row is from before the scored season.
2. **Shuffled target:** a model that learns from shuffled answers must predict nothing (R2 of at most 0.02).
3. **Earlier games only:** the features of 1 day of the test season, built again from the games before that day, equal the stored ones.

## Player roles

A role is a label from fixed rules, not a model. It reads the predicted points, rebounds and assists of a player for 36 minutes. The first rule that fits wins:

| Role | Rule |
|---|---|
| Creator | 5.5 or more assists |
| Interior big | 9.5 or more rebounds, or a center |
| Scoring wing | 19 or more points |
| Connector | Everybody else |

A player with fewer than 4 predicted minutes has no role.

`GET /season/{team_id}/games/{game_id}/roles` gives the players of both teams with 8 or more predicted minutes:

```
PlayerRoles {
  roles:   { role, centre: { points_per_36, rebounds_per_36, assists_per_36 } }[]
  players: { player_id, name, own_team: boolean, role, x, y }[]
}
```

`centre` is the mean of the players with the role. A role with no player is not in the list. `x` and `y` place the players on a chart. With z the distance of a rate from the mean of these players, in standard deviations: `x` = (z points + z assists) / √2 and `y` = (z rebounds - z assists) / √2.
