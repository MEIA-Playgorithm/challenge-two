# Models: training, versions and evidence

The app has 6 models: 2 give the predictions, 1 helps to choose the starters, 1 describes the players and 2 compare methods. The backend decides what to train, scores it and keeps every version. The [ML service](ML_SERVICE.md) only fits and predicts.

| Model | Algorithm | Predicts | Used for |
|---|---|---|---|
| `game_result` | Linear regression, 16 inputs | The margin of the home team, in points | The win chance |
| `player_performance` | Ridge, 25 inputs | Points, rebounds, assists and minutes of a player | The production and the plan |
| `starting_fives` | Ridge | The margin, from the 10 starters | The choice of the starters |
| `player_roles` | K-means, 8 inputs | Nothing: it groups the players who play alike | The [player roles](#player-roles) |
| `game_win` | Chosen from 10 candidates | The winner | Comparison only |
| `player_production` | Chosen from ridge, forest and a simple rule | Points, rebounds and assists of a player | Comparison only |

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
  error_groups: { up_to: number | null, low, high }[]
  outcome:      null | { calibration: { bins: { predicted, observed, n }[], ece }, confusion: [[number, number], [number, number]], roc: [number, number][] }
}
```

| Field | What it is | Rows |
|---|---|---|
| `baselines` | The error of 2 simple rules: the average of the train rows, and 1 column that already looks like the answer (the season margin, or the recent form of the player: an average that counts recent games more), moved by its average error on the train rows. `gap_interval` is the 95% interval of the error of the model minus the error of the baseline, from 1,000 random draws of game days. Below 0 means that the model is better. | Test |
| `algorithms` | The error of linear regression and of ridge, each on the season before the validation season and on the validation season. Each one trains on the earlier seasons. | 2 folds |
| `ablation` | The error with all the features, then without each group of features. The groups are in `config.yaml`. | Validation |
| `learning_curve` | The error of a model that learns from 50, 150, 500 and more train rows, up to all of them. `train` is the error on these rows and `validation` is the error on the validation season. Each size below all the rows is the mean of 5 random samples. | Train, validation |
| `coefficients` | The 6 largest pushes on the prediction: the coefficient times the spread (standard deviation) of the feature. | Final train |
| `leakage` | The 3 checks below. | |
| `residuals` | The real value minus the prediction, for 160 random rows. | Test |
| `forward` | The error of the saved model and of the same 2 simple rules on the season after the test season. No choice was ever made on these games, so it is the cleanest test. `winner_right` is the share of the games with the right winner, only for `home_margin`. It is null when the data has no such season. | Next season |
| `error_groups` | Only for the players: the 10% and the 90% points of the validation errors, for 8 groups of predictions from the smallest to the largest. They give the 80% ranges. | Validation |
| `outcome` | Only for `home_margin`, which gives a win chance: how often the said chances happen, the confusion of the winners and the ROC curve. | Test |

Every error is the MAE (mean absolute error) of the target.

**What the learning curves show.** With few rows the model learns them by heart: with 50 rows, the margin error is 8.28 on these rows and 14.34 on the validation season. The 2 errors come close as the rows grow, to 10.60 and 10.80. For the points of a player they are 4.58 and 4.57. The curves are flat after about 5,000 rows. So the models do not overfit, and more rows of the same features would not help. Better features could.

**Outliers.** An outlier here is a value more than 1.5 times the interquartile range outside the middle half of the train rows. We tested 2 common treatments with rolling seasons: 4 seasons for the margin and 5 for the players. We did this test before the margin model had the Elo rating, and with version 1 of the player model. The table shows the mean absolute error on the season after the train seasons, with all its rows:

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

The ridge penalty is 1, a constant of the ML service. We tested 7 penalties, from 0 to 10,000, on the first 19 inputs of the player model, with rolling seasons: each season is scored by a model that trains on the earlier seasons. The table holds the mean error of the seasons 2020-21 to 2024-25. The test season took no part.

| Penalty | Points | Rebounds | Assists | Minutes |
|---|---|---|---|---|
| 0 | 4.664 | 1.947 | 1.341 | 5.019 |
| 1 (used) | 4.664 | 1.947 | 1.341 | 5.019 |
| 100 | 4.664 | 1.947 | 1.341 | 5.019 |
| 1,000 | 4.664 | 1.948 | 1.341 | 5.021 |
| 10,000 | 4.669 | 1.952 | 1.343 | 5.046 |

The penalty changes nothing up to 1,000, because the train rows are many (more than 100,000) and the features are few (19 then, 25 now). So the app has no search for it. The error is also stable: the points error of the 5 seasons goes from 4.61 to 4.72.

## The Elo rating in the margin model

The margin model reads 16 inputs. One of them is `diff_elo`, the Elo rating of the home team minus the one of the away team ([DATA_GUIDE.md](DATA_GUIDE.md) defines it). We made this test before the model had `diff_missing` and `diff_impact`, so the tables compare 13 and 14 inputs. We chose it with 4 rolling seasons, all before the test season: each season is scored by a model that trains on the earlier seasons from 2019-20.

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

**Is the gain luck?** We compared the 2 saved versions on the same games, with 2,000 random draws of game days:

| Games | Change of the margin error (95% interval) | Change of the right winners (95% interval) |
|---|---|---|
| Test season 2025-26 | -0.120 (-0.201 to -0.035) | +1.0 points (-0.3 to +2.4) |
| 2026-27 so far | -0.366 (-0.740 to -0.027) | +5.0 points (-0.7 to +11.1) |

The lower margin error is clear in both seasons. The gain in right winners is not: both intervals hold 0.

## The missing players

**The problem.** The model counted too little for a missing star ([the test](DECISION_EVALUATION.md#the-rest-nights-and-plan-b)). It had 1 input for the players, `diff_plan`, the production of the usual rotation. This input says 2 things at the same time: how good the team is, and who is missing tonight. The margins and the Elo rating already know the first one, so the model gave `diff_plan` a small weight. The second one then got the same small weight.

**The input.** `diff_missing` is the recent production of the players who are `Out` or `Doubtful`, home minus away. It follows the rules of `diff_plan`: earlier games only, and 5 games in the season or more. Version 4 of `game_result` is the first one with this input. The app uses it.

Each season below uses models that saw only earlier seasons. The error is the mean absolute error of the margin, in points.

| Season | Error without the input | Error with it | Saved (95% interval) | Winners without | Winners with |
|---|---|---|---|---|---|
| 2021-22 | 11.20 | 11.16 | 0.04 (-0.01 to 0.10) | 64.0% | 64.7% |
| 2022-23 | 10.18 | 10.11 | 0.08 (0.02 to 0.14) | 63.2% | 63.9% |
| 2023-24 | 10.96 | 10.86 | 0.10 (0.03 to 0.17) | 65.6% | 65.8% |
| 2024-25 | 10.93 | 10.82 | 0.11 (0.04 to 0.18) | 67.0% | 67.7% |
| These 4 seasons | 10.82 | 10.74 | 0.08 (0.05 to 0.12) | 64.9% | 65.5% |
| 2025-26, the test season | 11.34 | 11.26 | 0.08 (0.01 to 0.16) | 68.0% | 68.5% |

In the first 4 seasons, the model put a team without its star 2.5 points too high on average. With the input, this falls to 1.2 points. We chose the input on these 4 seasons and scored the test season once.

On the 160 games of 2026-27 so far, the error goes from 11.84 to 11.82 points. The right winners go from 111 to 110 games. So these games show no clear change.

**What it changes in the app.** The weight of `diff_plan` falls from 0.057 to 0.025 points for 1 unit of production, and `diff_missing` gets -0.043. So the app now separates 2 questions:

- **Who can play?** This matters more than before. A lock **Out** has the full price of the player. For Boston against Miami, the win chance without Jaylen Brown falls by 6.7 points. It fell by 2.9 before.
- **Who plays how long?** This matters less than before. A change of minutes moves the win chance less than half as much, and so does a trade.

**What is left.** The price of a missing star is still too low. In 98 games of 2025-26, the model predicts a loss of 2.0 points and the teams lost 4.5. Read [the price of an absence](DECISION_EVALUATION.md#the-rest-nights-and-plan-b).

**What we tried and did not use.** Does the defence or the impact of the missing players say more? We built the same input with other numbers and scored it on 4,914 games of 2021-22 to 2024-25. Each season used only earlier seasons. The error with `diff_missing` is 10.735 points. The table shows what each extra input saves beyond that:

| Extra input, for the missing players | Error saved (95% interval) |
|---|---|
| Plus-minus, last 10 games | +0.001 (-0.004 to 0.007) |
| Blocks | +0.001 (-0.002 to 0.004) |
| Steals and blocks | -0.001 (-0.005 to 0.003) |
| Minutes | -0.001 (-0.005 to 0.004) |
| Plus-minus, last 40 games | -0.001 (-0.005 to 0.002) |
| Steals | -0.002 (-0.005 to 0.001) |
| Rebounds | -0.002 (-0.004 to 0.000) |
| Turnovers | -0.007 (-0.014 to 0.000) |

No input helps: the best one saves 0.001 points, and each interval holds 0. So the model has only the production. This was a quick test and its script is not in the repository.

Then we asked when a player is missing, and how old the training games are. The results of a team already hold a player who is out for weeks, but not one who drops out today. We used the same 4 seasons and the same error, 10.735:

| Change | Error saved (95% interval) | Points too high without the star |
|---|---|---|
| The model of the app | - | 1.16 |
| 1 price for a new absence and 1 for an old one | +0.003 (-0.000 to 0.006) | 1.16 |
| Add the players who return after an absence | -0.007 (-0.024 to 0.011) | 1.12 |
| A higher price for the best players: production above 15 | -0.001 (-0.009 to 0.006) | 1.14 |
| 1 fixed price for the star | -0.008 (-0.014 to -0.001) | 1.46 |
| Older seasons count less: x 0.7 for each season | +0.005 (-0.003 to 0.013) | 0.98 |
| Older seasons count less: x 0.5 for each season | +0.004 (-0.010 to 0.019) | 0.85 |
| Train without 2019-20 | -0.014 (-0.037 to 0.010) | 0.58 |

No change lowers the error clearly, so the model stays the same. The last row shows where the low price comes from. Fitted on 1 season at a time, 1 unit of missing production costs 0.00 points in 2019-20 and 0.04 to 0.06 in each of the 5 seasons after it. We do not know why. Without 2019-20 the price of a star is closer to the real one, but the error over all the games is a little higher. These were quick tests too, and their scripts are not in the repository.

**To update your copy.** The input is a new column, so read [the steps in the data guide](DATA_GUIDE.md#the-column-diff_missing).

Run the study with `python src/study_missing_players.py` from `backend/`. It takes about 10 seconds, saves `backend/evidence/missing_players.json` and changes no table. We made it before the model had `diff_impact`, so the study reads that input too when you run it now.

## The impact of the squad

**The problem.** The model forgot the players between seasons. `diff_plan` and `diff_missing` need 5 games of the season, and the Elo rating follows the team and not its players.

**The input.** `diff_impact` says how the score moves with the squad on court, in points for each game, home minus away:

1. Take the plus-minus (points scored minus points allowed with him on court) of each player, this season and last season. Last season counts half.
2. Add 500 minutes of a weak bench player, who loses 1.5 points in 48 minutes. So a few lucky games do not make a star.
3. Take the 10 players with the most recent minutes, and weight each one by his minutes.

It uses earlier games only. It counts the reported players too, on purpose. `diff_impact` says how good the squad is, and `diff_missing` says who is out tonight. So the choices of the coach never move it, and the rules of the plan stay the same.

Each season below uses models that saw only earlier seasons. A log loss is better when it is lower.

| Season | Error without it | Error with it | Saved | Log loss saved |
|---|---|---|---|---|
| 2021-22 | 11.156 | 11.091 | 0.065 | 0.0048 |
| 2022-23 | 10.106 | 10.016 | 0.090 | 0.0054 |
| 2023-24 | 10.858 | 10.849 | 0.009 | 0.0030 |
| 2024-25 | 10.822 | 10.799 | 0.023 | 0.0044 |
| These 4 seasons (95% interval) | 10.735 | 10.689 | 0.047 (0.005 to 0.089) | 0.0044 (0.0021 to 0.0068) |

The right winners go from 65.5% to 66.0%.

**Is the gain luck?** We tried 43 inputs or groups of inputs on these seasons, so the best ones could win by chance. We compared each gain with the largest gain that chance gives over all of them. The gain in log loss stays clear (p = 0.004). The gain in points alone does not (p = 0.16). So the input gives better win chances, and the evidence for a smaller error in points is weak. The list is in `reports/game_models/input_candidates.csv`. That search was a quick test and its script is not in the repository.

**The later seasons.** We scored the choice once on the test season:

| Games | Error without it | Error with it | Saved (95% interval) | Right winners | Log loss |
|---|---|---|---|---|---|
| Test season 2025-26, 1,230 games | 11.256 | 11.204 | 0.052 (-0.025 to 0.132) | 68.5% to 68.9% | 0.5945 to 0.5918 |
| 2026-27 so far, 160 games | 11.825 | 11.908 | -0.083 (-0.416 to 0.324) | 68.8% to 68.8% | 0.5990 to 0.6025 |

The test season points the same way, but its interval holds 0. The 160 games of 2026-27 point the other way, and they are too few to say.

**What it changes in the app.**

- 1 point of squad impact is worth 1.17 points of margin.
- The weight of `diff_plan` falls from 0.025 to 0.016, so a change of minutes or a trade moves the win chance about a third less.
- The price of a missing player stays: `diff_missing` keeps -0.043. For Boston against Miami, the win chance without Jaylen Brown falls by 6.0 points. It fell by 6.6 before.
- The app shows 1 reason, "Strength this season and last". It adds the impact, the Elo rating and the results of last season, because they repeat each other.

**A stronger input that we did not use.** The same idea without the reported players, plus a box score rating of each player, saves 0.110 points (0.050 to 0.171) and stays clear after the correction (p = 0.005). It turns the weight of `diff_plan` negative, so the app would punish a coach for a more productive plan. To use it, the plan, the trades and the rest nights need a new price for each player.

**To update your copy.** The input is a new column, so read [the steps in the data guide](DATA_GUIDE.md#the-column-diff_impact).

## Why a linear model

We compared 12 families for the home margin and 2 blends. Each season from 2021-22 to 2024-25 is scored by models of the earlier seasons. Each family chooses its settings again for each scored season, on rolling seasons inside its train rows. So the scored season never helps to choose them. In total we tried 43 settings.

| Method | Error on the train rows | Error on the 4 seasons | Against the linear model (95% interval) | Seasons better |
|---|---|---|---|---|
| **Linear regression (used)** | 10.61 | **10.689** | - | - |
| Huber, a loss that outliers move less | 10.60 | 10.692 | -0.004 (-0.018 to 0.010) | 1 of 4 |
| Ridge | 10.61 | 10.693 | -0.004 (-0.020 to 0.011) | 3 of 4 |
| Support vectors | 10.55 | 10.698 | -0.009 (-0.041 to 0.022) | 1 of 4 |
| Elastic net | 10.62 | 10.702 | -0.013 (-0.033 to 0.007) | 2 of 4 |
| Lasso | 10.62 | 10.704 | -0.016 (-0.034 to 0.002) | 1 of 4 |
| Stacking of linear, forest and boosting | | 10.723 | -0.035 (-0.058 to -0.013) | 0 of 4 |
| Mean of linear, forest and boosting | | 10.746 | -0.057 (-0.095 to -0.023) | 0 of 4 |
| Neural network, 16 units | 10.65 | 10.795 | -0.107 (-0.157 to -0.057) | 0 of 4 |
| Squares and products of the inputs | 10.60 | 10.805 | -0.116 (-0.165 to -0.065) | 0 of 4 |
| Gradient boosting | 10.50 | 10.820 | -0.131 (-0.189 to -0.076) | 0 of 4 |
| Random forest (bagging) | 10.20 | 10.838 | -0.149 (-0.208 to -0.095) | 0 of 4 |
| k nearest neighbours | 10.68 | 10.873 | -0.184 (-0.251 to -0.119) | 0 of 4 |
| Decision tree | 10.70 | 10.976 | -0.287 (-0.370 to -0.206) | 0 of 4 |

- **Bias and variance.** The random forest fits the train rows best (10.20) and loses 0.64 points on new games. That is variance. The single tree is bad on both, so it is too simple: that is bias. The linear model loses only 0.08 points.
- **The limit is the game, not the method.** The 6 best families are within 0.02 points. The error between seasons goes from 10.0 to 11.1, a spread of 0.47.
- **The coach can read it.** A linear model gives each reason in points. The other families give no gain that would pay for losing this.

**Inputs that repeat each other.** The variance inflation factor says how well the other inputs predict an input. Above 10 is high. It is 309 for the games played of the 2 teams, 16 for the results of last season, 13.5 for `diff_impact`, 9 for Elo and 1.4 for `diff_plan`. The predictions stay stable, because ridge changes nothing. But you cannot read 1 of these weights alone. So the app adds them up in groups.

**From the margin to the chance.** The app uses a normal curve with the spread of the errors of the last season. We compared 5 ways on the same 4 seasons:

| Way | Log loss | Brier score | ECE |
|---|---|---|---|
| Normal, errors of the last season (used) | 0.6155 | 0.2137 | 0.021 |
| Normal, errors of every earlier season | 0.6159 | 0.2139 | 0.023 |
| Student t, with fatter tails | 0.6151 | 0.2135 | 0.016 |
| Platt | 0.6163 | 0.2141 | 0.018 |
| Isotonic | 0.6200 | 0.2153 | 0.025 |

The Brier score is the mean squared error of the chances. The ECE (expected calibration error) is the mean gap between the said chance and what happened. Student t saves 0.0005 of log loss (0.0001 to 0.0009). That is clear but too small to matter to a coach, so we keep the normal curve.

**Precision and recall.** At a chance of 50%, a said home win comes true in 67.2% of the games (precision). The model finds 75.2% of the home wins (recall), and the F1 score is 0.710. For the away wins, precision is 64.0% and recall is 54.6%. So the model says the home team too often. The area under the ROC curve is 0.712 and the one under the precision and recall curve is 0.743.

**Run it again.** Export the table from the repository root, then run the study in the root `.venv`. It takes about 2 minutes:

```bash
docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "COPY game_features TO STDOUT CSV HEADER"' > game_features.csv
python scripts/study_game_models.py game_features.csv reports/game_models_new
```

The results of this page are in `reports/game_models/metrics.json`.

## The player model

The model predicts the points, rebounds, assists and minutes of a player who plays. Version 1 had 19 inputs, the plain averages of his last 5 and 10 games. Its points error was 4.66, and a simple average that counts recent games more had 4.64. So version 1 lost to a simple rule. The new version has 25 inputs and beats both.

### What it reads

- **Decayed averages (15 inputs):** the points, rebounds, assists, shots taken and minutes of all his earlier games, also of other seasons. A game loses half of its weight after 3, 12 or 50 games. The 3 speeds give his recent form, his usual level and his long level.
- **Who can play tonight (6 inputs):** `minutes_scale` is 240 divided by the usual minutes of the players of his team who can play. It is above 1 when team mates are missing. The other 5 are his usual statistics times `minutes_scale`.
- **The rest (4 inputs):** the minutes of his last game, home, rest days and the number of earlier games this season (10 at most).

The rule of who can play is the rule of the app. A player listed `Out` or `Doubtful` does not play. A player who is not on the report and missed 2 games in a row does not play either. The table never looks at who really played. The third leakage check builds these inputs again for 1 day of the test season.

### How much it gains

Each season is scored by a model that learned only from earlier seasons. The first 2 columns of errors are the mean of 2020-21 to 2024-25 (112,990 player games). We chose everything on them. Then we scored the test season once (23,802 player games).

| Model or rule | Points error (MAE) | Points RMSE | Test season: points error |
|---|---|---|---|
| Average of the last 10 games | 4.709 | 6.182 | 4.671 |
| Best simple rule: a game counts half after 6 games | 4.639 | 6.068 | 4.615 |
| Version 1: ridge, 19 inputs | 4.664 | 6.093 | 4.633 |
| Ridge, decayed averages only | 4.608 | 6.002 | not run |
| **Ridge, 25 inputs (used)** | **4.572** | **5.965** | **4.534** |

The new inputs lower the error in each of the 5 seasons and for each target. The table shows the error saved, with the 95% interval from random draws of game days:

| Error saved against | Points | Rebounds | Assists | Minutes |
|---|---|---|---|---|
| Version 1, 5 seasons | 0.092 (0.085 to 0.100) | 0.049 (0.046 to 0.053) | 0.026 (0.024 to 0.029) | 0.210 (0.195 to 0.227) |
| Version 1, test season | 0.099 (0.078 to 0.123) | 0.056 (0.048 to 0.064) | 0.028 (0.024 to 0.033) | 0.207 (0.163 to 0.268) |
| Last 10 games, test season | 0.137 (0.108 to 0.171) | 0.063 (0.053 to 0.073) | 0.037 (0.031 to 0.044) | 0.325 (0.267 to 0.404) |
| Best simple rule, test season | 0.081 (0.059 to 0.109) | 0.032 (0.024 to 0.040) | 0.017 (0.013 to 0.021) | 0.276 (0.222 to 0.353) |

For the minutes, the best simple rule counts half after 3 games. Its error is 4.87 in the test season, against 4.72 for the model.

The gain is clear but small: 2.9% of the points error against the last 10 games, and 1.7% against the best simple rule. It is large where the coach needs it. In the 1,672 player games with many missing team mates (`minutes_scale` above 1.3), version 1 predicted 5.5 minutes and 3.2 points too few. The new version predicts 0.2 minutes and 0.3 points too few. In the test season, 252 games, the gap in points goes from 4.2 to 1.1.

On the 1,432 player games of 2026-27 so far, no choice was ever made. The points error there is 4.72, against 4.92 for the best simple rule (interval of the difference: -0.23 to -0.16).

### Where the error comes from

We gave the model facts that nobody knows before the game. The table shows the points error of the same 5 seasons:

| What we know | Points error |
|---|---|
| The model | 4.57 |
| His level, also from the 10 games after this one, with the minutes of the model | 4.60 |
| His real minutes tonight, with the model for the rest | 3.76 |
| His real minutes, and his level also from later games | 3.78 |

- **His level is not the problem.** The later games of a player do not help. The model already knows how good he is.
- **The minutes cost 0.82 points of error.** Fouls, blowouts and choices of the coach decide them during the game.
- **About 3.75 points are the luck of 1 night.** This is 82% of the error, and it stays even with the real minutes. So a model with this data has little left to win.

Starters (28 usual minutes or more) have a larger error, 5.7 points. Players with 18 minutes or fewer have 3.5.

### What we tried and did not use

We compared 5 simple rules and about 45 models. These ones use the same 25 inputs:

| Model | Points error (MAE) | Points RMSE |
|---|---|---|
| Ridge (used) | 4.572 | 5.965 |
| Elastic net | 4.575 | 5.968 |
| Lasso | 4.576 | 5.970 |
| Gradient boosting | 4.586 | 5.978 |
| 2 stages: minutes times points per minute | 4.601 | 5.996 |
| Random forest | 4.603 | 5.994 |
| Gradient boosting on the absolute error | 4.546 | 6.022 |

- **Gradient boosting on the absolute error** has the lowest MAE, but it predicts the middle night (the median) and not the average night. Its RMSE is higher. The plan adds the production of players, so it needs the average. We keep ridge.
- **More inputs did not help.** We added the opponent (points allowed, also by position), the Elo ratings, who started the last games and the status of the player. Each group changed the points error by 0.001 or less. These were quick tests and their scripts are not in the repository.

Run the study with `python scripts/study_player_model.py`. The results are in `reports/player_model/results.json`.

### The 80% range

The app shows a range that should hold the real number 8 times out of 10. The first rule used 1 width for every player. It was right on average (81%) and wrong for the best players: for the highest quarter of the predictions it held 67% of the points and 59% of the assists.

The new rule gives each prediction the errors of the predictions of the same size (`error_groups`). We learned the errors on 1 season and scored the next one, from 2021-22 to 2024-25:

| Statistic | First rule: all, highest quarter | New rule: all, highest quarter |
|---|---|---|
| Points | 81%, 67% | 80%, 80% |
| Rebounds | 81%, 66% | 80%, 80% |
| Assists | 81%, 59% | 80%, 80% |
| Minutes | 80%, 88% | 80%, 80% |

The saved model gives the same picture on the test season: for the highest quarter, the points go from 69% to 81% and the assists from 61% to 81%. The range of a star is now wider, and the range of a bench player is narrower. A version without `error_groups` keeps the first rule.

**To update your copy.** The inputs are new columns, so read [the steps in the data guide](DATA_GUIDE.md#the-new-columns-of-the-player-features).

## Player roles

A role says how a player plays, not how good he is. The model `player_roles` learns the roles from real games, with no labels (unsupervised learning). No plan and no prediction uses a role.

**How it learns.** Each player and season with 500 or more minutes gives 1 profile: shots, rebounds, assists, steals, blocks and turnovers for 36 minutes, the share of the shots from 3, and the free throws for each shot. K-means puts the z-scores of the profiles in 3 groups. The saved model learns from 2020-21 to 2024-25, which is 1,818 profiles. PCA (principal component analysis) gives a map with 2 axes, which hold 34% and 29% of the variance.

**The names.** The backend names each group from its centre: the most rebounds and blocks, then the most assists, then the last one.

| Role | Share of the profiles | The centre, for 36 minutes |
|---|---|---|
| Creator | 29% | 20.5 points, 5.9 rebounds, 6.0 assists, 35% of the shots from 3 |
| Outside shooter | 51% | 14.5 points, 5.5 rebounds, 2.9 assists, 53% of the shots from 3 |
| Interior big | 19% | 15.8 points, 11.1 rebounds, 2.4 assists, 14% of the shots from 3, 1.7 blocks |

**The role of a player before a game.** The profile sums his games of this season and the last one, on days before the game. The role is the group with the nearest centre. A player with fewer than 200 of these minutes, or fewer than 4 predicted minutes, has no role.

**The scores of a version.** No right answer exists, so `validation` and `test` hold `kept_role`, the share of the players who keep their role in the next season, and `kept_role_by_chance`. The saved version keeps 85% in 2024-25 and 85% in 2025-26. Chance gives 38%.

### How we chose the groups

`scripts/study_player_roles.py` made these numbers, in `reports/player_roles/metrics.json`. It compares 3 methods with 2 to 8 groups (21 candidates) on the 1,814 profiles of 2020-21 to 2024-25. The rule, fixed before the run: the best silhouette from 3 groups up, among the ones with an adjusted Rand index of 0.8 or more between 2 random halves of the players. An index of 1 means the same groups, and 0 means chance. With 2 groups, the method only splits the big men from the others.

| Method, groups | Silhouette | Rand index between halves |
|---|---|---|
| K-means, 2 | 0.294 | 0.93 |
| **K-means, 3** | **0.265** | **0.90** |
| K-means, 4 | 0.235 | 0.82 |
| K-means, 5 | 0.176 | 0.60 |
| Agglomerative, 3 | 0.234 | 0.67 |
| Gaussian mixture, 3 | 0.208 | 0.67 |

- **The groups are more than chance, but they overlap.** The silhouette of 0.265 is low. Random normal data with the same correlations gives 0.177, and never more than 0.180 in 20 draws. DBSCAN finds 1 big group at the larger distances, so most players sit close to other groups, with no gap between them.
- **The scale decides the answer.** Without scaling, the shots and the rebounds make 81% of the distance, and the groups change a lot (index 0.31 with the z-score groups).
- **The roles last.** Two models learned 1 season apart agree (index 0.94 to 0.99).
- **The fixed rules make weaker groups.** Their silhouette is 0.133, and their index with the learned roles is 0.52.

### Do the roles help to replace a missing player?

We found no proof that they do. When a player with 24 or more usual minutes misses a game, his teammates take his minutes. We predicted the change of the minutes of each teammate who played, from his usual minutes and from the missing minutes of players like him. We compared 8 ways to say "like him". The gain is the drop of the mean absolute error when the learned role joins the position:

| Seasons | Games | Error with the position | Gain of the learned role (95% interval) | First pick right: gain (95% interval) |
|---|---|---|---|---|
| 2022-23 to 2024-25, rolling | 1,866 | 5.419 minutes | 0.013 (0.008 to 0.019) | 1.9 points (0.8 to 3.1) |
| 2025-26, scored once | 687 | 5.261 minutes | 0.007 (-0.003 to 0.018) | -0.9 points (-2.4 to 0.5) |

The gain is under 1 second of play for each teammate, and the test season does not confirm it. Alone, the position does as well as the learned role. With 4 or 5 groups, the rolling gain falls to 0.004 minutes. The roles describe the players. They do not choose a replacement.

The test has 3 limits. It shows what coaches did, not what was best. It leaves out the teammates who did not play. A new absence only counts in the first game that the player misses.

### The fixed rules

When no version of `player_roles` is active, the roles come from fixed rules on the predicted points, rebounds and assists for 36 minutes. The first rule that fits wins:

| Role | Rule |
|---|---|
| Creator | 5.5 or more assists |
| Interior big | 9.5 or more rebounds, or a center |
| Scoring wing | 19 or more points |
| Connector | Everybody else |

A player with fewer than 4 predicted minutes has no role.

### The route

`GET /season/{team_id}/games/{game_id}/roles` gives the players of both teams with 8 or more predicted minutes:

```
PlayerRoles {
  learned: boolean
  roles:   { role, centre: { points_per_36, rebounds_per_36, assists_per_36 } }[]
  players: { player_id, name, own_team: boolean, role, x, y }[]
}
```

`learned` is true for the learned roles and false for the fixed rules. `centre` is the mean of the predictions of the players with the role. A role with no player is not in the list. `x` and `y` place the players on a chart.

For the learned roles, `x` and `y` are the 2 axes of the map. `x` grows with the shots, the assists and the turnovers. `y` grows with the rebounds and the blocks, and falls with the shots from 3. For the fixed rules, with z the distance of a rate from the mean of these players, in standard deviations: `x` = (z points + z assists) / √2 and `y` = (z rebounds - z assists) / √2.

## The comparison models

3 models compare methods for the report. The planner reads only the coefficients of the starting fives. The Trust page (`/models`) shows each comparison in its group Predictions.

| Model | Tab | Candidates | The choice uses |
|---|---|---|---|
| `game_win` | Winner methods | Logistic regression (C of 0.1, 1 and 10), elastic net (C of 0.03 and 0.1), decision tree (3 and 4 levels), random forest, gradient boosting (L2 of 1 and 10), all with 46 inputs | Mean log loss of 4 rolling seasons, 2021-22 to 2024-25 |
| `player_production` | Player methods | Ridge (penalty 1 and 100), random forest and 2 simple rules: the mean of the last 10 games, and the average in which a game counts half after 6 games. The models read the inputs of `player_performance` and the columns of the 2 rules | Mean error on the validation season |
| `starting_fives` | Starting fives | Ridge on the players, or on the players and the whole fives (penalty 10, 100 and 1,000), and the mean home margin | Error (RMSE) of the margin on the validation season |

The choice never sees the test season. The winner then learns again from the train and the validation seasons.

These are the scores on the data of the app, from the training of 30 December 2026. The results of `game_win` and `starting_fives` equal the ones of the scripts in `reports/performance/metrics.json`. The scripts still use the old inputs of `player_production`:

| Model | Chosen | Test season | Best simple rule |
|---|---|---|---|
| `game_win` | Elastic net, C = 0.1 | Log loss 0.6017, right winner 68.1%, ROC AUC 0.732 | Elo: log loss 0.6080, right winner 67.8% |
| `player_production` | Ridge, penalty 1 | Error: points 4.534, rebounds 1.873, assists 1.338 | A game counts half after 6 games: 4.615, 1.904, 1.355 |
| `starting_fives` | Players only, penalty 100 | RMSE 15.50 points | Mean home margin: 16.41 points |

- **The 4 seasons that choose the winner method.** Each one is scored by models of the earlier seasons:

  | Best candidate of each family | Mean log loss | Spread of the seasons | Test: precision | Recall | F1 |
  |---|---|---|---|---|---|
  | Elastic net, C = 0.1 (chosen) | 0.6252 | 0.021 | 70.0% | 74.5% | 0.722 |
  | Logistic regression, C = 0.1 | 0.6260 | 0.021 | 69.2% | 73.6% | 0.714 |
  | Random forest | 0.6332 | 0.018 | 69.8% | 77.0% | 0.732 |
  | Gradient boosting, L2 = 10 | 0.6349 | 0.019 | 69.2% | 74.0% | 0.715 |
  | Decision tree, 3 levels | 0.6377 | 0.013 | 72.7% | 69.9% | 0.713 |
  | Elo alone | 0.6304 | | 67.7% | 80.4% | 0.735 |

  The first 2 differ by 0.0008, far less than the seasons differ. So the choice between them is nearly a tie. A tree alone does not beat Elo.
- **Random forest is ahead on the test season**, with a log loss of 0.5988 and 68.8% of the winners. It was behind in the 4 earlier seasons. We do not switch after we see the test. We had already seen the test scores of 6 of the 10 candidates, but the rule that chooses never reads them.
- **Starters are missing for most of 2021-22.** Only 1 game of that season has 5 different starters on each side. The model leaves the other 1,229 out.

### The starting fives in the plan

`LineupService` gives each player the points of margin that go with starting him. It uses only versions that learned from seasons before the game, so a game of 2024-25 or earlier gets no coefficients. The values go from -2.88 to +4.02 points. A player whom the model does not know has no value: 23% of the available players in our check of real games.

This is an association and not a cause. A good player often starts with other good players. `GET /lineup-coefficients` gives the highest and the lowest values with the names of the players.
