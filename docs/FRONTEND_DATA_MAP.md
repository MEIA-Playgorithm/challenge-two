# Frontend data map

This guide lists every piece of data that the frontend shows. It groups the data by the algorithm that makes it. For each item it gives the page, the route and the data structure.

The frontend reads every item from the backend. The code is in `frontend/src/api/`, with one folder for each algorithm. Each route and each type has a comment that names its algorithm. Views import only from [frontend/src/api/index.ts](../frontend/src/api/index.ts). The Game plan and Trades routes follow [GAME_PLAN.md](GAME_PLAN.md), and the model evidence and roles follow [MODELS.md](MODELS.md).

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
| Linear regression | `linear-regression/` | Win chance before and with the plan, expected wins | Predict, Plan, Season, Trust |
| Ridge | `ridge/` | Points, rebounds, assists and minutes of each player, and the player roles (learned with k-means, or a fixed rule on the predictions) | Predict, Plan, Trades, Season, Trust |
| Genetic algorithm | `genetic-algorithm/` | Starters and minutes of one game | Plan, Trades |
| MDP | `mdp/` | Substitution order in 12 blocks of 4 minutes, and the effort of each of the next games | Plan |
| None: the coach's choice, set with AHP | `ahp/` | Weights of points, rebounds and assists | Plan |

Each folder holds `types.ts` and, when it has its own routes, `routes.ts`. `index.ts` re-exports every folder. `client.ts` calls the backend. `common.ts` holds the shared types (such as `Stat`, `Range`, `Locks` and `Evidence`) and the constant `SEASON`. The `{team_id}` of a route is the team that the coach picks on Home (`src/state/replay.tsx`). The team names come from `teams` in `TeamSeason`.

## Routes that mix algorithms

`src/api/combined.ts` holds the routes that return fields from several algorithms. Each part of a type is defined in the folder of its algorithm.

| Route function | Page | Type | Parts |
|---|---|---|---|
| `getGamePlayers` | Predict, Plan, Trades | `GamePlayer = PlayerFacts & PlayerPrediction & PlayerAvailability & PlayerRole`; the answer also has `algorithm`, `model_versions` and `report_time` | Real data (`PlayerFacts`), backend rule (`PlayerAvailability`), ridge (`PlayerPrediction`, `PlayerRole`) |
| `getPredictionErrors` | Season (Prediction errors) | `PredictionErrorGame = { identity } & OutcomeErrors & { stats: StatErrors; availability: AvailabilityErrors }` | Linear regression (`OutcomeErrors`), ridge (`StatErrors`), backend rule (`AvailabilityErrors`); the answer also has `game_result_algorithm` and `player_algorithm` |
| `getGameRead` | Plan (Matchup) | `GameRead` | Linear regression (`WinChance`, `PlanScore`, `production_weight`), ridge (`TeamLine`), AHP (`GameReason`, `Priorities`), backend rule (`GameAvailability`), GA (`smallest_rotation`) |

## 1. Real data and backend rules (no algorithm)

The backend reads these items from its tables. The preparation stores the chance to play of each player, from a classifier (`play_chance`, [AVAILABILITY.md](AVAILABILITY.md)). A player listed Out, or with a chance under 60%, does not play (`availability` 0). Every other listed player plays (1). A lock of the coach wins.

