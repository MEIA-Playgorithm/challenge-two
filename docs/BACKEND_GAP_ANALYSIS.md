# Backend gap analysis

This guide compares the backend, the ML service and the decisions service with what the frontend needs. Read it before you start the feature study, the training and the serving of the models.

The frontend needs are in the [frontend data map](FRONTEND_DATA_MAP.md). The agreed algorithms are:

| Part | Algorithm |
|---|---|
| Player points, rebounds, assists and minutes | Ridge |
| Game outcome, fed by the planned minutes | Linear regression |
| Starters and minutes of 1 game and of several games | Genetic algorithm (GA) |
| Substitution order | Exact finite-horizon Markov decision process (MDP) |
| Coach priorities | AHP, static for now (TOPSIS to check later) |

Date of the analysis: 16 December 2026. Sources: the code of `backend/`, `ml/` and `decisions/`, and a test of the frontend in live mode (`VITE_USE_MOCK=false`) against the running backend. The tests of the 3 services were not run.

## Summary

| Area | State |
|---|---|
| Ridge | Supported by the ML service. Used for the player stats. No minutes model exists. |
| Linear regression | Supported by the ML service. Not configured. The game outcome uses logistic regression. |
| GA | Supported by the decisions service. Used for 1 game. No plan for several games. |
| MDP | In the backend. Reorders lineups inside the minutes of a greedy timeline. |
| Chain GA → outcome model | Missing. No feature uses the planned minutes. |
| Frontend routes | 13 of 27 match. 6 exist with a different shape. 8 are missing. |
| Live frontend | Season and Data work. Home and Predict show a blank page because the shapes do not match. Models shows a 404. |

## 1. ML service (`ml/`)

### Supports

- 7 techniques: logistic regression, decision tree, random forest, k-nearest neighbours, linear regression, ridge and lasso (`ml/src/ml.py:28-37`, `95-109`).
- Linear regression and ridge with 1 or more targets (`ml/src/ml.py:111-113`). Pipeline: mean imputation and standard scaling (`ml/src/ml.py:110`).
- Regression metrics: MAE, RMSE and R² for each target (`ml/src/ml.py:135-141`).
- Training reads named columns of a PostgreSQL table and splits by season: train before validation, validation season, test season (`ml/src/ml.py:70-79`).
- Routes: `POST /train`, `GET /models`, `GET /models/{name}`, `POST /models/{name}/predict`.

### Missing

| Need | Why |
|---|---|
| Win chance from a point margin | Needs the standard deviation of the residuals. The service returns none. |
| 80% ranges of player stats | No interval or residual spread is returned (`ml/src/ml.py:116-120`). |
| Coefficients | The pipeline is stored but not exposed (`ml/src/routes/models.py:240-242`). |
| Model evidence (baselines, residuals, calibration, tuning, ablation, leakage checks) | Nothing in the service. No backend route `/training/models/{name}/evidence`. |
| Tuning | Parameters pass through. No search and no cross-validation. |
| Tests | Only logistic regression and ridge are tested (`ml/tests/test_ml.py`). |

### Outside the agreed list

Logistic regression, decision tree, random forest, k-nearest neighbours and lasso. The backend `TrainingSpec` also allows them (`backend/src/ai/training/training.py:78-86`).

### Risks

- These cases give status 500 instead of 400:
  - an unknown parameter;
  - a column that is not numeric;
  - an empty validation set or test set;
  - a test set with only 1 class (`ml/src/ml.py:97-141`, `ml/src/db.py:28`).
- A missing `model.joblib` gives status 500 (`ml/src/routes/models.py:250`).
- Any target with only 0 and 1 counts as a classification (`ml/src/ml.py:84-89`).
- `joblib` is used but not declared in `ml/pyproject.toml`.

## 2. Decisions service (`decisions/`)

### Supports

- One generic GA with a seeded random generator (`decisions/src/decisions.py:86-151`).
- Items with options, limits for each resource, and settings. Results: the choices, the objective, the feasibility, the history and the time.
- The contract can express:
  - minutes in steps;
  - 2 G, 2 F and 1 C as starters;
  - the minimum and maximum number of players;
  - locks;
  - several games, with 1 item for each player and game and a shared minute limit.

### Missing

