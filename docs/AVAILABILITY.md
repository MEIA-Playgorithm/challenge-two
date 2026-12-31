# The chance to play

A plan is only as good as its list of players. This guide explains how the app decides who can play tonight, why, and how well it works.

## Why the app needs a model

The injury report of the day before does not name every absence. It also names players who then play. The first versions of the app used 2 rules:

1. A player listed `Out` or `Doubtful` does not play.
2. A player who is not on the report and missed 2 games in a row does not play.

The rules know only 2 facts, and each answer is yes or no. A model can use more facts, and it says how sure it is.

## What the model does

The model `player_availability` is a classifier. For each listed player, it gives the chance that he plays tonight. It uses only what is known the day before:

- **The injury report:** his status, the reason (illness, rest or the development league) and whether he is not on it.
- **His last games:** the games in a row that he missed, with and without a report, and the share of the last 10 games and of the season that he played.
- **His role:** his recent minutes and his minutes in the last game.
- **A change:** he was in doubt for the last game, or he has just left the report.

**The app counts on a player from a chance of 60%.** A player listed `Out` never counts. The planner and the win model use the same answer. Before, they could disagree about 1 player. The coach can change it with the locks **Can play** and **Out**.

The model learns from the players with 12 or more recent minutes, because they decide the plan. Each season has its own model, which saw only earlier seasons. The preparation stores the chances in the table `play_chances`.

## How we chose the method

We compared 10 candidates on 4 seasons, 2021-22 to 2024-25. Each season is scored by models of the earlier seasons. The log loss is the measure, because the app needs a good chance and not only a yes or no. Lower is better.

| Method, best setting | Log loss, 4 seasons | Log loss, test season 2025-26 |
|---|---|---|
| **Gradient boosting (used)** | **0.244** | **0.235** |
| Random forest | 0.245 | 0.236 |
| Logistic regression | 0.258 | 0.249 |
| Elastic net | 0.258 | 0.249 |
| Decision tree, 4 levels | 0.268 | 0.265 |
| Simple rule: a table of the status and the missed games | 0.277 | 0.268 |
| Simple rule: the same chance for everybody | 0.591 | 0.610 |

Here the ensembles of trees win. In [the win model](MODELS.md#why-a-linear-model) they lose. The reason is the kind of problem. Who plays depends on combinations, such as "not on the report, but missed 3 games". It also has many more rows: 142,241 here.

## How good it is

These are the scores on the test season, for 31,759 cases of a player before a game. The choice was already made.

| Measure | Model | Table of status and missed games |
|---|---|---|
| Right answer at 50% | 90.2% | 90.0% |
| Precision: he plays when we say so | 90.6% | 89.2% |
| Recall: we find the ones who play | 96.1% | 97.6% |
| F1 score | 0.933 | 0.932 |
| Area under the ROC curve | 0.950 | 0.908 |

**As a yes or no, the model is hardly better than the table.** Most players are easy cases. Its gain is in the chance itself: it orders the players in doubt much better. The chances are also honest: the mean gap between the said chance and what happened is 1.4 points of percent.

**What matters most** is the status `Out`, then the games missed in a row, then a player who is not on the report.

## What it gives to the plan

A better score does not prove a better plan. So we planned 254 games of 2022-23 to 2024-25 with each limit. A planned player who did not play gives nothing. The value is the real production per minute of that night, against the plan with the 2 rules.

| Who counts | Change in production (95% interval) | Minutes given to absent players | Regulars left out who played, for each game |
|---|---|---|---|
| The 2 rules | - | 6.8% | 0.2 |
| Chance of 50% or more | 0.6 (-0.1 to 1.2) | 6.4% | 0.3 |
| **Chance of 60% or more (used)** | **3.4 (2.0 to 4.9)** | 4.2% | 0.6 |
| Chance of 70% or more | 3.0 (1.5 to 4.5) | 4.1% | 0.8 |
| Chance of 80% or more | 2.7 (1.0 to 4.3) | 3.7% | 1.0 |
| Chance of 90% or more | 1.4 (-0.3 to 3.2) | 3.6% | 1.5 |
| A coach who knows who plays | 12.6 (10.7 to 14.8) | 0% | 0 |

- **The test season confirms it.** On 120 games of 2025-26, the gain is 3.1 (0.5 to 5.9).
- **The model finds about a quarter of what is possible.** The last row is the most that perfect knowledge could give.
- **It makes 1 mistake more often.** It leaves out more regulars who then play. The gain above already counts these mistakes.

## When few players are left

The classifier looks at 1 player at a time. It does not see that his teammates are out. In 10 of the 2,460 team games of 2025-26, fewer than 7 players had a chance of 60%, so there was no plan. 4 of them were the last game of a season.

**With fewer than 8 players left, the app also counts on the next most likely ones, until it has 8.** A player listed `Out` never counts. We measured it on the seasons before the test season:

| Smallest squad | Players added, 2020-21 to 2024-25 | The model said | They played |
|---|---|---|---|
| 7 | 86 | 52% | 78% |
| **8 (used)** | **315** | **52%** | **72%** |
| 9 | 1,578 | 52% | 64% |

We chose 8. A plan then exists in all of these games, and the added players still play far more often than the model says. In 2025-26, the app adds 42 players in 29 team games, and 71% of them played. When they play, they get about 24 minutes.

The rule changes the plan and the lists of players. It does not change the inputs of the win model, so in these few games the 2 can count on different players. We scored the decisions again with this rule (`evaluate.py`), and 1 of the 60 plans changed. The other studies ran before it.

## What it gives to the win chance

Almost nothing. On 4,914 games, the error of the margin goes from 10.619 with the report alone to 10.593. It saves 0.026 points, and the interval holds 0 (-0.021 to 0.076). On the test season the error is 11.176, against 11.137 with the report alone. That is 0.039 points worse (0.121 worse to 0.039 better).

We use the model there too, for 1 reason: the plan and the win chance must count on the same players.

## Proof that it does not see the future

We took 12 random days of 2025-26 and erased every box score of that day and later. Then we built the inputs again. All the inputs of 3,271 players stayed the same, and so did the value of the 2 teams in 94 games. As a control, we also erased the week before, and then the inputs changed. The first game of a season is not in this test: it takes the names of the players from the list of that game, with no minutes and no result.

## Limits

- **A late change stays unknown.** The model does not see news of the day of the game.
- **A player with no recent game has no chance from the model.** The 2 rules decide for him.
- **The first season of the data has no chances,** because no earlier season can teach the model.
- **The same seasons chose the method and the limit.** The test season is the clean check.

## Run it again

| Command, from `backend/` | What it does |
|---|---|
| `python src/train.py` | Trains and scores `player_availability` with the other models |
| `python src/study_availability.py` | Tests each limit, in about 7 minutes, and saves `backend/evidence/availability.json` |
| `python src/study_no_future.py` | Erases the results of 12 days and builds the inputs again, in less than 1 minute. It saves `backend/evidence/no_future.json` |
| `python src/study_short_squad.py` | Tests the smallest squad, in some seconds, and saves `backend/evidence/short_squad.json` |

The code is in `src/features/availability_features.py` (the inputs) and `src/ai/training/play_classifier.py` (the model).