| Data | Page (tab) | Route | Structure |
|---|---|---|---|
| Season games and results | Home, Season (Results), header chip | `GET /season/{team_id}/games` | `TeamSeason { season_start, team_id, games: SeasonGame[], teams }`; `SeasonGame { game_id, date, home, opponent_id, team_score, opponent_score, tip, overtime }` |
| Roster before a date | Season (Roster) | `GET /season/{team_id}/roster?before=` | `TeamRoster { before, players: RosterPlayer[] }`; `RosterPlayer { player_id, name, position, games, starts, minutes, points, rebounds, assists, last_game_date }` |
| Real minutes and points of a played game | Look back (`/season/game/:gameId`) | `GET /season/{team_id}/games/{game_id}/box-score` | `BoxScore { game_id, team_id, players: BoxScoreLine[] }`; `BoxScoreLine { player_id, name, played, minutes, points, rebounds, assists }` |
| Player before a date | Season (Roster → player page) | `GET /season/{team_id}/players/{player_id}?before=&season=` | `PlayerHistory { player_id, name, position, birth, age, before, season_start, games: PlayerGame[], seasons: PlayerSeason[], reports: PlayerReport[] }` |
| Player facts of a game | Predict, Plan, Trades | `GET /season/{team_id}/games/{game_id}/players` (facts part) | `PlayerFacts { joined, player_id, name, position, age, minutes, points, rebounds, assists, fatigue, days_since_last_game, form, status, status_reason, cutoff }` |
| Service and model status (the models on Home reads `models`) | Home | `GET /health` | `Health { status, version, services: { ml, decisions, database }, models: Record<name, bool> }` |
| Chance to play (rule) | Predict, Plan, Player, Season (Prediction errors), Trust (Who can play) | players, `game-read` and `prediction-errors` routes | `PlayerAvailability { availability }`, `AvailabilityErrors { hits, total, played }`, `GameAvailability { likely, listed, out }` |
| Active version of each model, with its evidence | Trust | `GET /training/models` | `ModelVersion { name, version, created_at, active, data, algorithm, features, targets, first_season, validation_season, test_season, rows, validation, test, residual_std, model, evidence: Evidence[] }` |
| All versions of a model, newest first | Trust (Versions) | `GET /training/models/{name}/versions` | `ModelVersion[]` |
| Train a new version (not active) | Trust (Versions) | `POST /training/models/{name}` | `ModelVersion` |
| Activate a version | Trust (Versions) | `POST /training/models/{name}/versions/{version}/activate` | `ModelVersion` |
| File catalogue | Data (Catalogue) | `GET /data/catalogue` | `CatalogueSource { name, size_bytes, files: { path, size_bytes, column_count, table }[] }` |
| Injury report audit | Data | `GET /data/injury-audit` | `InjuryAudit { season, rows, player_rows, matched_ids, games_with_report }` |
| Raw, prepared and feature tables | Data | `GET /data/{kind}`, `.../{name}/summary`, `.../{name}/rows` | `Table`, `TableSummary { row_count, columns: { name, dtype, missing_count, missing_share }[] }`, `TablePage { total, limit, offset, columns, rows }` |

## 2. Linear regression: game outcome

Input: the team features and the planned minutes of each player. Output: the predicted point margin, turned into a win chance.

| Metric | Page (tab) | Route | Structure |
|---|---|---|---|
| Win chance before any plan | Predict, Plan (Matchup) | `GET /season/{team_id}/win-chance/{game_id}` | `WinChance { game_id, home, win_probability, margin, sigma, algorithm, model_version, cutoff, drivers: { feature, label, points }[], intercept }` |
| Win chance of a plan | Plan (header, side panel, plan list) | `POST /season/{team_id}/games/{game_id}/plan/win-chance` | `PlanScore { request: PlanRequest, result: PlanResult, production_change, margin_change, win_probability }` |
| Win chance of each next game, by effort | Plan (Next games) | `POST .../horizon` (see MDP) | `HorizonGame { game_id, date, opponent_id, home, back_to_back, win_chance, effort_chances: { light, normal, push }, swing }` |
| Win accuracy, log loss, Brier score per game | Season (Prediction errors) | `GET /season/{team_id}/prediction-errors` | `OutcomeErrors { win_chance, won, correct, log_loss, brier }` (part of `PredictionErrorGame`) |
| Expected final wins and their range | Season (Expected wins) | `GET /season/{team_id}/games/{game_id}/expected-wins?target=` | `ExpectedWins { wins_so_far, games_left, games: { game_id, win_chance }[], mean, std, interval: { low, high }, distribution: { wins, exact, simulated }[], simulations, seed, sigma, target_probability }` |
| Model evidence | Trust (Game result) | `GET /training/models` (field `evidence`) | `Evidence { target, baselines, algorithms, ablation, learning_curve, coefficients, leakage, residuals, forward, outcome }`, target `home_margin` |

Notes:
- The model is a linear regression on the home margin (`game_result` in `backend/config.yaml`). `margin` is the predicted score of the team minus the score of the opponent. `sigma` is the standard deviation of the validation errors of the margin. `win_probability` is the chance that a normal margin with this mean and `sigma` is above 0.
- A driver is the coefficient of a feature times its distance from the train mean, in points of margin, from the side of the team. Features that measure nearly the same thing count as 1 driver, for example the margin and the win share of last season. The route gives the 5 largest. `intercept` holds the home edge and the other features, so `intercept` plus the driver points is `margin`.
- The game inputs include `diff_plan`: the team production of the usual rotation of the home team minus the one of the away team. They also include `diff_missing`: the recent production of the players who are out, home minus away. `diff_impact` is the plus-minus of the squad, this season and last season. A plan moves the margin by `production_weight` (the coefficient of `diff_plan`, part of `GameRead`) times `production_change`. The players who are out in the plan and not on the injury report add their part of `diff_missing`. The sum is `margin_change`, in points.
- The expected wins run a season simulation on the predicted margins, and each simulated season draws 1 strength shift for the team. `sigma` in that answer is the spread of this shift. The simulation is not a model of its own.

## 3. Ridge: player predictions