| Need | Why |
|---|---|
| Spread over 10 seeds | 1 result for each call. The backend must call it 10 times. |
| Best value for each generation | `history` holds the fitness with the penalty, not the objective (`decisions/src/decisions.py:136`, `142`). |
| `first_feasible` generation | Not returned. |
| Plan if a player is out, simple-rule plans, greedy check | Not in the service. The backend must do them. |
| Shared budget over games | Possible with limits, but no resource names are agreed in `docs/DECISIONS_SERVICE.md`. |

### Risks

- The population, the generations and the tournament size have no upper limit, and the run has no time limit (`decisions/src/decisions.py:76-77`).

## 3. Backend: routes against the frontend

### Routes that match

`POST /preparation`, `GET /season/{t}/games` (without team names), `GET /season/{t}/roster`, `GET /training/models`, `GET /training/models/{name}`, `POST /training`, `GET /data/catalogue`, `GET /data/{kind}` and its summary and rows.

### Routes with a different shape

| Route | Problem |
|---|---|
| `GET /health` | Returns only `status` and `version`. The frontend also needs `services` and `models`. Home crashes. |
| `GET /season/{t}/games` | No `teams` (fixed in step 1). `abbr` and `tip` were missing: fixed in step 2 (from the `teams` and `schedule` tables). |
| `GET /season/{t}/win-chance/{g}` | Missing `cutoff`, `drivers` and `intercept`. This is a likely cause of the blank Predict page. |
| `GET /season/{t}/games/{g}/players` | Fixed in steps 1 and 2, except `minutes_prediction` and `role`, which stay null until a minutes model and player roles exist. `status`, `status_reason` and `report_time` come from the injury reports (step 2). |
| `GET /season/{t}/prediction-errors` | `stats` holds sums of errors. The frontend expects the MAE of each game. |
| `GET /season/{t}/games/{g}/expected-wins` | No `target` parameter. Missing `sigma` and `target_probability`. It sends `actual_final_wins`, which must never reach the screen (leak). |
| `POST .../plan` | The body takes only `locks`. `profile`, `rho`, `seeds`, `availability_threshold`, `max_rotation` and `caps` are ignored. Missing `seeds`, `contingencies`, `rule_plans`, `notice`, `ga`, `greedy_value` and `solver`. |
| `POST .../substitutions` | The body takes only `locks`. Missing `max_states` and `fallback`. |

### Missing routes

`GET /training/models/{name}/evidence`, `POST .../plan/win-chance`, `POST .../horizon`, `GET .../game-read`, `POST /trades/evaluate`, `GET /priorities/profiles`, `POST /priorities/ahp` and `GET /players/roles`.

The AHP routes can stay in the frontend while AHP is static. In that case, mark them as mock-only.

### Backend route with no frontend use

`GET /season/{t}/games/{g}/box-score`.

## 4. Features and data

| Table | Target | Notes |
|---|---|---|
| `game_features` | `home_win` | Differences of the last 5, last 10 and season averages of 13 metrics, rest, back-to-back, strength. No planned minutes. No point margin target. |
| `player_features` | `points`, `rebounds_total`, `assists` | Last 5 and last 10 averages, home, rest. Only rows with minutes above 0. No minutes target. `history_count` stops at 10. |
| `availability_features` | `played` | From the box scores, not from the injury reports. The injury reports are in the table `injury_reports`, but no feature reads them yet. |

- **Leakage:** the features use only earlier days, which is correct. The player list of a game used to come from the box score of that same game. This is fixed (step 2): the list now holds the players whose last game before the game was for the team and one of its last 10 games (across seasons), and the players of the injury report. It works for a game with no box score. The prediction errors count a listed player with no box score line as "did not play".
- **Split:** train before 2024-25, validation 2024-25, test 2025-26. Features from 2019-20.
- **Sources read:** `Games.csv`, `TeamStatistics.csv`, `PlayerStatistics.csv`, `Players.csv`, `LeagueSchedule24_25.csv`, `LeagueSchedule25_26.csv` and `TeamHistories.csv` (kaggle_eoinamoore), and the injury reports `injury_report_<year>.csv` (sportsdataverse). Step 2 added the last 4 sources. See the [data guide](DATA_GUIDE.md).
- **Sources not read:** the play-by-play, the transactions, `LeagueSchedule26_27.csv` and the other 3 sources.
- **Not used by the models yet:** the injury status. The `availability` model still learns from the box scores, not from the injury reports.

