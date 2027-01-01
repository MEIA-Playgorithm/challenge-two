# The chance to play

A plan is only as good as its list of players. This guide explains how the app decides who can play tonight, why, and how well it works.

## Why the app needs a model

The injury report of the day before does not name every absence. It also names players who then play. The first versions of the app used 2 rules:

1. A player listed `Out` or `Doubtful` does not play.
2. A player who is not on the report and missed 2 games in a row does not play.

The rules know only 2 facts, and each answer is yes or no. A model can use more facts, and it says how sure it is.

## What the model does

The model `player_availability` is a classifier. For each listed player, it gives the chance that he plays tonight. It uses only what is known the day before:

- **The injury report (4 inputs):** his status, if the reason is the same as in the last report, if the team saves him, and his last report before the last game.
- **How often such a report plays (4 inputs):** in the league, for him, for his team, and on the second of 2 days in a row.
- **His last games (9 inputs):** for example the games in a row that he missed or played, and the share of the season that he played.
- **His minutes (4 inputs):** in the last game, in the last 3 games, in the season and in the last 7 days.
- **His team (6 inputs):** the players who are not out, the rest days, and how far the team is from places 6 and 10 of the table.

The model has 27 inputs. Until 31 December 2026 it had 18. The table `play_rows` holds them, and the training and the app read the same rows.

**The app counts on a player from a chance of 60%.** A player listed `Out` never counts. The planner and the win model use the same answer. Before, they could disagree about 1 player. The coach can change it with the locks **Can play** and **Out**.

The model learns from the players with 12 or more recent minutes, because they decide the plan. Each season has its own model, which saw only earlier seasons. The preparation stores the chances in the table `play_chances`.

## How we chose the method

We compared 11 candidates on 4 seasons, 2021-22 to 2024-25. Each season is scored by models of the earlier seasons. The log loss is the measure, because the app needs a good chance and not only a yes or no. Lower is better.

| Method, best setting | Log loss, 4 seasons | Log loss, test season 2025-26 |
|---|---|---|
| **Gradient boosting, 5 questions deep (used)** | **0.229** | **0.216** |
| Gradient boosting, 3 questions deep | 0.234 | 0.223 |
| Random forest | 0.235 | 0.224 |
| Logistic regression | 0.250 | 0.239 |
| Elastic net | 0.250 | 0.239 |
| Decision tree, 4 levels | 0.253 | 0.247 |
| Simple rule: a table of the status and the missed games | 0.277 | 0.268 |
| Simple rule: the same chance for everybody | 0.591 | 0.612 |

**The new inputs help.** On 2020-21 to 2024-25, the stored chances go from a log loss of 0.246 to 0.232. The model saves 0.014 (0.013 to 0.016) and is better in each of the 5 seasons. We took 27 of 77 inputs, because they keep 92% of the gain. On 2025-26 the saving is 0.020 (0.017 to 0.022). **This is not a clean test:** we had already scored this season with the larger set.