Input: the player features of earlier games. Output: the expected points, rebounds, assists and minutes of each player.

| Metric | Page (tab) | Route | Structure |
|---|---|---|---|
| Points, rebounds, assists and their 80% range | Predict, Plan (Rotation) | `GET /season/{team_id}/games/{game_id}/players` (prediction part) | `PlayerPrediction.prediction { points, rebounds, assists, source: "model" \| "average" }`, `PlayerPrediction.ranges { points, rebounds, assists: Range }`, `PlayerPrediction.spread` |
| Predicted minutes (same model) | Predict, Plan (Rotation) | same route | `PlayerPrediction.minutes_prediction: Range { value, low, high }` |
| Value per minute | Plan (Rotation), Trades | same route | `PlayerPrediction.value_per_minute` (stats per minute times the weights) |
| Team stat line (us against them) | Plan (Matchup) | `GET .../game-read` | `TeamLine { us: StatLine, them: StatLine }` (part of `GameRead.team_line`) |
| MAE of points, rebounds and assists per game | Season (Prediction errors) | `GET /season/{team_id}/prediction-errors` | `StatErrors { points, rebounds, assists, players }` (part of `PredictionErrorGame.stats`) |
| Model evidence | Trust (Minutes, Player stats) | `GET /training/models` (field `evidence`) | `Evidence` for the targets `minutes` and `points`, with `outcome: null` |
| Player roles of the next game | Trust (Player roles) | `GET /season/{team_id}/games/{game_id}/roles` | `PlayerRoles { roles: { role, centre }[], players: { player_id, name, own_team, role, x, y }[] }` |

## 4. Genetic algorithm: game plan

Input: the Ridge predictions, the locks and the weights. Output: the starters and the minutes.

| Metric | Page (tab) | Route | Structure |
|---|---|---|---|
| Starters, minutes, plan score | Plan (Rotation), court | `POST /season/{team_id}/games/{game_id}/plan` | `PlanResult { lock_error, model_versions, players: PlanPlayer[], plan: GamePlan, limits: PlanLimits, rule_plans }`; `GamePlan { starters: { player_id, slot }[], minutes: { player_id, minutes }[], objective, feasible, seconds, history }` |
| Best plan score so far, by generation | Plan (Why this plan, Search) | same route | `GamePlan.history: (number \| null)[]`, null before the first valid plan |
| Plan against 3 simple rules | Plan (Why this plan, Rules) | same route | `PlanResult.rule_plans { name, objective }[]` |
| Spread over 10 runs | Plan (Why this plan, Seeds) | `POST /season/{team_id}/games/{game_id}/plan/checks` | `PlanChecks.runs { mean, spread, feasible_share }` |
| Plan B: the plan without each key player | Plan (Rotation), Game sheet | `POST /season/{team_id}/games/{game_id}/plan/absences` | `AbsencePlans { win_chance, plans: { player_id, minutes, win_chance, cost, gains, new_starters }[] }` |
| Trade judged for both teams | Trades | `POST /season/{team_id}/games/{game_id}/trade` | `TradeResult { verdict, min_gain, ours: TradeSide, theirs: TradeSide }` |
| Trades that both teams can accept | Trades | `POST /season/{team_id}/games/{game_id}/trade/search` | `TradeSearch { trades: FoundTrade[], swaps, promising, checked, min_gain, seconds }` |

Request of `/plan`, `/plan/win-chance`, `/plan/checks` and `/substitutions`: `PlanRequest { locks, profile, max_rotation, caps }`.

## 5. MDP: substitution order and next games

Substitution order: the input is the GA minutes, and the output is the 5 players on court in each 4-minute block. Next games: the input is the win chance of each effort, and the output is the effort of each game. Read [NEXT_GAMES.md](NEXT_GAMES.md).

| Metric | Page (tab) | Route | Structure |
|---|---|---|---|
| Lineup grid per context | Plan (Substitutions) | `POST /season/{team_id}/games/{game_id}/substitutions` | `SubstitutionsResult { block_minutes, blocks, contexts, paths: { context, lineups: string[][] }[], expected_value, states, seconds, error, lock_error }` |
| Cost of each rest night and the best nights (no MDP: every choice is compared) | Plan (Next games, Nights off) | `POST /season/{team_id}/games/{game_id}/rest` | `RestPlan { games, players: { player_id, name, predicted_minutes, costs, cheapest }[], target, most_on_a_night, nobody: RestChoice, choices: RestChoice[], compared }` |
| Effort of each of the next games | Plan (Next games, Effort) | `POST /season/{team_id}/games/{game_id}/horizon` | `HorizonPlan { games: HorizonGame[], players, budget, back_to_back_budget, target, strategies: HorizonStrategy[], caps, states }`; `HorizonStrategy { name, games: { game_id, effort, win_probability, minutes, resting }[], expected_wins, target_probability, policy: { game_id, wins, effort }[] }` |

