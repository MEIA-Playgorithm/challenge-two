# Playgorithm spec, short version

**The app no longer follows this proposal.** For what it does today, read [Architecture](ARCHITECTURE.md).

Status: proposal of 14 December 2026. The team has not agreed it. [SPEC.md](SPEC.md) stays unchanged and holds the experiment tables, reasons and screen wireframes. When the team agrees this file, it replaces SPEC.md as the baseline.

This document says what we build and when an item is done. It does not describe the frontend layout, because we will replace the frontend. It does not assign owners.

## 0. Summary

Playgorithm is an NBA (National Basketball Association) decision support app. It replays the real 2025-26 season of one team. Before each game it predicts the result and the players. It then recommends the starting five, the minutes and the substitution order. At season level it gives the chance to reach a win target and scores a trade.

| User | Question | Answered by |
|---|---|---|
| Head coach | Who starts, and how many minutes does each player get? | Prediction models, coach priorities, genetic algorithm (GA) |
| Head coach | When does each player enter and leave? | Markov decision process (MDP) |
| General manager | Will we reach our win target? Is this trade worth it? | Season simulation, trade evaluator |
| Examiner | Can I trust the numbers? | Model evidence and data pages |

**Replay.** A replay point says how many games are played. Games before it show their real result. The next game is the one you plan. This lets us score predictions and decisions against what happened.

### Research questions

The report and this spec must ask the same questions. The current report (`latex/seccoes/metodologia.tex` on `origin/development`) asks 3 things we do not build. We propose these changes.

| Report asks today | We propose |
|---|---|
| 1. Which classifier gives the best win probabilities, against the home win rate and Elo? | Keep. |
| 2. Do regression models beat simple references for player production and the final margin of the starting five? | Keep player production. Drop the margin. |
| 3. Can we turn the estimates into a full rotation that respects the limits? | Keep. |
| 4. How does a genetic policy compare with the exact MDP solution, against a fixed order and a greedy policy? | Split: how close is the GA to the exact best plan, and does the MDP beat a fixed and a greedy order? |
| 5. How do we make multi-game plans with minute limits and measure the chance of a win target? | How likely is the team to reach a win target? Drop the multi-game minute plan. |

### Not built

Live tracking, shot charts, betting advice, salaries, draft scouting, login, a mobile app, tank or compete, lottery and playoff place chances, the 30-team simulation, live replan during a game, a roster-aware win model, robust plans, decision regret, score-state or foul scenarios, a parameters editor, a background job queue, and prediction of steals, blocks, turnovers or threes.

## 1. Scope

| Tier | Meaning | Deadline |
|---|---|---|
| P0 | The demo fails without it | 24 December (go or no-go) |
| P1 | Completes the product | 2 January (feature freeze) |
| P2 | Only after your P0 and P1 items | No date |

