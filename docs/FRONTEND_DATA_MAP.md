# Frontend data map

This guide lists every piece of data that the frontend shows. It groups the data by the algorithm that makes it. For each item it gives the page, the route and the data structure.

The frontend runs on mock data by default (`frontend/src/api/mock/`). With `VITE_USE_MOCK=false` it calls the backend on the same routes. The routes of the Game plan tabs Matchup, Rotation, Strategy and Substitutions follow [GAME_PLAN.md](GAME_PLAN.md). Routes marked "proposed" do not exist in the backend yet. The code is in `frontend/src/api/`, with one folder for each algorithm. Each route and each type has a comment that names its algorithm. Views import only from [frontend/src/api/index.ts](../frontend/src/api/index.ts), which re-exports every folder.

## The chain

```
Real data ──► Ridge (player stats and minutes) ──► GA (minutes and starters) ──► MDP (substitution order)
                                                        │
                                                        ▼
                                          Linear regression (game outcome) ──► Season simulation
```

1. Ridge predicts what each player produces and how long he plays, with 1 model (`player_performance`).
2. The genetic algorithm (GA) plans the starters and the minutes.
3. The Markov decision process (MDP) orders the substitutions inside those minutes.
4. Linear regression reads the plan and predicts the game outcome.
5. The same chain runs on the next games to plan several games in a row.

## Algorithms at a glance

| Algorithm | Folder (`src/api/`) | What it makes | Pages |
|---|---|---|---|
| None (real data and backend rules) | `data/` | Season, roster, player facts, injuries, chance to play, model versions, tables | Home, Season, Predict, Plan, Trades, Data |
| Linear regression | `linear-regression/` | Win chance before and with the plan, expected wins | Predict, Plan, Season, Models |
| Ridge | `ridge/` | Points, rebounds, assists and minutes of each player | Predict, Plan, Trades, Season, Models |
| Genetic algorithm | `genetic-algorithm/` | Starters and minutes of one game | Plan, Trades |
| MDP | `mdp/` | Substitution order in 12 blocks of 4 minutes, and the effort of each of the next games | Plan |
| None: the coach's choice, set with AHP | `ahp/` | Weights of points, rebounds and assists | Plan |
| Not decided | `undecided/` | Player roles | Predict, Models |