Request: `PlanRequest` (see the genetic algorithm).

## 6. Coach priorities

The priorities are choices of the coach, not one of the decision algorithms of the app. The coach picks a fixed profile or compares the stats in pairs (AHP, analytic hierarchy process).

| Metric | Page (tab) | Route | Structure |
|---|---|---|---|
| Fixed profiles | Plan (Strategy) | `GET /priorities/profiles` | `Priorities { name, weights: { points, rebounds, assists }, cr, consistent }[]` |
| Custom weights from pair comparisons | Plan (Strategy) | `POST /priorities/ahp` | request `{ pairs: { a, b, value }[] }`, answer `Priorities` |
| Plans in the order of the goals of the coach | Plan (Strategy, What matters tonight) | `POST .../goals` | request `GoalsRequest { pairs, locks, profile }`, answer `GoalsResult { weights, cr, consistent, key_players, young_players, worst, best, plans }` |
| Needs of the game and their weights | Plan (Matchup) | `GET .../game-read` | `GameReason { need, title, detail, judgment }` and `Priorities`, inside `GameRead { win, availability, team_line, reasons, pairs, priorities, options, smallest_rotation, production_weight }` (see [Routes that mix algorithms](#routes-that-mix-algorithms)) |

## Pages and their routes

| Page | Routes it reads |
|---|---|
| Home (`/`) | `/health`, `/season/{team_id}/games` |
| Season (`/season`) | `/season/{team_id}/games`, `/roster`, `/players/{player_id}`, `/prediction-errors`, `/expected-wins` |
| Look back (`/season/game/:gameId`) | `/season/{team_id}/games/{game_id}/box-score`, `/game-read`, `/players` |
| Predictions (`/predict`) | `/win-chance/{game_id}`, `/games/{game_id}/players` |
| Plan (`/plan`) | `/games/{game_id}/players`, `/game-read`, `/plan/win-chance`, `/plan`, `/plan/checks`, `/plan/absences`, `/substitutions`, `/closing`, `/rest`, `/horizon`, `/goals`, `/priorities/profiles`, `/priorities/ahp` |
| Game sheet (`/sheet`) | `/games/{game_id}/game-read`, `/games/{game_id}/players` (both teams), `/substitutions`, `/closing`, `/plan/absences` |
| Trades (`/trades`) | `/games/{game_id}/trade/players/{roster_team_id}`, `/games/{game_id}/trade`, `/games/{game_id}/trade/search` |
| Trust (`/models`) | `/training/models`, `/training/models/{name}/versions` (with the train and activate routes), `/games/{game_id}/roles`, `/evaluation`, `/evaluation/close-games` |
| Data (`/data`) | `/data/catalogue`, `/data/injury-audit`, `/data/{kind}` and its summary and rows |

## 7. Evaluation of the decisions

`python src/evaluate.py` scores the decisions on real games and saves the results. The route only reads them. Read [DECISION_EVALUATION.md](DECISION_EVALUATION.md).

| Metric | Page (tab) | Route | Structure |
|---|---|---|---|
| Plan against the real minutes and the rule plans | Trust (Decisions) | `GET /evaluation` | `Evaluation.plans { games, value, comparisons, minutes_mae, planned_players, real_players, absent_share }` |
| Plan against the coach in close games | Trust (Overview and Decisions) | `GET /evaluation/close-games` | `CloseGames { season, groups { name, games, gain, gain_no_forecast, ahead, stars_plan, stars_coach }[] }` |
| Plan and substitutions with other settings | Trust (Decisions, Settings) | `GET /evaluation` | `Evaluation.sensitivity { games, plans, orders }` |
| Genetic algorithm against the exact best plan | Trust (Decisions) | same route | `Evaluation.search { games, mean_gap, worst_gap, exact_share, mean_seconds }` |
| Substitution MDP against 2 simple orders | Trust (Decisions) | same route | `Evaluation.orders { games, fixed_gain, greedy_gain, choice_share }` |
| 4 policies of the substitution order | Trust (Decisions) | same route | `Evaluation.policies { games, paths, genetic_runs, mean_run_gap, mean_states, mean_choice_states, policies, grid }` |
| Next games MDP against 2 fixed plans | Trust (Decisions) | same route | `Evaluation.goals { plans, games, target, mdp, closest_game, game_by_game }` |
| Real results inside the 80% range | Trust (Decisions) | same route | `Evaluation.ranges { season, target, rows, coverage }[]` |
| Final wins inside the 90% range | Trust (Decisions) | same route | `Evaluation.spreads { season, share, strength_shift, teams, coverage, width, mae, crps }[]` |
