# Backend

The backend is a Python API (application programming interface) for the Playgorithm coach management system. We build it with FastAPI, manage it with uv and check it with ruff and ty.

## Run with Docker

From the repository root, run:

```bash
docker compose up -d --build backend
```

Docker starts the `db`, `ml` and `decisions` services first. The backend calls the ML service at `ML_URL` (`http://ml:8001` in Docker) and the decisions service at `DECISIONS_URL` (`http://decisions:8002` in Docker). The prediction routes need stored models, so run `python src/train.py` on your computer once the services run (see [Train the models](#train-the-models)).

The API answers at [http://localhost:8000](http://localhost:8000). `GET /health` returns `{"status": "ok", "version": "0.1.0"}`. The interactive API documentation is at [http://localhost:8000/docs](http://localhost:8000/docs).

## Run on your computer

You need [uv](https://docs.astral.sh/uv/). uv installs Python 3.13 for you if you do not have it.

1. Go to the folder: `cd backend`
2. Install the dependencies: `uv sync`
3. Start the database and the ML service (see the [ML service README](../ml/README.md)).
4. Start the decisions service (see the [decisions README](../decisions/README.md)). The ranking, minutes, starters and rest routes need it.
5. Train the models: `uv run python src/train.py`
6. Start the server with auto-reload: `uv run src/main.py --dev`

Run step 5 before the first start. The prediction and decision routes fail with status 404 when a model is missing. See [Train the models](#train-the-models).

The server answers at [http://127.0.0.1:8000](http://127.0.0.1:8000). Auto-reload restarts the server when a file in `src/` changes. To start the server without auto-reload, run `uv run src/main.py`.

The script has one option:

| Option | Default | Meaning |
|---|---|---|
| `--dev` | off | Restart the server when a file in `src/` changes |

The script reads the host and port from the settings. To change them, set `APP_HOST` and `APP_PORT`. See [Configure the backend](#configure-the-backend).

In dev mode, the script gives uvicorn the name `"main:app"`, because uvicorn reloads only an app that it imports by name. Without `--dev`, the script gives uvicorn the app object.

The default of `DATA_DIR` is the `data/csv/` folder at the repository root, so the command works from `backend/` without setup. Docker Compose mounts `./data/csv` read-only at `/data` and sets `DATA_DIR` to it.

Docker runs the same script: `python src/main.py`. The Dockerfile sets `APP_HOST=0.0.0.0`, so the API is reachable from outside the container.

## API endpoints

The endpoints read the raw data in `DATA_DIR`, call the ML service for the stored models and call the decisions service for AHP, TOPSIS and the linear programs. See [Train the models](#train-the-models). Each route returns a dataclass as it is. The backend has no separate response schemas.

| Method and path | What it returns | Source |
|---|---|---|
| `GET /health` | Status and version | none |
| `POST /training` | Send one `TrainingSpec` body to the ML service, which trains and stores the model. Returns its summary. See [Train the models](#train-the-models). | the ML service (`POST /train`) |
| `GET /training/models` | The summaries of every stored model | the ML service (`GET /models`) |
| `GET /training/models/{name}` | The summary of one stored model. Status 404 for a missing model. | the ML service (`GET /models/{name}`) |
| `GET /data/catalogue` | Every CSV file in `DATA_DIR`, with its source, size and column count. It reads only the file headers. | CSV files in `DATA_DIR` |
| `GET /data/raw` | The 4 raw tables that training reads | raw CSV files in `DATA_DIR` |
| `GET /data/raw/{name}/summary` | Summary of one raw table: rows, column types and missing values | raw CSV file in `DATA_DIR` |
| `GET /data/raw/{name}/rows` | Rows of one raw table. Query: `limit` and `offset`. | raw CSV file in `DATA_DIR` |
| `GET /data/processed` | The 3 prepared tables: games, team games and player games | raw CSV files in `DATA_DIR` |
| `GET /data/processed/{name}/summary` | Summary of one prepared table: rows, column types and missing values | raw CSV files in `DATA_DIR` |
| `GET /data/processed/{name}/rows` | Rows of one prepared table. Query: `limit` and `offset`. | raw CSV files in `DATA_DIR` |
| `GET /season/{team_id}/games/{game_id}/players` | The players of one game, for either team of the game, with their form before the game, a prediction and the chance that each player plays (`availability`). See [Describe the players of a game](#describe-the-players-of-a-game). Status 404 when the game is not a game of the team, 422 for invalid data. | prepared games and player games tables, raw players table, the `player_performance` and `availability` models of the ML service |
| `GET /planning/criteria` | The 5 decision criteria (`key`, `label`, `hint` and `benefit`, which is false for the cost criterion fatigue) and the 3 presets. Each preset holds its `name`, its AHP pair `comparisons`, the `weights` that AHP derives and its `consistency_ratio`. The presets come from the `decision` section of `config.yaml`. The decisions service (`POST /ahp`) derives the weights. See [Rank the players](#rank-the-players). Status 422 for invalid data. | `config.yaml`, the decisions service |
| `GET /planning/correlations` | The Pearson correlation of each pair of the 5 criteria and availability: `checked` (the keys), `games` (the number of team-games) and `correlations` (a list of `a`, `b` and `r`). The first call takes about 2 minutes. The service keeps the result in memory. Status 422 for invalid data. | the players of 12 games of the last season (see `GamePlayersService`) |
| `POST /season/{team_id}/games/{game_id}/ranking` | Rank the players of one game with TOPSIS, with weights from an AHP pair matrix (both run in the decisions service). See [Rank the players](#rank-the-players) for the body and the answer. Status 404 when the game is not a game of the team, 422 for a bad matrix, a bad lock or invalid data. | the players of the game (see `GamePlayersService`) |
| `POST /season/{team_id}/games/{game_id}/minutes` | Plan the minutes of the players of one game with a 0/1 linear program, solved to the exact optimum by the decisions service. See [Plan the minutes](#plan-the-minutes). Body: `comparisons` and `locks`. The answer holds `lock_error`, `plan` (`objective`, `seconds`, `limits_met` and `minutes` of each ranked player, or null) and the `limits`. The value of a player is production * closeness * availability. The limits come from `decision.minutes` in `config.yaml`. With a lock error, or when no plan meets the limits, `plan` is null. | the ranking of the game (see `RankingService`) and the decisions service |
| `POST /season/{team_id}/games/{game_id}/substitutions` | Plan the substitution order of one game with an exact finite-horizon MDP (Markov decision process), from the minutes plan in use. See [Plan the substitutions](#plan-the-substitutions). Body: `comparisons` and `locks`. The answer holds `lock_error`, `error`, `block_minutes`, `blocks`, `contexts`, `policies`, `simulated_gain`, `paths`, `fixed`, `states` and `seconds`. Status 404 when the game is not a game of the team and 422 for invalid data. | the minutes plan, the ranking and the players of the game (see `MinutesService`) |
| `POST /season/{team_id}/games/{game_id}/rest` | Plan who plays and who rests in the next game and the games after it (5 in total), with a 0/1 linear program. See [Plan the rest](#plan-the-rest). Body: `comparisons` and `locks`. The answer holds `lock_error`, `error`, `games`, `players`, `objective`, `baseline_objective`, `back_to_back_rests`, `seconds` and `settings`. Status 404 when the game is not a game of the team and 422 for invalid data. | the ranking and the win chances of the horizon games (see `RestService` and `HorizonChanceService`) |
| `POST /season/{team_id}/games/{game_id}/evaluation` | Score 3 plans on 2 scores: the chosen plan, the default plan and equal minutes. See [Evaluate the plan](#evaluate-the-plan). Body: `comparisons` and `locks`. The answer holds `lock_error`, `error`, `win_chance`, `plans`, `players`, `best_objective` and `best_margin`. Status 404 when the game is not a game of the team and 422 for invalid data. | the minutes plan, the ranking, the players and the win chance of the game (see `EvaluationService`) |
| `GET /season/{team_id}/prediction-errors` | The running error of the predictions: one row for each game of the team in 2025-26, in date order, with the win chance scores (`win_chance`, `won`, `correct`, `log_loss`, `brier`), the sums of the absolute errors of the player stats (`stats`) and the availability counts (`availability`). The top level holds `game_result_technique` and `player_technique`. See [Score the predictions](#score-the-predictions). The service builds the result on each call and reads the 3 stored models from the ML service once for the call. A call can take minutes. Status 404 when the team is not found or a model is not stored and 422 for invalid data. | the win chance and the players of every game, and the real box scores (see `PredictionErrorService`) |
| `GET /season/{team_id}/games/{game_id}/expected-wins` | The spread of the final wins of the team, where `game_id` is the next game. See [Simulate the expected wins](#simulate-the-expected-wins). The answer holds `wins_so_far`, `games_played`, `games_left`, `games` (the remaining games with `win_chance`), `mean`, `simulated_mean`, `std`, `interval` (`low` and `high`), `distribution` (`wins`, `exact` and `simulated`), `max_difference`, `actual_final_wins`, `simulations`, `seed` and `seconds`. The first call after a start takes about 1.5 to 2 minutes. Status 404 when the game is not a game of the team and 422 for invalid data. | the win chances of the remaining games (see `ExpectedWinsService` and `HorizonChanceService`) |
| `GET /season/{team_id}/games/{game_id}/box-score` | The real box score of the team in one game: for each player `player_id`, `name`, `played`, `minutes`, `points`, `rebounds` and `assists`. A player who did not play has 0 in every value. Lines are sorted by minutes. The Season page uses it only in the game review. Status 404 when the game is not a game of the team. | prepared games and player games tables |
| `GET /season/{team_id}/win-chance/{game_id}` | The chance that the team wins one game of the last season of the data view. The answer holds `game_id`, `home`, `win_probability` and `technique`. It comes from the stored `game_result` model of the ML service, applied to the feature row of that game. Status 404 when the game is not a game of the team or the model is not stored, 422 for invalid data. | prepared game features and the ML service |
| `GET /data/features` | The 3 feature tables: game features, player features and availability features | raw CSV files in `DATA_DIR` |
| `GET /data/features/{name}/summary` | Summary of one feature table | raw CSV files in `DATA_DIR` |
| `GET /data/features/{name}/rows` | Rows of one feature table. Query: `limit` and `offset`. | raw CSV files in `DATA_DIR` |
| `GET /season/{team_id}/games` | The real regular season games of a team in the last season of the data view (2025, that is 2025-26). The answer holds `season_start`, `team_id` and `games`. Each game has `game_id`, `date`, `home`, `opponent_id`, `team_score` and `opponent_score`. Games are sorted by date, then by game id. Status 404 when the team has no games. | prepared games table (see `PreparedDataService`) |
| `GET /season/{team_id}/roster` | The real roster of a team before a date. Query: `before` (required, `YYYY-MM-DD`). A player is on the roster when his most recent played game of the last season of the data view before that date was for the team, so the roster follows trades. Each player has `player_id`, `name`, `position` (the most frequent starting position, or null), `games`, `starts`, `minutes`, `points`, `rebounds` and `assists` (averages over his games for this team) and `last_game_date`. Players are sorted by minutes. The list is empty before the first game. Status 404 for an unknown team and 422 for a missing or invalid date. The first call can take about a minute when the prepared player games table is not built yet. | prepared games and player games tables (see `PreparedDataService`), raw players table (see `RawDataService`) |

`RawDataService` reads each raw table once, on first use, and keeps it in memory. It uses one lock for each table.

`PreparedDataService` (`src/data/prepared_data_service.py`) builds the 6 tables of the Processed and Features tabs once: games, team games, player games, game features, player features and availability features. It uses the training preparation code and the raw tables cached by `RawDataService`. It keeps only the seasons from `first_season` to `last_season` in the `data_view` section of `config.yaml` (2019 to 2025, that is 2019-20 to 2025-26). `PreparedDataService.frame(name)` returns one cached table, for example `games`, to other services. `SeasonService` (`src/data/season_service.py`) uses it. `src/data/table_view.py` holds the summary and page functions that the raw and prepared tables share. The first call prepares everything and takes about 80 seconds. Later calls take under a second. With all tables loaded, the backend uses about 1 GB of memory.

### Train the models

The backend does not train models. The [ML service](../ml/README.md) trains and stores them. Its contract is in [ML service contract](../docs/ML_SERVICE.md). The backend calls it with `MlClient` (`src/ai/ml_client.py`), an httpx client. The setting `ML_URL` holds the address (default `http://localhost:8001`).

Start the ML service, then run `python src/train.py` from `backend/` (with uv: `uv run python src/train.py`) before you start the API. The script sends one `/train` request for each spec in `training.models` of `config.yaml`. It prints the validation and test scores. A model with the same name is replaced.

The prediction and decision routes read the stored models by name. They answer with status 404 when a model is missing. The Models page reads `GET /training/models`. It shows a note to run `train.py` for a model that is missing.

A `TrainingSpec` (`src/ai/training/training.py`) holds these fields:

| Field | Meaning |
|---|---|
| `name` | Name of the model. Use lowercase letters, digits and `_`. |
| `data` | The feature table: `game_features`, `player_features` or `availability_features` |
| `target` | The columns to predict. A classifier takes exactly 1 column. |
| `model` | The technique: `logistic_regression`, `decision_tree`, `random_forest`, `k_nearest_neighbours`, `linear_regression`, `ridge` or `lasso` |
| `parameters` | The keyword arguments of the scikit-learn estimator |

The default specs in `config.yaml` are:

| Name | Data | Target | Technique |
|---|---|---|---|
| `game_result` | `game_features` | `home_win` | logistic regression |
| `player_performance` | `player_features` | `points`, `rebounds_total`, `assists` | ridge regression |
| `availability` | `availability_features` | `played` | logistic regression |

The prediction routes read these 3 names. `TrainingService` (`src/ai/training/training_service.py`) turns a spec into a `/train` request: the table name, the model columns of the table (`table_columns` in `src/config.py`), the target, the technique, the parameters and the split by `season_start` (train before 2024, validation 2024, test 2025, from `training.validation_season` and `training.test_season`). The ML service reads the table from PostgreSQL, fits the model on the train rows and scores it on the validation and test rows. It does not refit on the validation rows. See the [ML service contract](../docs/ML_SERVICE.md) for the pipeline and the metrics.

| Route | What it does |
|---|---|
| `POST /training` | Sends the spec in the body to the ML service and returns the summary of the stored model |
| `GET /training/models` | Lists the summaries of the stored models |
| `GET /training/models/{name}` | Returns one summary. Status 404 for a missing model. |

### Game result features

The base set has 45 columns. The table `game_features` also holds 3 more columns that describe the strength of each team, as home minus away. They use only games on earlier days.

| Column | Meaning |
|---|---|
| `diff_previous_win` | The win share in the previous regular season. |
| `diff_previous_margin` | The margin per game in the previous regular season. |
| `diff_opponent_adjusted_margin` | The margin per game of the team this season, plus the mean current margin per game of its earlier opponents. These are plain averages, not a rating system. |

The previous season values are blank for 2019-20, and the ML service fills them with the mean of the train rows (the mean imputer). The previous season of 2020-21 is the shortened 2019-20 bubble season.

The stored `game_result` model (`python src/train.py` and `POST /training`) uses the 45 base columns. It does not read these 3 columns.

### Availability features

The `availability` model predicts the chance that a listed player plays a game. A listed player is a player with a row for the game, with any participation status. The table `availability_features` has one row for each listed player in each game. `src/features/availability_features.py` builds it.

The target is `played`: 1 when the player has minutes above 0. A row with blank minutes means that the player did not play. Every feature uses only games on earlier days.

| Feature | Meaning |
|---|---|
| `played_share_last5`, `played_share_last10` | The share of his last 5 and last 10 listed games that he played |
| `played_previous` | 1 when he played his previous listed game |
| `missed_streak` | The number of listed games in a row that he missed |
| `days_since_last_played` | The days since he last played, capped at 60 |
| `minutes_last10` | His mean minutes over the last 10 games that he played |
| `season_listed_games` | The number of his listed games earlier in the season |
| `team_back_to_back` | 1 when the team played the day before |
| `home` | 1 for a home game |

### Describe the players of a game

`GamePlayersService` (`src/ai/prediction/game_players_service.py`) answers `GET /season/{team_id}/games/{game_id}/players`. The game can be a game of either team: call the route with the team id of the home or the away team to get that team.

- **Roster.** The players are the rows of the game in the `player_games` table for the team, with any participation status.
- **Earlier games only.** Every value uses only games strictly before the date of the game.
- **Values of a player.** `minutes`, `points`, `rebounds` and `assists` are averages of the last 10 games. `plus_minus_per_48` is the plus-minus of those games for 48 minutes. `fatigue` is the minutes of his last 3 played games within 7 days. `days_since_last_game` counts the days since his last game. `form` is the production per game in the last 3 games minus the production per game in the last 10 games. It is 0 when a value is missing. (The old definition was a ratio. It gave extreme values to bench players with small numbers.) `position` is his most frequent starting position, or the position flag of the raw players table. `age` comes from `birthDate` of the raw players table.
- **Prediction.** A player with at least 5 games this season gets the prediction of the stored `player_performance` model, with `source` set to `model`. Any other player with an earlier game gets his last-10 averages, with `source` set to `average`. A player with no earlier game has no prediction, and his averages are null.
- **Spread.** The `spread` of a model prediction is the validation MAE (mean absolute error) of the stored `player_performance` model for each statistic. It is null for an average.

- **Availability.** Each player also has `availability`, the chance that he plays the game, rounded to 2 decimals. It comes from the stored `availability` model. The features use his listed games before the date of the game.
The answer holds `game_id`, `team_id`, `date`, `technique` and `players`. The first call after a start also builds the prepared tables and the player tables.

### Rank the players

`RankingService` (`src/ai/decision/ranking_service.py`) ranks the players of one game. It uses the players that `GamePlayersService` returns. A player with no prediction or no earlier game is left out. The backend builds the criteria values and sends the numbers to the [decisions service](../decisions/README.md) through `DecisionsClient` (`src/ai/decisions_client.py`). The service knows no basketball. The setting `DECISIONS_URL` holds its address (default `http://localhost:8002`).

- **Criteria.** There are 5: production (points + 1.2 rebounds + 1.5 assists), fatigue (a cost), rest (days since the last game, minus 1), form and youth (40 minus the age).
- **AHP.** The backend sends the pair matrix to `POST /ahp` of the decisions service. The matrix must be square, positive and reciprocal, and it can have 2 to 10 rows. The weights are the normalised geometric mean of the rows. The consistency ratio (CR) is CI / RI, where CI = (lambda_max - n) / (n - 1) and RI is Saaty's random index. A matrix with CR under 0.1 is consistent. An inconsistent matrix still gives a ranking, with `consistent` set to false. A matrix that breaks the rules gives status 422. See the [contract](../docs/DECISIONS_SERVICE.md).
- **TOPSIS.** The backend sends one row for each player, the AHP weights and the benefit flags to `POST /topsis`. The service normalises each column, applies the weights and scores each player by the closeness to the ideal row (1 is best). Fatigue counts as a cost.
- **Starters.** `assignment.py` picks the starting five as a 0/1 assignment problem (linear programming). `build_assignment` builds the program and `read_assignment` reads the answer. `POST /linear-program` of the decisions service solves it. The slots are G, G, F, F and C. The variable `x[p, s]` is 1 when player `p` takes slot `s`. Each slot takes exactly 1 player, and each player takes at most 1 slot. The goal is to maximise the sum of the TOPSIS closeness times the position fit. The fit is 1 in a slot of his own position and `off_position_fit` in any other slot.
  - A player locked as `out` takes no slot.
  - A player with an availability under `availability_threshold` cannot start, unless he is locked as `starter`.
  - A locked starter takes exactly 1 slot. If the slots of his position are full, he takes a slot off position. The solver places an extra locked starter this way, so no limit applies to the locks of one position.
  - When no starting five fits, the answer has a `lock_error`. A `starter` lock on a player with no prediction also gives a `lock_error`.
- **Greedy baseline.** `starters.py` keeps the greedy fill. It takes the locked starters first, then the best players of each position. It uses the same eligible players and the same scoring as the assignment. The answer shows its value next to the value of the assignment.
- **Presets.** The `decision` section of `config.yaml` holds the 3 presets as pair matrices (Win now, Rest stars and Develop young), `correlation_games` (12), `off_position_fit` (0.8) and `availability_threshold` (0.5).

The body of `POST /season/{team_id}/games/{game_id}/ranking` holds `comparisons` (a 5 by 5 matrix) and `locks`. `locks` maps a player id to `"out"` or `"starter"`. A player with no lock is free.

The answer holds `weights`, `consistency_ratio`, `consistent`, `lock_error`, `players` and `starting`. Each player holds `player_id`, `name`, `position`, `closeness`, `rank`, `starter`, `values` (the 5 criteria values), `slot` (`G`, `F`, `C` or null), `off_position`, `availability` (the chance that he plays) and `can_start`. The players are sorted by rank.

`starting` holds `objective` (the value of the assignment), `greedy_objective` (the value of the greedy fill), `off_position_fit` and `availability_threshold`. It is null when there is a lock error.

For example, for Boston at Detroit on 2025-10-26 with the Win now preset and no locks, the starters are Pritchard (G), White (G), Brown (F), Hauser (F) and Queta (C). The value is 3.14, equal to the greedy fill. When all centers are out except Luka Garza (availability 47%, doubtful), Jordan Walsh plays C off position and the value is 2.88. The solve took about 12 ms.

A lock error does not fail the call. The answer then has a text in `lock_error`, no player starts and `starting` is null. A lock error happens when more than 5 players are locked as starters, when fewer players are available than the rotation needs, when no starting five fits the locks, or when a player locked as `starter` has no prediction. A matrix with the wrong size or a lock other than `out` or `starter` gives status 422.

The criteria check uses `GET /planning/correlations`. On 24 team-games of 2025-26, fatigue and rest have r = -0.42, so we kept both. We tested availability as a sixth criterion and dropped it: fatigue and availability have r = 0.715, and they pull in opposite directions. The correlation response still lists availability as a checked column.

### Plan the minutes

`MinutesService` (`src/ai/decision/minutes_service.py`) plans the minutes of the ranked players of one game. It solves one 0/1 linear program, to the exact optimum. It starts from the ranking of `RankingService`, so the starters come from the assignment problem of step 4.2. The genetic algorithm and the tabu search no longer exist.

**The problem** (`minutes_problem.py`):

- **Value.** The value of a player is production * TOPSIS closeness * availability. The minutes of a doubtful player count at his chance to play.
- **Goal.** Maximise the sum of value * minutes.
- **Limits.** A player plays 0 minutes, or 8 to 36 minutes in steps of 4. A starter plays at least 20. A tired player plays at most 28. A player is tired when his fatigue is 100 or more, or when he has no rest day. A player locked as `out` plays 0. The total is 240 minutes. The rotation has 8 to 10 players.
- **Settings.** All limits are in `decision.minutes` of `config.yaml`.

**The method.** `minutes_linear_programming.py` builds a 0/1 linear program (`build_minutes_problem`). It has one binary variable `minutes_<p>_<k>` for each allowed minutes value `k` of each player `p`. Each player takes at most 1 value, and no value means 0 minutes. A starter takes exactly 1 value. The values of a tired player stop at the tired cap. The sum of the minutes is 240, and the number of players with a value is between the rotation limits. `POST /linear-program` of the decisions service solves it to the exact optimum, and `read_minutes` reads the minutes back. The earlier genetic algorithm, tabu search and the season comparison of the 3 methods are removed.

`POST /season/{team_id}/games/{game_id}/minutes` takes `comparisons` (the 5 by 5 AHP matrix) and `locks` (a player id to `"out"` or `"starter"`). It ranks the players first, so the starters follow the same locks. The answer holds:

- `lock_error`: a text when the locks leave no ranking, or when no plan meets the limits. `plan` is then null.
- `plan`: `objective`, `seconds` (the solve time of the linear program), `limits_met` and `minutes` (the `player_id` and `minutes` of each ranked player). It is null with a lock error or when no plan meets the limits.
- `limits`: the limits of the game (`total`, `min_player`, `max_player`, `min_rotation`, `max_rotation`, `max_tired`, `min_starter` and `step`).

Known limits:

- The objective is linear, so the optimum gives the cap (36 minutes) to the best players. In the Boston at Detroit game, 6 players play 36 minutes.
- The minutes objective does not use the margin formula of the Evaluate step. The Evaluate step scores plans with both. See [Evaluate the plan](#evaluate-the-plan).

### Plan the substitutions

`SubstitutionMdpService` (`src/ai/decision/substitution_mdp_service.py`) plans the order of the substitutions of one game. It reads the minutes plan in use from `MinutesService` (step 4.3), so the minutes of each player do not change. The MDP (`substitution_mdp.py`) chooses the 5 players of each block. The backend has no CP-SAT solver.

**The model:**

- **Blocks.** The game has 12 blocks of 4 minutes (`rotation.block_minutes`). A player with m minutes plays m/4 blocks.
- **Budgets.** The fixed timeline sets the blocks that each player plays in each quarter. It is a port of the browser greedy timeline, and it is also the baseline. The starters play block 0.
- **State.** The block, the blocks left in the quarter for each player, the streak of each player on court (capped at the rest limit of 3 blocks, `rotation.max_consecutive_blocks`), the current lineup and the context.
- **Contexts.** Balanced, playmaking and rebounding. The chance that the context stays is `substitutions.persistence` (0.6). The other 2 contexts share the rest.
- **Action.** Any 5 players with blocks left in the quarter. The rest rule is strict when a lineup that completes the quarter exists.
- **Reward.** The production weights (`rotation.weights`) times the predictions, plus a context bonus of 0.4 times the assists (playmaking) or the rebounds (rebounding). The fatigue factor (`substitutions.fatigue`) and 4/48 scale it. Each player who enters costs `substitutions.substitution_cost`. Block 0 is free.
- **Solution.** Backward dynamic programming with memoisation gives the exact policy.
- **State cap.** `substitution_mdp.max_states` (20,000) counts both memos. A game with more states stops quickly, and `error` holds a message.

**The policies.** The answer compares 3 policies on the exact expected value: the MDP, the fixed timeline and the greedy policy (the best immediate reward). `simulated_gain` is the mean of the MDP value minus the fixed timeline value on `substitution_mdp.paths` (500) identical context paths. It also holds the 95% interval (`low` and `high`) and the number of `paths`. The seed sets the paths.

**The route.** `POST /season/{team_id}/games/{game_id}/substitutions` takes `comparisons` and `locks`, like the minutes route. The seed of the simulated paths is `substitution_mdp.seed` (42) in `config.yaml`. The answer holds:

- `lock_error`: the lock problem, or null. `error`: the state cap, no timeline or no minutes plan, or null. With either one, `policies` and `paths` are empty.
- `block_minutes`, `blocks` and `contexts`.
- `policies`: `policy` (`mdp`, `fixed` or `greedy`), `label` and `expected_value`.
- `simulated_gain`: `mean`, `low`, `high` and `paths`.
- `paths`: for each context, the MDP lineups if that context held the whole game.
- `fixed`: the lineups of the fixed timeline.
- `states` and `seconds`. `seconds` is the MDP solve time only (timeline, dynamic programming and simulation), not the minutes plan.

**The cache.** `RequestCache` (`src/ai/decision/request_cache.py`) keeps the last 16 requests in the memory of one process. Each process has its own cache. `RankingService` and `MinutesService` use it, so the substitutions call does not solve the ranking and the minutes again. The cache computes outside its lock, so 2 identical requests at the same time may both compute.

**Result.** Boston at Detroit, 2025-10-26, Win now, seed 1: the expected value is 105.95 for the MDP, 105.45 for the fixed timeline and 105.41 for the greedy policy. The simulated gain is 0.50 (95% interval 0.49 to 0.51). The MDP has 216 states and takes about 0.15 to 0.2 s. Its lineups differ from the fixed timeline in 5 of 12 blocks. We removed the legacy MDP, which reordered the blocks of a CP-SAT rotation and measured no gain.

Known limits:

- An even minutes plan can exceed the state cap. The linear programming plans stay small.
- The contexts and the transition matrix are assumptions. We did not learn them from data.
- The fixed baseline uses the soft rest rule.

### Plan the rest

`RestService` (`src/ai/decision/rest_service.py`) plans who plays and who rests in the next game and the games after it. `rest_problem.py` builds the 0/1 linear program (`build_rest_problem`) and reads the plan back (`read_rest_plan`). `POST /linear-program` of the decisions service solves it (SCIP, relative gap 0). The variable x is 1 when a player plays a game. Settings are in `decision.rest` of `config.yaml`: `games` (5), `load_age` (33) and `base_weight` (0.5).

- **Horizon.** The next game plus the next games of the team, or fewer near the end of the season.
- **Goal.** The sum of value times game weight. The value is production times closeness times availability. The weight is 4p(1-p) + `base_weight`, where p is the win chance.
- **Rules.** Each game needs `decision.minutes.min_rotation` to `max_rotation` players (8 to 10). A load-managed player plays at most 1 night of each back-to-back. He is load-managed when he is tired by the minutes rule or his age is at least `load_age`. The locks apply to the next game only.
- **Baseline.** The top 10 by value play each game. A load-managed player rests on the second night of each back-to-back. `baseline_objective` is null when the baseline breaks a rule.
- **Win chances.** `HorizonChanceService` (`src/ai/prediction/horizon_chance_service.py`) builds the features with games strictly before the date of the next game and uses the stored `game_result` model.

The answer holds `lock_error` (the lock problem, or null), `error` (no plan or a stopped solver, or null), `games`, `players`, `objective`, `baseline_objective`, `back_to_back_rests` and `seconds`. It also holds `settings`. `RequestCache` keeps the last 16 requests.

Known limits:

- The value of each player is fixed from the ranking of the next game.
- The locks do not carry over to later games.
- We fixed the NaN rest days in the step 5.3 review. `build_fixture_features` now takes the last earlier game of a team from the schedule and the history together. A season opener gets real rest days (capped at 14), as in training.

### Evaluate the plan

`EvaluationService` (`src/ai/decision/evaluation_service.py`) scores 3 plans of one game on 2 scores. `evaluation.py` holds the default plan, the equal plan and the margin. The route is `POST /season/{team_id}/games/{game_id}/evaluation`. It takes `comparisons` and `locks`, like the minutes route.

**The plans:**

- **Chosen.** The minutes plan in use, with the starters of the ranking.
- **Default.** The top 5 by predicted points start. The top 10 by production play, and the minutes follow the production share. It is a port of the browser `defaultMinutes`. Keep the 2 in step.
- **Equal.** The same players as the default plan, with equal minutes. Each player gets 24 minutes, rounded down to a step of 4. Leftover steps go to the best production.

The default and equal plans honour only the "out" locks. They ignore starter locks, tired players and doubtful players. A plan that breaks a limit has `limits_met` false, and the service does not repair it.

**The scores:**

- **Plan value (`objective`).** The minutes objective: production times closeness times availability times minutes, summed over the players.
- **Predicted margin (`margin`).** A fixed formula in `ai/decision/evaluation.py`, not a trained model: (win chance - 0.5) x 20, plus the sum of (`plus_minus_per_48` / 5) x minutes / 48. A player with no `plus_minus_per_48` counts 0.

**The answer** holds:

- `lock_error`: the lock problem, or null. `error`: no minutes plan to evaluate, or null. With either one, `plans` and `players` are empty.
- `win_chance`.
- `plans`: `plan` (`chosen`, `default` or `equal`), `label`, `starters`, `minutes` (`player_id` and `minutes`), `objective`, `margin` and `limits_met`.
- `players`: `player_id`, `name`, `position`, `points`, `production` and `plus_minus_per_48`.
- `best_objective` and `best_margin`: the plan with the highest score among the plans that meet the limits, or null.

`RequestCache` keeps the last 16 requests.

**Result.** Boston at Detroit, 2025-10-26, Win now, seed 1:

| Plan | Plan value | Predicted margin |
|---|---|---|
| Chosen | 2977.9 (best) | +3.3 |
| Default | 2819.0 | +3.9 |
| Equal | 2181.4 | +4.0 (best) |

The 2 scores choose different plans. The plan value rewards predicted box-score production. The margin rewards players whose team does well when they play. The Evaluate page shows both scores and a line "The plans disagree".

Known limits:

- The margin is a fixed formula, not a trained model. It is linear in minutes and uses the season plus-minus. Phase 6 will check its accuracy.
- The game review of past games still uses the browser `defaultMinutes` and `planMargin`.

### Score the predictions

`PredictionErrorService` (`src/ai/prediction/prediction_error_service.py`) scores the predictions of every game of a team in the last season against the real results. The route is `GET /season/{team_id}/prediction-errors` (`src/ai/prediction/routes/prediction_errors.py`). Every prediction uses only earlier days, and the stored models are fit on earlier seasons, so nothing leaks.

**The answer** holds `team_id`, `game_result_technique`, `player_technique` and `games`. `games` has one row for each game of the team, in date order:

- `game_id`, `date`, `opponent_id` and `home`.
- `win_chance`, `won`, `correct`, `log_loss` and `brier`. `correct` is true when a chance of 0.5 or more equals `won`. The log loss clips the chance to 1e-15 and 1 - 1e-15.
- `stats`: the sums of the absolute errors of `points`, `rebounds` and `assists`, and `players`, the count of players who played and had a prediction. These are the same rules as the game review in `review.ts`.
- `availability`: `hits`, `total` and `played` among the rated players. A player is expected to play at a chance of 0.5 or more.

**Pool the rows.** The MAE of a stat is the sum of the error sums divided by the sum of `players`. Log loss and Brier are means over the games. The Season page does this for the games before the replay point.

**Time.** The service builds the result on each call. It keeps no cache, so a retrained model takes effect at once. The first call after a start also builds the prepared tables and the player tables. Status 404 when the team is not found or a stored model is missing and 422 for invalid data. We have not timed the call with stored models.

**Result.** Boston, measured before the move to stored models, with logistic regression for the game result and linear regression for the player stats. The stored player model is now ridge regression, so the numbers can differ:

| Measure | Full season | After 2 games |
|---|---|---|
| Win accuracy | 70.7% (58 of 82) | 50.0% (1 of 2) |
| Log loss | 0.587 | 0.731 |
| Brier | 0.199 | 0.269 |
| MAE points | 4.74 | 5.12 |
| MAE rebounds | 2.10 | 1.69 |
| MAE assists | 1.29 | 1.09 |
| Availability accuracy | 85.3%, against 80.1% for "always plays" | 55.6%, against 81.5% for "always plays" |

Known limits:

- A game with no player rows shows zero counts.

### Simulate the expected wins

`ExpectedWinsService` (`src/ai/prediction/expected_wins_service.py`) gives the spread of the final wins of a team. `expected_wins.py` holds the math. The route is `GET /season/{team_id}/games/{game_id}/expected-wins`, where `game_id` is the next game. Settings are in `expected_wins` of `config.yaml`: `simulations` (10,000) and `seed` (42).

- **Record.** `wins_so_far` and `games_played` come from the real games before the next game. `games_left` counts the next game and the games after it.
- **Win chances.** `HorizonChanceService` gives the chance of each remaining game. It uses the stored `game_result` model and builds the features only from games before the date of the next game. All remaining games use this same cutoff, so nothing leaks. The rest plan and this service share it.
- **Exact distribution.** A dynamic program gives the Poisson-binomial distribution of the wins. `mean` is `wins_so_far` plus the sum of the chances. `std` is the square root of the sum of p(1-p).
- **Simulation.** A Monte Carlo run plays the remaining games `simulations` times, with a win in each game at its chance. `simulated_mean` is the mean of the totals.
- **Interval.** `interval` holds the 5th and 95th percentiles of the simulated totals, with the `inverted_cdf` method. The bounds are integers and cover at least 90% of the runs.
- **Check.** `distribution` holds the exact and the simulated value for each total of wins. `max_difference` is the largest gap between them.

The answer also holds `games` (for each remaining game: `game_id`, `date`, `opponent_id`, `home` and `win_chance`), `actual_final_wins` (the real final total, which is the future of a replay), `simulations`, `seed` and `seconds`.

**Time.** The service keeps the result for each team and game in a `RequestCache`. The first call after a start takes about 1.5 to 2 minutes. A warm call with a new game takes under 10 s, and a cached call is instant. Status 404 when the game is not a game of the team and 422 for invalid data.

**Result.** Boston, with a real final record of 56-26:

| Start point | Record before | Exact mean | 90% range | Largest gap |
|---|---|---|---|---|
| First game | 0-0 | 45.1 | 38 to 52 | 0.6 points |
| Game 56 (2026-02-22) | 36-19 | 52.8 | 49 to 57 | 0.6 points |

At the season start, the real 56 wins fall outside the 90% range. The features at the cutoff hold no game of the current season, only the strength of the previous season, and the forecast of the whole season stays frozen at that point. From game 56, the real 56 wins fall inside the range. Phase 6 will check this calibration across seasons.

Known limits:

- The chances of all the remaining games stay frozen at the cutoff, so the form of the team does not update during the simulated season.
- The games are independent in the simulation.

### Data schema

The data schema lives in `config.yaml`. `src/config.py` holds its types and loaders. The app reads it once at start. A column is `name: pandas type`. The code reads and writes only these columns, in this order.

| Section | What it holds |
|---|---|
| `raw` | For `games`, `team_statistics` and `player_statistics`: the `file` path relative to `DATA_DIR` (`kaggle_eoinamoore_historical_nba/Games.csv`, `.../TeamStatistics.csv` and `.../PlayerStatistics.csv`) and the `columns` to read. The other columns are ignored. IDs are read as text. |
| `prepared` | The prepared tables, with snake_case names. `games` has one row for each regular season game, with `season_start`, `home_win` and `split`. `team_games` has one box score row for each team in each game. `player_games` has one box score row for each player in each game, with `minutes`, `plus_minus` and `participation_status`. Each table has `rename` (raw name to prepared name) and `columns`. |
| `features` | The feature table. `keys` are the key columns (`game_id`, `game_date`, `season_start`, team IDs, `home_win`, `split`). `windows`, `metrics` and `context` build the 45 base model columns: `diff_<window>_<metric>` for each window and metric, then the context columns. `strength` holds the 3 extra columns, home minus away (see [Game result features](#game-result-features)). Features use only games on earlier days. |
| `player_features` | The player feature table. `targets` are the statistics to predict. `history` are the statistics that are averaged over the `windows` (the last 5 and the last 10 games of the player in the season). `min_games` is the number of earlier games that a row needs. They build the 17 model columns: `home`, `history_count`, `rest_days`, then `<stat>_last<window>`. |

The `training` section holds the validation season, the test season and the default specs. Preparation (`src/preparation/clean_data.py`) drops a row that breaks a rule, for example a game with a tied score, a team that is not in the game, a box score that does not match the game score, or a player row with a missing player ID or negative minutes. A missing team ID of a player is repaired only when the home flag and the city and name of both teams match the game.

## Check the code

| Task | Command |
|---|---|
| Run the tests | `uv run pytest` |
| Find lint errors | `uv run ruff check .` |
| Check the types | `uv run ty check` |
| Fix the formatting | `uv run ruff format .` |

## Configure the backend

The backend reads these environment variables when it starts:

| Variable | Default | Meaning |
|---|---|---|
| `APP_NAME` | `Playgorithm` | Name shown in the API documentation |
| `APP_VERSION` | `0.1.0` | Version returned by `/health` |
| `CORS_ORIGINS` | `http://localhost:4173,http://localhost:5173` | Comma-separated addresses that may call the API from a browser |
| `APP_HOST` | `127.0.0.1` | Address the server listens on |
| `APP_PORT` | `8000` | Port the server listens on |
| `DATA_DIR` | the `data/csv` folder of the repository | Folder with the raw CSV files that training reads |
| `ML_URL` | `http://localhost:8001` | Address of the [ML service](../ml/README.md). Docker Compose sets it to `http://ml:8001`. |
| `DECISIONS_URL` | `http://localhost:8002` | Address of the [decisions service](../decisions/README.md). Docker Compose sets it to `http://decisions:8002`. |
| `CONFIG_FILE` | `config.yaml` in the backend folder | File with the data schema |

CORS (cross-origin resource sharing) lets the frontend, which runs on another port, call the API.

### Use a `.env` file

You can set these variables in `backend/.env`:

1. Go to the folder: `cd backend`
2. Copy the example file: `cp .env.example .env` (on Windows PowerShell: `Copy-Item .env.example .env`)
3. Edit `.env` with your values.

`src/main.py` loads the file with python-dotenv when it starts. A variable that is already set in the environment wins over the same variable in `.env`. The file is optional, and the defaults in the table apply when a variable is missing.

Docker Compose also passes `backend/.env` to the container when the file exists. Compose starts without it. Do not commit `.env`. The `.env.example` file is safe to commit.

## Code organisation

We organise the code by path of the data: preparation, features, training, prediction, decision and the data the web app reads. Each folder holds its dataclasses, its services and its logic. Each folder with routes holds them in `routes/<topic>.py`.

```
src/
  main.py           create_app(settings, ml_client, decisions_client): builds every service, the error handlers and the routers; starts uvicorn
  dependencies.py   one get_x_service(request) provider and one XServiceDep alias for each service
  settings.py       Settings, read from environment variables
  config.py         the types and loaders of config.yaml
  errors.py         the error classes
  train.py          python src/train.py: sends the default specs to the ML service
  preparation/      clean_data.py, raw_data_repository.py, raw_data_service.py, prepared_data_service.py
  features/         game_features.py, player_features.py, availability_features.py
  ai/               ml_client.py (MlClient, the client of the ML service),
                    decisions_client.py (DecisionsClient, the client of the decisions service)
  ai/training/      training.py, training_service.py, routes/
  ai/prediction/    prediction.py, win_chance_service.py, horizon_chance_service.py, game_players_service.py,
                    prediction_error_service.py, expected_wins.py, expected_wins_service.py, routes/
  ai/decision/      planning.py, starters.py, assignment.py, ranking_service.py,
                    minutes_*.py, substitution_mdp*.py, rest_*.py, evaluation*.py, request_cache.py, routes/
  data/             health.py, season.py, season_service.py, table_service.py, table_view.py, routes/
tests/              tests run with pytest
```

What each folder does:

- **`preparation/`** applies only the common fixes of the raw CSV files: types, renames, ids, dates, missing ids and scores, duplicates, regular season games and minutes. It builds the `games`, `team_games` and `player_games` tables.
- **`features/`** builds the model inputs and targets: the game, player and availability features and the fixtures.
- **`ai/training/`** sends the training to the ML service and lists the stored models for the Models page. It holds no model code. See [Train the models](#train-the-models).
- **`ai/prediction/`** calls the stored models of the ML service by name, once for each request. It gives the win chance, the horizon chances, the players, the prediction errors and the expected wins.
- **`ai/decision/`** holds the starting five, the minutes plan, the MDP, the rest plan and the evaluation. The starting five, the minutes plan and the rest plan build 0/1 linear programs. The decisions service solves them. AHP and TOPSIS also run in that service. The backend has no OR-Tools.
- **`data/`** reads the tables for the web app: the season, the health check and the tables of the Data page.

Caches in memory (each process has its own):

- `RequestCache` (`ai/decision/request_cache.py`) keeps the last 16 requests. `RankingService`, `MinutesService`, `RestService`, `EvaluationService` and `ExpectedWinsService` use it.
- `RankingService` keeps the criteria correlations.
- `GamePlayersService` keeps the grouped played games of the players.
- `PreparedDataService` and `RawDataService` keep their tables. `TableService` keeps the catalogue and the table summaries.
- A cache of a decision service can hold a result from an old model. Restart the backend after you train a model again.

Rules for the code:

- Keep the code plain: no metaclasses, no `setattr` or `getattr` tricks, no dynamic imports and no monkey patching.
- Pass each dependency in the constructor. `create_app` in `main.py` builds every service by hand and keeps it on `app.state`. It registers one exception handler for each error class in `errors.py` and includes one router for each route file.
- Routes get a service by injection: `dependencies.py` holds `get_x_service(request)` and the `XServiceDep = Annotated[X, Depends(...)]` alias of each service.
- A route file has `router = APIRouter(tags=[...])` and one decorated function for each route. A route holds no logic. It returns a dataclass directly. The backend has no response schemas and no `to_*` converters. A request body is a Pydantic class in the route file.
- Services never import FastAPI. A folder may import another folder (for example, `ai/decision` uses `ai/prediction`).
- Build the app in tests with `create_app(settings, ml_client, decisions_client)` from `main`. The tests in `tests/` do this in `conftest.py`, with a fake `MlClient` and a `FakeDecisionsClient`. The fake solves a 0/1 program of up to 40 variables by brute force.
- Import from the folders directly, for example `from ai.ml_client import MlClient`. The `src` folder is on the Python path, so never write `from src.`.