Here the ensembles of trees win. In [the win model](MODELS.md#why-a-linear-model) they lose. The reason is the kind of problem. Who plays depends on combinations, such as "not on the report, but missed 3 games". It also has many more rows: 142,241 here.

## How good it is

These are the scores on the test season, for 31,764 cases of a player before a game. The choice was already made.

| Measure | Model | Table of status and missed games |
|---|---|---|
| Right answer at 50% | 91.1% | 90.0% |
| Precision: he plays when we say so | 91.8% | 89.2% |
| Recall: we find the ones who play | 95.9% | 97.6% |
| F1 score | 0.938 | 0.932 |
| Area under the ROC curve | 0.958 | 0.908 |

**As a yes or no, the model is only a little better than the table.** Most players are easy cases. Its gain is in the chance itself: it orders the players in doubt much better. The chances are also honest: the mean gap between the said chance and what happened is 1.2 points of percent.

## What it gives to the plan

A better score does not prove a better plan. So we planned 264 games of 2022-23 to 2024-25 with each limit. A planned player who did not play gives nothing. The value is the real production per minute of that night, against the plan with the 2 rules.

| Who counts | Change in production (95% interval) | Minutes given to absent players | Regulars left out who played, for each game |
|---|---|---|---|
| The 2 rules | - | 6.3% | 0.2 |
| Chance of 50% or more | 1.3 (0.4 to 2.3) | 5.4% | 0.3 |
| **Chance of 60% or more (used)** | **2.4 (1.2 to 3.5)** | 4.5% | 0.6 |
| Chance of 70% or more | 2.6 (1.3 to 3.9) | 4.1% | 0.7 |
| Chance of 80% or more | 2.3 (0.9 to 3.8) | 3.9% | 0.9 |
| Chance of 90% or more | 1.7 (0.1 to 3.2) | 3.7% | 1.4 |
| A coach who knows who plays | 11.8 (10.0 to 13.8) | 0% | 0 |

- **The test season agrees.** On 120 games of 2025-26, the gain is 5.2 (3.1 to 7.4).
- **Limits of 60% and 70% are equal here.** We keep 60%, the one that we chose before.
- **The model finds about a fifth of what is possible.** The last row is the most that perfect knowledge could give.
- **It makes 1 mistake more often.** It leaves out more regulars who then play. The gain above already counts these mistakes.

## When few players are left

The classifier looks at 1 player at a time. It does not see that his teammates are out. With the first model, 10 of the 2,460 team games of 2025-26 had fewer than 7 players with a chance of 60%, so there was no plan. 4 of them were the last game of a season.

**With fewer than 8 players left, the app also counts on the next most likely ones, until it has 8.** A player listed `Out` never counts. We measured it on the seasons before the test season:

| Smallest squad | Players added, 2020-21 to 2024-25 | The model said | They played |
|---|---|---|---|
| 7 | 79 | 55% | 63% |
| **8 (used)** | **375** | **54%** | **65%** |
| 9 | 1,889 | 53% | 62% |

We chose 8. A plan then exists in all of these games, and the added players play more often than the model says. In 2025-26, the app adds 72 players in 48 team games, and 67% of them played. When they play, they get about 22 minutes.

The rule changes the plan and the lists of players. It does not change the inputs of the win model, so in these few games the 2 can count on different players.

## What it gives to the win chance

Almost nothing. On 4,914 games, the error of the margin goes from 10.619 with the report alone to 10.604. It saves 0.015 points, and the interval holds 0 (-0.028 to 0.057). On the test season the error is 11.167, against 11.137 with the report alone. That is 0.031 points worse (0.104 worse to 0.043 better).

We use the model there too, for 1 reason: the plan and the win chance must count on the same players.

## Proof that it does not see the future

We took 12 random days of 2025-26 and erased every box score, result and report of that day and later. Then we built the inputs again. All the inputs of 3,271 players stayed the same, and so did the value of the 2 teams in 94 games. As a control, we also erased the week before, and then the inputs changed. The first game of a season is not in this test: it takes the names of the players from the list of that game, with no minutes and no result.

## Limits

- **A late change stays unknown.** The model does not see news of the day of the game.
- **A player with no recent game has no chance from the model.** The 2 rules decide for him.
- **The first season of the data has no chances,** because no earlier season can teach the model.
- **The same seasons chose the method and the limit.** The test season is the clean check.

## Run it again

| Command, from `backend/` | What it does |
|---|---|
| `python src/train.py` | Trains and scores `player_availability` with the other models |
| `python src/study_availability.py` | Tests each limit, in about 10 minutes, and saves `backend/evidence/availability.json` |
| `python src/study_no_future.py` | Erases the results of 12 days and builds the inputs again, in about 1 minute. It saves `backend/evidence/no_future.json` |
| `python src/study_short_squad.py` | Tests the smallest squad, in some seconds, and saves `backend/evidence/short_squad.json` |

The code is in `src/features/availability_features.py` (the inputs) and `src/ai/training/play_classifier.py` (the model).
