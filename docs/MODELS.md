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
  learning_curve: { rows, train, validation }[]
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
| `learning_curve` | The error of a model that learns from 50, 150, 500 and more train rows, up to all of them. `train` is the error on these rows and `validation` is the error on the validation season. Each size below all the rows is the mean of 5 random samples. | Train, validation |
| `coefficients` | The 6 largest pushes on the prediction: the coefficient times the spread (standard deviation) of the feature. | Final train |
| `leakage` | The 3 checks below. | |
| `residuals` | The real value minus the prediction, for 160 random rows. | Test |
| `forward` | The error of the saved model and of the same 2 simple rules on the season after the test season. No choice was ever made on these games, so it is the cleanest test. `winner_right` is the share of the games with the right winner, only for `home_margin`. It is null when the data has no such season. | Next season |
| `outcome` | Only for `home_margin`, which gives a win chance: how often the said chances happen, the confusion of the winners and the ROC curve. | Test |

Every error is the MAE (mean absolute error) of the target.

**What the learning curves show.** With few rows the model learns them by heart: with 50 rows, the margin error is 8.75 on these rows and 14.08 on the validation season. The 2 errors come close as the rows grow, to 10.79 and 10.96. For the points of a player they are 4.54 and 4.68. The curves are flat after about 5,000 rows. So the models do not overfit, and more rows of the same features would not help. Better features could.

**Outliers.** An outlier here is a value more than 1.5 times the interquartile range outside the middle half of the train rows. We tested 2 common treatments with rolling seasons: 4 seasons for the margin and 5 for the players. The table shows the mean absolute error on the season after the train seasons, with all its rows:

| Treatment | Margin | Points | Rebounds | Assists | Minutes |
|---|---|---|---|---|---|
| Keep all the rows (used) | **10.885** | **4.664** | **1.947** | **1.341** | 5.019 |
| Drop the train rows with an outlier target | 10.909 | 4.704 | 1.958 | 1.371 | 5.019 |
| Clip the features to the limits | 10.936 | 4.674 | 1.958 | 1.365 | **5.017** |

The outliers are 1.5% of the margins, 2.0% of the points, 3.1% of the rebounds and 4.9% of the assists. They are real games, such as a win by 40 or a night of 45 points, and not errors in the data. So we keep them. The models miss these games by a lot: by 39 points of margin and by 13.5 points of a player, on average.

The leakage checks run on each training:

1. **Season order:** every train row is from before the scored season.
2. **Shuffled target:** a model that learns from shuffled answers must predict nothing (R2 of at most 0.02).
3. **Earlier games only:** the features of 1 day of the test season, built again from the games before that day, equal the stored ones.

## Ridge penalty

The ridge penalty is 1, a constant of the ML service. We tested 7 penalties, from 0 to 10,000, with rolling seasons: each season is scored by a model that trains on the earlier seasons. The table holds the mean error of the seasons 2020-21 to 2024-25. The test season took no part.

| Penalty | Points | Rebounds | Assists | Minutes |
|---|---|---|---|---|
| 0 | 4.664 | 1.947 | 1.341 | 5.019 |
| 1 (used) | 4.664 | 1.947 | 1.341 | 5.019 |
| 100 | 4.664 | 1.947 | 1.341 | 5.019 |
| 1,000 | 4.664 | 1.948 | 1.341 | 5.021 |
| 10,000 | 4.669 | 1.952 | 1.343 | 5.046 |

The penalty changes nothing up to 1,000, because the train rows are many (more than 100,000) and the features are few (19). So the app has no search for it. The error is also stable: the points error of the 5 seasons goes from 4.61 to 4.72.

## The Elo rating in the margin model

The margin model reads 14 inputs. The last one is `diff_elo`, the Elo rating of the home team minus the one of the away team ([DATA_GUIDE.md](DATA_GUIDE.md) defines it). We chose it with 4 rolling seasons, all before the test season: each season is scored by a model that trains on the earlier seasons from 2019-20.

| Scored season | Margin error, 13 inputs | With Elo | Log loss of the winner, 13 inputs | With Elo |
|---|---|---|---|---|
| 2021-22 | 11.333 | **11.197** | 0.6451 | **0.6371** |
| 2022-23 | 10.213 | **10.185** | 0.6478 | **0.6474** |
| 2023-24 | 11.030 | **10.958** | 0.6155 | **0.6095** |
| 2024-25 | 10.976 | **10.933** | 0.6042 | **0.6031** |