## 5. Models

| Model | Today | Agreed | Gap |
|---|---|---|---|
| `game_result` | Logistic regression on `home_win` | Linear regression on the point margin, with planned minutes as inputs | New target, new features from the plan, win chance from the residual spread |
| `player_performance` | Ridge, 3 targets | Ridge | Ranges; check `rebounds_total` against the frontend name `rebounds` |
| `player_minutes` | None | Ridge | New target and model |
| `availability` | Logistic regression on box scores | Not decided | Choose an agreed algorithm, or keep a rule on the injury report status |

## 6. Decisions

- **GA objective:** the sum of value per minute × minutes. Value = (1.0 points + 1.2 rebounds + 1.5 assists) × availability ÷ minutes. The weights are fixed in `config.yaml:267-270`. The coach profiles are not used.
- **Predicted minutes:** the field `predicted_minutes` holds the mean of the last 10 games, not a prediction (`game_players_service.py:287`). The objective is linear in the minutes, so a strong bench player gets the maximum. The frontend README reports the same problem.
- **MDP:** it reorders lineups inside minute budgets from a greedy timeline. The state limit is 50,000 (`config.yaml:285`). The comment there says 9 or 10 players can need more than 400,000 states. Above the limit the route returns an error, and there is no fallback. The prototype solves each quarter on its own instead.
- **Several games:** no planner exists. `HorizonChanceService` gives only the win chance of each game.
- **Cache:** the substitutions route runs the GA again. Only the expected wins are cached.

## 7. Inconsistencies in the docs and code

1. `actual_final_wins` reaches the API, and the tests and the README assert it (`prediction.py:154`, `expected_wins_service.py:186`, `210`).
2. `AGENTS.md` says that `GamePlayersService` caches the played games. It reads the database on every call.
3. `AGENTS.md` and `backend/README.md` name `PreparedDataService`, which does not exist.
4. `AGENTS.md` says that preparation builds 3 tables. It builds 6.
5. `AGENTS.md` says that routes return dataclasses. The training routes return `dict`.
6. `docs/IMPLEMENTATION_PLAN.md` gives a cap of 20,000 states, a cache for plans, and a rest route with OR-Tools. None of these is true.
7. `docs/SPEC.md` lists a minutes model. None exists.
8. Stale `.pyc` files remain for removed modules (for example `topsis`, `minutes_linear_programming`, `rest_problem`).
9. The backend tests need a live PostgreSQL server. They were not run for this analysis.

## 8. Frontend in live mode

The flag works. With `VITE_USE_MOCK=false` the app calls the backend on `VITE_API_URL`.

- The backend allows only the origins `http://localhost:4173` and `http://localhost:5173` (`CORS_ORIGINS`).
- A shape mismatch crashes the whole page (Home, Predict). The views need an error boundary, so a bad answer shows an error card and not a blank page.

## Proposed order of work

1. **Agree the contracts.** Fix the shapes of the routes that already exist: health, team names, players, win chance, prediction errors and expected wins. Remove `actual_final_wins`.
2. **Read the missing data.** Done. The injury reports, the schedule and the teams are in the database (tables `injury_reports`, `injury_audit`, `schedule` and `teams`). `GET /season/{t}/games` has `abbr` and `tip`, `GET .../players` has `status`, `status_reason` and `report_time`, and `GET /data/injury-audit` exists.
3. **Study the features.** Done in [the feature study notebook](../notebooks/03_feature_study.ipynb). For each model, list the candidate features and check leakage:
   - player stats and minutes (ridge);
   - the game outcome from team strength and planned minutes (linear regression).
4. **Train and serve.** Done, except the evidence route (step 7) and the availability decision.
   - Configure `player_minutes` (ridge) and `game_result` (linear regression on the margin).
   - Add the residual spread and the coefficients to the ML service.
   - Add the evidence route.
   - Decide the availability model.
5. **Connect the chain.** The GA uses the predicted minutes. Then the outcome model scores the plan (`plan/win-chance`), then the MDP orders the substitutions (with a fallback for each quarter).
6. **Plan several games.** Add `horizon` with a shared minute budget in the GA.
7. **Finish the remaining routes:** game read, trades and player roles, or mark them as mock-only.