The [build list](#8-build-list) holds every item and its tier.

### Methods

| Method | Used for |
|---|---|
| Linear, ridge and logistic regression | Deployed predictions |
| Random forest and gradient boosting | Tuned comparison on the same folds. New. |
| K-means clustering with PCA (principal component analysis) | Player roles. New. |
| AHP (analytic hierarchy process) | Coach priorities as weights |
| Genetic algorithm | Starting five and minutes |
| Markov decision process | Substitution order |
| Monte Carlo simulation | Season wins |

A tree model replaces a linear model only when it beats it on both tuning folds by 0.002 log loss or 2% MAE (mean absolute error). This threshold is a proposal. `AGENTS.md` still says "2 algorithms", so the team must update it.

## 2. Data

The datasets stay.

| Source | Use |
|---|---|
| `kaggle_eoinamoore_historical_nba` | Games, team and player box scores, players, schedule |
| `sportsdataverse_injuries` | Official injury reports. Not in the app yet. |
| `kaggle_wyattowalsh`, `nathanlauga` | Cross-checks in the report |

Scope: regular season games from 2019-20 to 2025-26 (8,283 games). Play-by-play data is used only in offline experiments. No model or decision reads it.

The report counts 1,239,522 injury rows and SPEC.md counts 1,347,766. Check which is right before the draft.

### Splits

| Role | Seasons | Note |
|---|---|---|
| Train | 2019-20 to 2023-24 | 5,829 games |
| Validation | 2024-25 | 1,224 games in the scripts, 1,226 in the app. Say which one you use. |
| Test | 2025-26 | 1,230 games. We looked at it 9 times, so label every score "inspected". |
| Forward holdout | 160 games of 2026-27 | Scored once with a frozen specification. The only clean test. |

### Leakage rules

A test must prove each rule.

1. A feature for a game uses only games on earlier calendar days.
2. The win model reads injury reports published before 00:00 US Eastern of game day. The availability model reads reports up to 90 minutes before tip. The app shows the cutoff beside each prediction.
3. Imputers and scalers fit on training rows only, and refit inside each tuning fold.
4. Splits are by season. A random split appears only in the leakage test.
5. A player needs 5 earlier games this season for a model prediction. With fewer, the app shows the average of the last 10 played games and labels it "average".
6. Nothing about the predicted game reaches a prediction or a plan. This includes the list of its players. Only the review reads the box score.
7. Previous-season values come from complete seasons only.

The report says the injury time zones are not validated. We read them as US Eastern, which is an inference. Say this in the report.

### Known data faults

Found on 14 December. Not checked again for this document.

| Fault | Fix |
|---|---|
| The app drops the 2021-22 player rows, because `playerteamId` is blank (31,297 of 31,321 rows) | Take the team from the game and the home flag |
| The players of a game come from the box score of that same game | Use the [player list rule](#player-list-of-a-game) |
| The ML service reads the model file on every prediction | Keep the model in memory |
| An ML service error 400 becomes a backend error 500 | Return 422 with the reason |

### Player list of a game

List every player whose last game was for this team within 30 days. Add every player on the team injury report published before 00:00 US Eastern of game day. For the first game of a season, list the players with a game for this team in the previous season, plus that report.

## 3. Models

Every model follows these rules.

1. Tune on 2 folds: train before 2023 and validate on 2023-24, then train before 2024 and validate on 2024-25. Select by the mean.
2. Select by log loss or MAE, never by accuracy.
3. Write the grid down, tune once, then freeze.
4. Refit on train plus validation before the final test.
5. Report at least 2 baselines on the same rows.
6. Compare random forest and gradient boosting on the same folds and features.

| ID | Model | Target | Features | Baselines | Target score | Tier |
|---|---|---|---|---|---|---|
| M1 | `game_result` | Home team wins | Set C: 38 columns (score history, margin ratings, players Out, report flags, change in missing production). Exact names are in [SPEC.md section 4.3](SPEC.md#43-m1-game_result-the-win-chance). | Home win rate, Elo | Validation log loss at most 0.595 on 2024-25 (today 0.6155) | P0 |
| M4 | `availability` | Player plays (minutes above 0) | Today's 9 features, team game history, injury status | Base rate, today's 9-feature model | Test log loss at most 0.25 (today's features 0.434 on the new player list) | P0 |
| M2 | `player_minutes` | Minutes of a player who plays | Recent minutes, starts, rest, teammates Out, games with the new team | Last 10 games mean, season mean | MAE at least 5% below the last 10 mean (measured 4.74 against 5.04) | P1 |
| M3 | `player_performance` | Points, rebounds, assists | Weighted history, previous season, minutes, opponent, team and injuries | Last 10 average, today's 17-feature model | Points MAE at least 2% below the last 10 average (measured 4.54 against 4.67) | P1 |
| R1 | Player roles | None (clusters) | Per 36 minute stats of each player season, training seasons | None | Cluster count chosen by silhouette score, with a 2D PCA plot and a name for each role | P1 |

M1 uses logistic regression with C = 0.1, recency half-life 730 days and median imputation with missing flags. M2 and M3 use ridge regression. M4 uses logistic regression. M2 and M3 also give 80% ranges from residual quantiles (P1), with measured coverage between 76% and 84%.

If the M1 target is missed, ship Set B (46 features, log loss 0.603) and say why.

### When a model cannot answer

| Case | Behaviour |
|---|---|
| Player with no earlier game | Listed as "No earlier game" and left out of the plan |
| Player with 1 to 4 games this season | Last 10 average, labelled "average" |
| No injury report for a team | "No report" note. The model uses the report flag. |
| M1 missing | Win chance shows "Not trained" |
| M2 or M3 missing | Last 10 average for every player |
| M4 missing | Every player counts as 100% likely to play, and the screen says so |

### Win chance explanation (P0)

For each game show the 5 largest contributions to the win chance. A contribution is the coefficient times the scaled value of the feature, in log odds. This is exact for a logistic model.

### Season simulation (S1, P1)

Simulate the remaining games of the team 10,000 times with seed 42. Each run adds one random team strength shift. Choose the size of the shift on 2023-24 and report on 2024-25 at game 0, 30 and 55. Report how often the real final wins fall in the 90% range (80% to 98% expected) and the CRPS (continuous ranked probability score). Future games use empty injury features. Return the chance to reach a win target that the user sets. The app never shows the real final total.

### Evidence for each model (P0)

One evidence file per model holds:

1. Baselines and tree comparison rows, with block bootstrap intervals over game days.
2. The tuning table for both folds.
3. A calibration diagram and ECE (expected calibration error) for classifiers. Residual plots for regressors.
4. Confusion matrix, ROC and precision-recall points for classifiers.
5. Leakage tests: delete the results of the game day and later, then recompute. No feature may change. Do the same with injury reports. A shuffled target must give an AUC near 0.5. Show a random split against the season split.
6. Feature group ablation.
7. For M1, the forward holdout score with its interval. The frozen run scored log loss 0.581 and accuracy 0.694, and the interval against Elo includes zero.

### One command (P0)

One command goes from the raw datasets to prepared tables, trained models and evidence files. A fresh clone gives the same numbers with the same seed.

## 4. Decisions

### Coach priorities (AHP, P0)

The coach compares points, rebounds and assists in pairs, from 1 (equal) to 9. Normalise each column, then average each row to get the weights. A consistency ratio of 0.1 or more is rejected.

| Profile | Weights (points, rebounds, assists) |
|---|---|
| Scoring | 0.54, 0.16, 0.30 |
| Rebounding | 0.20, 0.60, 0.20 |
| Balanced (default) | 0.33, 0.33, 0.33 |
| Playmaking | 0.20, 0.20, 0.60 |
| Custom | Computed from the pairs |

Value per minute is the sum of weight times normalised rate, times the chance to play. The normalised rate is the predicted stat per minute divided by the league average of the training seasons. These weights replace the fixed weights 1.0, 1.2 and 1.5 in the code.

P2: combine the comparisons of up to 3 coaches by geometric mean (group decision).

### Game plan (GA, P0)

The GA copies how real teams vary. Only 2 rules are fixed, because they are rules of the game: 5 players on court and 240 team minutes. Everything else is a preference that data sets and the coach can change.

| Part | Rule |
|---|---|
| Choice per player | Bench, or 4 minutes to his cap in steps of 4, as starter or reserve |
| Rotation size | No limit. The value and the caps decide how many play. |
| Positions | No G, F or C slots. Any 5 players can start. Position is a label on screen only. |
| Lineup balance | A starting five pays a penalty when its predicted assists or rebounds fall below the 10th percentile of real NBA starting fives |
| Cap per player | The 90th percentile of his own minutes over this season and the last. The coach can raise or lower it. |
| Tired player | Played yesterday, or heavy recent load: the cap drops by 4 minutes. The coach can override. |
| Diminishing returns | Each extra 4-minute block is worth 4% less than the one before |
| Availability | Under 50% to play, a player starts only when locked as Starter |
| Locks | Free, Starter or Out. A player listed Out shows "Out (report)" and stays out of the plan. The coach can lock him as Starter. |
| Repair step | After crossover and mutation, move the plan back to 240 minutes and 5 starters |
| Settings | Population 50, 40 generations, tournament 3, 2 elites, mutation 0.10, seed 42. Return the best plan ever found. |

The caps, the 10th percentile and the size of the penalty are proposals. Test that plans look like real rotations: compare the number of players used and the top minutes with real games of 2024-25.

With the old fixed limits, the GA as built landed 6.0% below the exact best plan and 0.05% below with repair. The new rules need a new test. Get the exact best plan by trying every starting five and solving the minutes by dynamic programming. Done when the mean gap on 40 problems is under 1%, every plan has 240 minutes and 5 starters, and one plan takes under 2 seconds.

Also:

- Run 10 seeds and report mean, spread and share of feasible plans (P0).
- For each Questionable or Doubtful player, give a second plan without that player (P1).
- Plot the Scoring, Rebounding and Balanced plans on production against rest, and mark dominated plans (P1).
- P2: solve the straight-line version as a linear program and report shadow prices.

The plan cannot be built when there are more than 5 Starter locks, fewer than 5 players allowed to start, caps that sum to less than 240 minutes, or a Starter lock on a player without a prediction. Return the reason.

### Substitutions (MDP, P0)

| Part | Rule |
|---|---|
| Horizon | 12 blocks of 4 minutes |
| State | Block, blocks left per player this quarter, blocks in a row on court, previous lineup, context |
| Contexts | Balanced, playmaking, rebounding, shown as coach scenarios and not as forecasts. Persistence 0.6. |
| Reward | Value on court, minus 0.015 for each block already played, minus a substitution cost, minus the lineup balance penalty |
| Substitution cost | 0.15 / 30 times the mean value per game |
| Context bonus | 0.4 times (value under that profile minus value under Balanced) |
| Limit | 50,000 states. Over it, retry with 9 and then 8 players and name the dropped players. |

Fatigue and substitution cost are assumptions. Play-by-play data cannot measure them.

### Trade evaluator (P1)

The user picks players to send and players to receive. No salary check. Run the models and the GA before and after. Show both plans and the difference in plan value. Label every number "estimate". Reject a trade that leaves too few players to fill 240 minutes.

### Proof that the decisions help (P0)

| Question | Test |
|---|---|
| Is the GA plan good? | Plan value against 3 rules on 20 games: best 5 play most, equal minutes, predicted minutes |
| Is the GA stable? | 10 seeds |
| Does the plan help in reality? | Build the plan with data from the day before. Score it with real production per minute, shrunk as (production + 10 x predicted rate) / (minutes + 10). Compare with the minutes of the real coach, with a bootstrap interval. |
| Is the MDP better than a simple order? | MDP against a fixed order and a greedy order, 500 simulated games on 20 matches, same random numbers. Report the result whatever the sign. |

## 5. API contract

The frontend reads only the backend (port 8000). The backend reads the ML service (8001) and the decisions service (8002). The ML and decisions services know no basketball.

`+` marks a new field or route. Every other shape matches the code on 14 December, except the plan `limits` and `starters`, which drop the old fixed limits and slots. `?` after a type means the value can be null. Dates are `YYYY-MM-DD`.

**Errors.** Every error is `{detail: string}`. Status 404: unknown team, game, table or model. Status 422: invalid data or request body.

### Backend routes

| Route | Request | Response | Tier |
|---|---|---|---|
| `GET /health` | | `Health` | Built |
| `POST /preparation` | | `{tables: [{name, rows: int}]}` | Built |
| `GET /season/{team_id}/games` | | `TeamSeason` | Built |
| `GET /season/{team_id}/roster` | query `before: date` | `TeamRoster` | Built |
| `GET /season/{team_id}/players/{player_id}` | query `before: date`, `season: int` (optional) | `PlayerHistory` | Built |
| `GET /season/{team_id}/games/{game_id}/players` | | `GamePlayers` | Built, fields added |
| `GET /season/{team_id}/games/{game_id}/box-score` | | `GameBoxScore` | Built |
| `GET /season/{team_id}/win-chance/{game_id}` | | `WinChance` | Built, fields added |
| `GET /season/{team_id}/prediction-errors` | | `PredictionErrors` | Built, store the result |
| `GET /season/{team_id}/games/{game_id}/expected-wins` | + query `target: int?` | `ExpectedWins` | Built, fields added |
| `POST /season/{team_id}/games/{game_id}/plan` | `PlanRequest` | `PlanResult` | Built, fields added |
| `POST /season/{team_id}/games/{game_id}/substitutions` | `SubstitutionsRequest` | `SubstitutionsResult` | Built, fields added |
| `POST /training` | `TrainingSpec` | `ModelSummary` | Built |
| `GET /training/models` | | `[ModelSummary]` | Built |
| `GET /training/models/{name}` | | `ModelSummary` | Built |
| + `GET /training/models/{name}/evidence` | | `Evidence` | P0 |
| + `GET /priorities/profiles` | | `[Priorities]` | P0 |
| + `POST /priorities/ahp` | `AhpRequest` | `Priorities` | P0 |
| + `POST /trades/evaluate` | `TradeRequest` | `TradeResult` | P1 |
| + `GET /players/roles` | query `season_start: int` | `PlayerRoles` | P1 |
| `GET /data/catalogue` | | `[CatalogueSource]` | Built |
| `GET /data/{kind}` | `kind` is `raw`, `processed` or `features` | `[Table]` | Built |
| `GET /data/{kind}/{name}/summary` | | `TableSummary` | Built |
| `GET /data/{kind}/{name}/rows` | query `limit` 1 to 500 (default 50), `offset` | `TablePage` | Built |

### Shared types

```text
Lock     = "out" | "starter"
Locks    = {[player_id]: Lock}
Profile  = "scoring" | "rebounding" | "balanced" | "playmaking" | {points, rebounds, assists: float}
StatLine = {points, rebounds, assists: float}
Range    = {value, low, high: float}
```

### Season and health

```text
Health     = {status, version: string, + services: {ml, decisions, database: bool}, + models: {[name]: bool}}
TeamSeason = {season_start: int, team_id: string,
              games: [{game_id: string, date, home: bool, opponent_id: string, team_score, opponent_score: int}]}
TeamRoster = {season_start: int, team_id: string, before: date,
              players: [{player_id, name: string, position: string?, games, starts: int,
                         minutes, points, rebounds, assists: float, last_game_date: date}]}
```

### Predictions

```text
WinChance   = {game_id: string, home: bool, win_probability: float, technique: string,
               + cutoff: datetime, + drivers: [{feature, label: string, log_odds: float}]}
GamePlayers = {game_id, team_id: string, date, technique: string, players: [GamePlayer]}
GamePlayer  = {player_id, name, position: string, age, minutes, points, rebounds, assists: float?,
               fatigue: float, days_since_last_game: int?, form: float, availability: float,
               prediction: {points, rebounds, assists: float, source: "model" | "average"}?,
               spread: StatLine?,
               + status: string?, + status_reason: string?, + cutoff: datetime,
               + minutes_prediction: Range?, + ranges: {points, rebounds, assists: Range}?,
               + value_per_minute: float?, + role: string?}
GameBoxScore = {game_id, team_id: string,
                players: [{player_id, name: string, played: bool, minutes, points, rebounds, assists: float}]}
PredictionErrors = {team_id, game_result_technique, player_technique: string,
                    games: [{game_id: string, date, opponent_id: string, home: bool, win_chance: float,
                             won, correct: bool, log_loss, brier: float,
                             stats: {points, rebounds, assists: float, players: int},
                             availability: {hits, total, played: int}}]}
ExpectedWins = {wins_so_far, games_played, games_left: int,
                games: [{game_id: string, date, opponent_id: string, home: bool, win_chance: float}],
                mean, simulated_mean, std: float, interval: {low, high: int},
                distribution: [{wins: int, exact, simulated: float}], max_difference: float,
                actual_final_wins: int, simulations, seed: int, seconds: float,
                + sigma: float, + target_probability: float?}
```

`actual_final_wins` must never reach the screen. Remove it from the response in P0. With the strength shift the games are no longer independent, so `exact` then comes from the simulation only.

### Decisions

```text
PlanRequest = {locks: Locks, + profile: Profile, + rho: float, + seeds: 1 | 10, + availability_threshold: float,
               + max_minutes: {[player_id]: int}}
PlanResult  = {lock_error: string?,
               players: [{player_id, name, position: string, production, availability, predicted_minutes,
                          value_per_minute: float, tired, can_start: bool, + max_minutes: int}],
               plan: GamePlan?,
               limits: {total, step: int},
               + seeds: {mean, spread, feasible_share: float}?,
               + contingencies: [{player_id: string, plan: GamePlan, value_change: float}],
               + rule_plans: [{name: string, objective: float}]}
GamePlan    = {starters: [{player_id: string}], minutes: [{player_id: string, minutes: int}],
               objective: float, + balance_penalty: float, feasible: bool, seconds: float, history: [float]}

SubstitutionsRequest = {locks: Locks, + profile: Profile, + rho: float, + availability_threshold: float}
SubstitutionsResult  = {lock_error, error: string?, block_minutes, blocks: int, contexts: [string],
                        paths: [{context: string, lineups: [[player_id]]}],
                        expected_value: float, states: int, seconds: float,
                        + dropped_players: [player_id]}
```

### Priorities, trades and roles

```text
AhpRequest   = {pairs: [{a, b: "points" | "rebounds" | "assists", value: float}]}   # a is "value" times as important as b
Priorities   = {name: string, weights: {points, rebounds, assists: float}, cr: float, consistent: bool}
TradeRequest = {team_id: string, game_id: string, out: [player_id], in: [player_id], profile: Profile}
TradeResult  = {before: PlanResult, after: PlanResult, value_change: float}
PlayerRoles  = {roles: [{role: string, centre: {[stat]: float}}],
                players: [{player_id, name, role: string, x, y: float}]}
```

`value` in `AhpRequest` goes from 1/9 to 9.

### Models and data

```text
TrainingSpec = {name: string, data: string, target: [string], model: string, parameters: object}
ModelSummary = {name, table: string, features, target: [string], technique: string, parameters: object,
                task: string, split: {column: string, validation, test: float},
                rows: {[split]: int}, validation, test: {[metric]: float}}
Evidence     = {model: string,
                baselines: [{name: string, metrics: {[metric]: float}, gap_interval: [float, float]?}],
                tuning: [{parameters: object, fold_a, fold_b, mean: float}],
                calibration: {bins: [{predicted, observed: float, n: int}], ece: float}?,
                curves: {confusion: [[int]], roc: [[float, float]], pr: [[float, float]]}?,
                residuals: [{predicted, residual: float, date}]?,
                leakage: [{test: string, passed: bool, detail: string}],
                ablation: [{group: string, score: float}],
                coefficients: [{feature: string, value: float}]?,
                forward: {metrics: {[metric]: float}, games: int, frozen: object}?}

CatalogueSource = {name: string, size_bytes: int,
                   files: [{path: string, size_bytes, column_count: int, table: string?}]}
Table        = {name: string, columns: [{name, dtype: string}], file: string}   # file only for raw
TableSummary = {name: string, row_count: int, file: string,                     # file only for raw
                columns: [{name, dtype: string, missing_count: int, missing_share: float}]}
TablePage    = {name: string, total, limit, offset: int, columns: [string], rows: [[value?]]}
```

The data routes also report the injury audit: per season, games with a report, matched player ids and rows excluded at each cutoff (P0).

### ML service (port 8001)

| Route | Request and response |
|---|---|
| `POST /train` | `{name, table, features, target, technique, parameters, split}` gives `ModelSummary`. + options `sample_weight: column`, `imputer: "mean" or "median"`, `per_target: bool`. |
| `GET /models`, `GET /models/{name}` | `ModelSummary` |
| `POST /models/{name}/predict` | `{rows: [object]}` gives `{name, technique, target, predictions: [[float]]}` |
| + `POST /models/{name}/explain` | `{rows: [object]}` gives `{contributions: [[{feature, log_odds}]]}`. Linear models only. |

### Decisions service (port 8002)

`POST /genetic-algorithm` takes:

```text
{items:  [{name: string, options: [{name: string, value: float, uses: {[resource]: float}}]}],
 limits: [{resource: string, lower: float?, upper: float?}],
 settings: {population, generations, tournament, elites: int, mutation_rate, penalty: float,
            seed: int, + repair: bool}}
```

It gives `{choices: {[item]: option}, objective: float, feasible: bool, history: [float], seconds: float}`.

## 6. What the frontend must answer

Layout, colours and components are open. Each view reads the routes above and computes no model value itself.

| View | Must answer | Done when |
|---|---|---|
| Home | Which team, which replay point, are the services and models ready? | The replay point survives a reload. A stopped service shows as offline. |
| Season | What happened so far? What is the next game? | No result after the replay point is visible. Restart asks to confirm. |
| Roster | Who played for this team before the replay point? | Real averages only, no later game |
| Errors | How good were the predictions so far? | Counts equal the games before the replay point |
| Wins | How many wins do we expect, and will we reach the target? | The real final total is never shown |
| Predict | Who wins, why, and what will each player do? | Every player of both teams has a row. Every estimate has a range or a badge. The report cutoff is visible. |
| Decide | Who starts, how long, in what order, and why this plan? | A lock change gives a new plan or a reason within 5 seconds. Minutes total 240. Priorities, seeds, rule plans, contexts and contingencies are reachable. |
| Review | Were we right? | Prediction against box score, and plan value against the real minutes. Overtime games are marked. |
| Trades | What changes if we trade? | Before and after plans, labelled "estimate" |
| Models | Is each model honest? | 2 or more baselines per model, split seasons, "inspected" label on 2025-26 |
| Data | What feeds the models? | Tables and injury audit counts |

Every view needs loading, empty and error states, and a retry. A call that takes over 5 seconds says how long it takes. The first calls today take up to 3.5 minutes (errors) and 2 minutes (wins), so store those results. Colour never carries meaning alone, and every control works by keyboard and has a label.

The margin estimate of today's review comes from a browser rule and no model. Do not rebuild it.

### Rules across views

- A player listed Questionable gets no Doubtful badge unless the chance is under 50%. Show the status text.
- Only your team gets a plan. The opponent shows players and their chance to play.
- A traded player keeps the history from the old team.
- Plans cover 48 minutes. Minute targets keep real minutes, overtime included.
- A change of the replay point clears the locks and says so.
- After a retrain, clear stored results. Show when each result was computed.

## 7. Dates and grading

| Date | Milestone |
|---|---|
| 18 December | Paper draft with the state of the art |
| 24 December | Go or no-go on P0 |
| 2 January | Feature freeze |
| 10 January | Final paper |
| 11 January | Demo (online, 30 minutes, no slides) |
| 14 January | Pitch (5 minutes) |
| 15 January | Final blog update |

The joint challenge is graded as blog 10%, paper 30%, demo 50% and pitch 10%. The course presentation asks us to combine machine learning, planning and decision making. We found no list of mandatory methods, so ask the professors.

**Before 18 December:** add literature to `latex/referencias.bib` for AHP, GA rotation planning and injury-based availability. [SPEC.md appendix B](SPEC.md#appendix-b-state-of-the-art-and-how-we-use-it) holds some of the sources. Edit the report on `origin/development` (`latex/seccoes/`), not the older copy in `latex/capitulos/`.

Demo team and date: Boston Celtics, 6 February 2026 against Miami. It shows a traded player and a returning player.

## 8. Build list

Take the first open item whose needs are done. An item is done when its check passes, the checks in `AGENTS.md` pass and it works in the running app.

| ID | Item | Needs | Done when | Tier |
|---|---|---|---|---|
| B1 | Fix the 2021-22 rows | None | Every season from 2019-20 has 26,000 to 33,000 player rows | P0 |
| B2 | GA repair and best plan ever | None | [Game plan check](#game-plan-ga-p0) | P0 |
| B3 | Injury ingestion and audit | None | Counts on the data view, injury leakage test passes | P0 |
| B4 | Player list from before the game | B3 | Deleting the box score of the game leaves the list unchanged | P0 |
| B5 | Service fixes: 422, model cache, cache clear after training | None | A bad row gives 422. A retrain changes the next answer. | P0 |
| B6 | ML service options, then Set C and M1 | B3 | M1 target, or Set B with the reason | P0 |
| B7 | M4 upgrade | B4 | M4 target | P0 |
| B8 | Evidence files with tree comparisons | B6 for final numbers | Each model has an evidence file | P0 |
| B9 | Win chance explanation | B6 | 5 contributions per game | P0 |
| B10 | One command from data to evidence | B8 | A fresh clone reproduces the numbers | P0 |
| B11 | AHP routes, profiles, diminishing returns | B2 | One source of weights | P0 |
| B12 | MDP contexts, bonus, state limit fallback | B11 | All 3 paths show. A 10-player plan returns a grid or the dropped players. | P0 |
| B13 | Seeds, rule plans, real-production backtest, MDP comparison | B11, B12 | Tables for 20 games | P0 |
| B14 | New frontend views of P0 | Routes above | [View checks](#6-what-the-frontend-must-answer) | P0 |
| B15 | M2, M3 and ranges | B1, B3 | M2 and M3 targets | P1 |
| B16 | Contingency plans and profile plot | B7, B11 | One line per doubtful player. 3 plans plotted. | P1 |
| B17 | Season simulation with shift and win target | B6 | Backtest table | P1 |
| B18 | Trade evaluator | B11, B15 | Removing and adding the same player gives the same value | P1 |
| B19 | Player roles | B1 | Roles and PCA plot shown | P1 |
| B20 | Group AHP and linear program check | B11 | Shown in the paper | P2 |

The longest chain is B3, B6, B8, B10. Start B3 first. B14 can start early against the response shapes.

This list adds tree comparisons, explanations, one command, player roles and a new frontend to 19 working days. We did not estimate the hours. If time runs out, cut B20, then B19, then B18.