Then we scored the choice once on later games:

| Games | Margin error, 13 inputs | With Elo | Right winner, 13 inputs | With Elo |
|---|---|---|---|---|
| Test season 2025-26, 1,230 games | 11.460 | **11.340** | 66.9% | **68.0%** |
| 2026-27 so far, 160 games | 12.204 | **11.838** | 64.4% | **69.4%** |

No choice was ever made on the games of 2026-27. The sample is small, so its shares can still move by several points.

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

## Report integration verified on 29 December 2026

The application now configures five saved families. This section supersedes earlier implementation-status descriptions; earlier NBA scores remain measurements of their stated runs.

| Family | Role | Selection |
|---|---|---|
| game_result | Operational 13-input home margin, used by the planner | Existing linear regression |
| player_performance | Operational four-output player model, including minutes | Existing ridge |
| game_win | Six report classifier candidates, 46 inputs, home-frequency and Elo baselines | Validation log loss |
| player_production | Ridge alpha 1 and 100, forest, selectable last-ten baseline, 17 inputs and three targets | Validation mean MAE |
| starting_fives | Players-only and players-plus-fives ridge alpha 10, 100 and 1000, selectable home mean | Validation margin RMSE |

Every report-family winner is fixed before scoring test. All fitted candidates are refitted on train plus validation, with their validation and test scores retained. The saved model is the winner. Classifier importance uses five validation permutations per feature, seed 42, before final refitting. Starting-five evidence additionally retains the best additive planner candidate, its player coefficients, training cutoff, exclusion coverage and unknown test-player slots.

Models has Who wins, Player report and Starting fives tabs. The existing operational margin, minutes, player-stat and decision tabs remain. Report views have their own TypeScript types and use the existing generic training/version/activation routes.

### Verification scope

- Backend: Ruff, formatting and types passed; full suite 249 passed against isolated PostgreSQL 18.6.
- ML: Ruff, formatting and types passed; 26 tests passed, including native estimator parity and sparse-ridge HTTP tests.
- Frontend: TypeScript and production build passed.
- Real backend and ML HTTP servers: preparation, training, activation and GET of all three report families passed using fixture data.
- Browser: 13 layout checks across the report tabs, 1440 by 900, 1366 by 768 and mobile 390 by 844; no JavaScript errors, no horizontal document overflow and no desktop document scrolling.
- These cloud checks do not reset or activate models in the original Mac database. Docker Compose with PostgreSQL 17 remains unverified here.

The fixture splits contain 16/16/16 games and 72/72/72 player appearances for train/validation/test. Final fitting uses 32 games or 144 appearances. The fixture selected logistic C=1, production forest, and lineup home mean. These are smoke-test outcomes, not NBA quality estimates. The lineup fixture call for team 1610612737 and game 0022300001 returned {} because home mean won the additive planner comparison. It took about 0.006 seconds on the isolated database; this single fixture call is not a production benchmark. A separate database test verifies nonzero saved beta 2.5 and excludes a player first observed in the requested game.

### Existing NBA script reference, not a new application run

The following values come from the versioned reports/performance/metrics.json. They are preserved to compare a future full-data application run; no new NBA production-model measurement was made in this cloud environment.

| Player target | Script selected ridge alpha 1 test MAE | Script last-ten test MAE |
|---|---:|---:|
| Points | 4.642823 | 4.671488 |
| Rebounds | 1.931483 | 1.935554 |
| Assists | 1.370781 | 1.375567 |

The script selected players-only lineup ridge alpha 100. Its test margin RMSE was 15.502892 against home mean 16.406902, with 4,600 train, 1,224 validation and 1,230 test games. Its 1,210 unknown test-player slots describe that script run. App fixture coverage does not reproduce the source's 2021-22 gap, so the Models coverage panel states the limitation and reports measured counts separately.

The raw NBA data and the more recent Mac replay cache are unavailable in this cloud workspace. Reconcile those local results before claiming new NBA gains. The 13-input margin model remains unchanged; no test-only gain is used to promote Elo into its specification. The historical test season has previously been inspected and is not a new untouched holdout.