Each folder holds `types.ts` and, when the algorithm has its own routes, `routes.ts`. Ridge has no routes: its data comes inside the routes of [combined.ts](#routes-that-mix-algorithms). Other files:

- `index.ts` re-exports every folder.
- `client.ts` holds the mock request helpers (`respond`, `RequestError`, `previewState`).
- `common.ts` holds the small types that several algorithms share, such as `Stat`, `Range`, `Locks` and `Evidence`. `Evidence` is the model evidence of linear regression and ridge.
- `mock/` holds the mock layer.

## Routes that mix algorithms

`src/api/combined.ts` holds the routes that return fields from several algorithms. Each part of a type is defined in the folder of its algorithm.

| Route function | Page | Type | Parts |
|---|---|---|---|
| `getGamePlayers` | Predict, Plan, Trades | `GamePlayer = PlayerFacts & PlayerPrediction & PlayerAvailability & PlayerRole`; the answer also has `algorithm` and `model_versions` | Real data (`PlayerFacts`), backend rule (`PlayerAvailability`), ridge (`PlayerPrediction`), not decided (`PlayerRole`) |
| `getPredictionErrors` | Season (Prediction errors) | `PredictionErrorGame = { identity } & OutcomeErrors & { stats: StatErrors; availability: AvailabilityErrors }` | Linear regression (`OutcomeErrors`), ridge (`StatErrors`), backend rule (`AvailabilityErrors`); the answer also has `game_result_algorithm` and `player_algorithm` |
| `getGameRead` | Plan (Matchup) | `GameRead` | Linear regression (`WinChance`, `PlanScore`, `production_weight`), ridge (`TeamLine`), AHP (`GameReason`, `Priorities`), backend rule (`GameAvailability`), GA (`smallest_rotation`) |

## 1. Real data and backend rules (no algorithm)

The backend reads these items from its tables. The chance to play is a rule, not a model: a player listed Out or Doubtful does not play (0), and every other listed player plays (1). A lock of the coach wins.

| Data | Page (tab) | Route | Structure |
|---|---|---|---|
| Season games and results | Home, Season (Results), header chip | `GET /season/{team_id}/games` | `TeamSeason { season_start, team_id, games: SeasonGame[], teams }`; `SeasonGame { game_id, date, home, opponent_id, team_score, opponent_score, tip, overtime }` |
| Roster before a date | Season (Roster) | `GET /season/{team_id}/roster?before=` | `TeamRoster { before, players: RosterPlayer[] }`; `RosterPlayer { player_id, name, position, games, starts, minutes, points, rebounds, assists, last_game_date }` |
| Player before a date | Season (Roster → player page) | `GET /season/{team_id}/players/{player_id}?before=&season=` | `PlayerHistory { player_id, name, position, birth, age, before, season_start, games: PlayerGame[], seasons: PlayerSeason[], reports: PlayerReport[] }` |
| Player facts of a game | Predict, Plan, Trades | `GET /season/{team_id}/games/{game_id}/players` (facts part) | `PlayerFacts { player_id, name, position, age, minutes, points, rebounds, assists, fatigue, days_since_last_game, form, status, status_reason, cutoff, note }` |
| Service and model status (the Models card on Home reads `models`) | Home | `GET /health` | `Health { status, version, services: { ml, decisions, database }, models: Record<name, bool> }` |
| Chance to play (rule) | Predict, Plan, Player, Season (Prediction errors), Models (Availability) | players, `game-read` and `prediction-errors` routes | `PlayerAvailability { availability }`, `AvailabilityErrors { hits, total, played }`, `GameAvailability { likely, listed, out }` |
| Active version of each model | Models | `GET /training/models`, `GET /training/models/{name}` | `ModelVersion { name, version, created_at, active, data, algorithm, features, targets, first_season, validation_season, test_season, rows, validation, test, residual_std, model }` |
| All versions of a model, newest first | Models (Versions) | `GET /training/models/{name}/versions` | `ModelVersion[]` |
| Train a new version (not active) | Models (Versions) | `POST /training/models/{name}` | `ModelVersion` |
| Activate a version | Models (Versions) | `POST /training/models/{name}/versions/{version}/activate` | `ModelVersion` |
| File catalogue | Data (Catalogue) | `GET /data/catalogue` | `CatalogueSource { name, size_bytes, files: { path, size_bytes, column_count, table }[] }` |
| Injury report audit | Data | proposed `GET /data/injury-audit` | `InjuryAudit { season, rows, player_rows, matched_ids, games_with_report }` |
| Raw, prepared and feature tables | Data | `GET /data/{kind}`, `.../{name}/summary`, `.../{name}/rows` | `Table`, `TableSummary { row_count, columns: { name, dtype, missing_count, missing_share }[] }`, `TablePage { total, limit, offset, columns, rows }` |

## 2. Linear regression: game outcome

Input: the team features and the planned minutes of each player. Output: the predicted point margin, turned into a win chance.

| Metric | Page (tab) | Route | Structure |
|---|---|---|---|
| Win chance before any plan | Predict, Plan (Matchup) | `GET /season/{team_id}/win-chance/{game_id}` | `WinChance { game_id, home, win_probability, margin, sigma, algorithm, model_version, cutoff, drivers: { feature, label, points }[], intercept }` |
| Win chance of a plan | Plan (header, side panel, plan list) | `POST /season/{team_id}/games/{game_id}/plan/win-chance` | `PlanScore { request: PlanRequest, result: PlanResult, production_change, margin_change, win_probability }` |
| Win chance of each next game, by effort | Plan (Next games) | `POST .../horizon` (see MDP) | `HorizonGame { game_id, date, opponent_id, home, back_to_back, win_chance, effort_chances: { light, normal, push }, swing }` |
| Win accuracy, log loss, Brier score per game | Season (Prediction errors) | `GET /season/{team_id}/prediction-errors` | `OutcomeErrors { win_chance, won, correct, log_loss, brier }` (part of `PredictionErrorGame`) |
| Expected final wins and their range | Season (Expected wins) | `GET /season/{team_id}/games/{game_id}/expected-wins?target=` | `ExpectedWins { wins_so_far, games_left, games: { game_id, win_chance }[], mean, std, interval: { low, high }, distribution: { wins, simulated }[], simulations, seed, sigma, target_probability }` |
| Model evidence | Models (Game result) | `GET /training/models/game_result/evidence` | `Evidence { baselines, tuning, calibration, curves, residuals, leakage, ablation, coefficients, forward }` |

Notes:
- The model is a linear regression on the home margin (`game_result` in `backend/config.yaml`). `margin` is the predicted score of the team minus the score of the opponent. `sigma` is the standard deviation of the validation errors of the margin. `win_probability` is the chance that a normal margin with this mean and `sigma` is above 0.
- A driver is the coefficient of a feature times its distance from the train mean, in points of margin, from the side of the team. The route gives the 5 largest. `intercept` holds the home edge and the other features, so `intercept` plus the driver points is `margin`.
- The game inputs include `diff_plan`: the team production of the usual rotation of the home team minus the one of the away team. A plan moves the margin by `production_weight` (the coefficient of `diff_plan`, part of `GameRead`) times `production_change`. The result is `margin_change`, in points.
- The mock still pushes the win chance in log odds and converts the push to points for `margin_change`.
- The expected wins run a season simulation on the win chances. The simulation is not a model of its own.

## 3. Ridge: player predictions

Input: the player features of earlier games. Output: the expected points, rebounds, assists and minutes of each player.

| Metric | Page (tab) | Route | Structure |
|---|---|---|---|
| Points, rebounds, assists and their 80% range | Predict, Plan (Rotation) | `GET /season/{team_id}/games/{game_id}/players` (prediction part) | `PlayerPrediction.prediction { points, rebounds, assists, source: "model" \| "average" }`, `PlayerPrediction.ranges { points, rebounds, assists: Range }`, `PlayerPrediction.spread` |
| Predicted minutes (same model) | Predict, Plan (Rotation) | same route | `PlayerPrediction.minutes_prediction: Range { value, low, high }` |
| Value per minute | Plan (Rotation), Trades | same route | `PlayerPrediction.value_per_minute` (stats per minute times the weights) |
| Team stat line (us against them) | Plan (Matchup) | `GET .../game-read` | `TeamLine { us: StatLine, them: StatLine }` (part of `GameRead.team_line`) |
| MAE of points, rebounds and assists per game | Season (Prediction errors) | `GET /season/{team_id}/prediction-errors` | `StatErrors { points, rebounds, assists, players }` (part of `PredictionErrorGame.stats`) |
| Model evidence | Models (Minutes, Player stats) | `GET /training/models/{name}/evidence` | `Evidence` (same shape as above, with `residuals`) |

## 4. Genetic algorithm: game plan

Input: the Ridge predictions, the locks and the weights. Output: the starters and the minutes.

| Metric | Page (tab) | Route | Structure |
|---|---|---|---|
| Starters, minutes, plan score | Plan (Rotation), court | `POST /season/{team_id}/games/{game_id}/plan` | `PlanResult { lock_error, model_versions, players: PlanPlayer[], plan: GamePlan, limits: PlanLimits, rule_plans }`; `GamePlan { starters: { player_id, slot }[], minutes: { player_id, minutes }[], objective, feasible, seconds, history }` |
| Best plan score so far, by generation | Plan (Why this plan, Search) | same route | `GamePlan.history: (number \| null)[]`, null before the first valid plan |
| Plan against 3 simple rules | Plan (Why this plan, Rules) | same route | `PlanResult.rule_plans { name, objective }[]` |
| Spread over 10 runs | Plan (Why this plan, Seeds) | `POST /season/{team_id}/games/{game_id}/plan/checks` | `PlanChecks.runs { mean, spread, feasible_share }` |
| Plan if a player is out | Plan (Why this plan, If out) | same route | `PlanChecks.contingencies { player_id, value_change }[]` |
| Plan before and after a trade | Trades | `POST /trades/evaluate` | `TradeResult { before: PlanResult, after: PlanResult, value_change }` |

Request of `/plan`, `/plan/win-chance`, `/plan/checks` and `/substitutions`: `PlanRequest { locks, profile, max_rotation, caps }`.

## 5. MDP: substitution order and next games

Substitution order: the input is the GA minutes, and the output is the 5 players on court in each 4-minute block. Next games: the input is the win chance of each effort, and the output is the effort of each game. Read [NEXT_GAMES.md](NEXT_GAMES.md).

| Metric | Page (tab) | Route | Structure |
|---|---|---|---|
| Lineup grid per context | Plan (Substitutions) | `POST /season/{team_id}/games/{game_id}/substitutions` | `SubstitutionsResult { block_minutes, blocks, contexts, paths: { context, lineups: string[][] }[], expected_value, states, seconds, error, lock_error }` |
| Effort of each of the next games | Plan (Next games) | `POST /season/{team_id}/games/{game_id}/horizon` | `HorizonPlan { games: HorizonGame[], players, budget, back_to_back_budget, target, strategies: HorizonStrategy[], states }`; `HorizonStrategy { name, games: { game_id, effort, win_probability, minutes, resting }[], expected_wins, target_probability, policy: { game_id, wins, effort }[] }` |

Request: `PlanRequest` (see the genetic algorithm).

## 6. Coach priorities

The priorities are choices of the coach, not one of the decision algorithms of the app. The coach picks a fixed profile or compares the stats in pairs (AHP, analytic hierarchy process). A TODO in the code says to check if TOPSIS ranks the priorities better.

| Metric | Page (tab) | Route | Structure |
|---|---|---|---|
| Fixed profiles | Plan (Strategy) | `GET /priorities/profiles` | `Priorities { name, weights: { points, rebounds, assists }, cr, consistent }[]` |
| Custom weights from pair comparisons | Plan (Strategy) | `POST /priorities/ahp` | request `{ pairs: { a, b, value }[] }`, answer `Priorities` |
| Needs of the game and their weights | Plan (Matchup) | `GET .../game-read` | `GameReason { need, title, detail, judgment }` and `Priorities`, inside `GameRead { win, availability, team_line, reasons, pairs, priorities, options, smallest_rotation, production_weight }` (see [Routes that mix algorithms](#routes-that-mix-algorithms)) |

## 7. Not decided yet

These items have no algorithm from the agreed list. Decide one, or remove the item.

| Data | Page (tab) | Today in the mock | Structure |
|---|---|---|---|
| Player roles | Models (Player roles) | Fixed rules on per-36 rates | `PlayerRole { role }`, `PlayerRoles { roles: { role, centre }[], players: { player_id, name, role, x, y }[] }` |

## Pages and their routes

| Page | Routes it reads |
|---|---|
| Home (`/`) | `/health`, `/season/{team_id}/games` |
| Season (`/season`) | `/season/{team_id}/games`, `/roster`, `/prediction-errors`, `/expected-wins` |
| Predictions (`/predict`) | `/win-chance/{game_id}`, `/games/{game_id}/players` |
| Plan (`/plan`) | `/games/{game_id}/players`, `/game-read`, `/plan/win-chance`, `/plan`, `/plan/checks`, `/substitutions`, `/horizon`, `/priorities/profiles`, `/priorities/ahp` |
| Trades (`/trades`) | `/games/{game_id}/players`, `/trades/evaluate` |
| Models (`/models`) | `/training/models`, `/training/models/{name}/versions` (with the train and activate routes), `/training/models/{name}/evidence`, `/players/roles` |
| Data (`/data`) | `/data/catalogue`, injury audit, `/data/{kind}` and its summary and rows |
