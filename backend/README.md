# Backend

The backend is a Python API (application programming interface) for the Playgorithm coach management system. We build it with FastAPI, manage it with uv and check it with ruff and ty.

## Run with Docker

From the repository root, run:

```bash
docker compose up -d --build backend
```

Docker starts the `db`, `ml` and `decisions` services first. The backend calls the ML service at `ML_URL` (`http://ml:8001` in Docker) and the decisions service at `DECISIONS_URL` (`http://decisions:8002` in Docker). The prediction routes need stored models, so run `python src/train.py` on your computer once the services run (see [Train the models](#train-the-models)).

The API answers at [http://localhost:8000](http://localhost:8000). `GET /health` returns `status`, `version`, `services` and `models` (see the route table). The interactive API documentation is at [http://localhost:8000/docs](http://localhost:8000/docs).

## Run on your computer

You need [uv](https://docs.astral.sh/uv/). uv installs Python 3.13 for you if you do not have it.

1. Go to the folder: `cd backend`
2. Install the dependencies: `uv sync`
3. Start the database and the ML service (see the [ML service README](../ml/README.md)).
4. Start the decisions service (see the [decisions README](../decisions/README.md)). The plan and substitutions routes need it.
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

The endpoints read the raw data in `DATA_DIR`, call the ML service for the stored models and call the decisions service for the genetic algorithm. See [Train the models](#train-the-models). Each route returns a dataclass as it is. The backend has no separate response schemas.

| Method and path | What it returns | Source |
|---|---|---|
| `GET /health` | The answer holds `status` (`ok`, or `degraded` when a service is down), `version`, `services` (`ml`, `decisions` and `database`, each true or false) and `models` (one entry for each model of the `training` section of `config.yaml`, true when the ML service has it). Each check has a 2 second timeout and never raises. The decisions service has no health route, so the check reads its `/openapi.json`. The ML check lists its models. The database check runs `SELECT 1`. | the ML service, the decisions service and the database |
| `POST /training` | Send one `TrainingSpec` body to the ML service, which trains and stores the model. Returns its summary. See [Train the models](#train-the-models). | the ML service (`POST /train`) |
| `GET /training/models` | The summaries of every stored model | the ML service (`GET /models`) |
| `GET /training/models/{name}` | The summary of one stored model. Status 404 for a missing model. | the ML service (`GET /models/{name}`) |
| `GET /data/catalogue` | Every CSV file in `DATA_DIR`, with its source, size and column count. It reads only the file headers. | CSV files in `DATA_DIR` |
| `GET /data/injury-audit` | One entry for each season with a report file: `season` (start year), `rows`, `player_rows`, `matched_ids` and `games_with_report`. Preparation computes the counts and stores them in the table `injury_audit`, so the route reads a few rows. The list is empty before the first preparation. | the table `injury_audit` of the database |
| `GET /data/raw` | The 4 raw tables that training reads | raw CSV files in `DATA_DIR` |
| `GET /data/raw/{name}/summary` | Summary of one raw table: rows, column types and missing values | raw CSV file in `DATA_DIR` |
| `GET /data/raw/{name}/rows` | Rows of one raw table. Query: `limit` and `offset`. | raw CSV file in `DATA_DIR` |
| `GET /data/processed` | The 3 prepared tables: games, team games and player games | raw CSV files in `DATA_DIR` |
| `GET /data/processed/{name}/summary` | Summary of one prepared table: rows, column types and missing values | raw CSV files in `DATA_DIR` |
| `GET /data/processed/{name}/rows` | Rows of one prepared table. Query: `limit` and `offset`. | raw CSV files in `DATA_DIR` |
| `GET /season/{team_id}/games/{game_id}/players` | The players of one game, for either team of the game, with their form before the game, a prediction and the chance that each player plays (`availability`). See [Describe the players of a game](#describe-the-players-of-a-game). Status 404 when the game is not a game of the team, 422 for invalid data. | prepared games and player games tables, raw players table, the `player_performance` and `availability` models of the ML service |
| `POST /season/{team_id}/games/{game_id}/plan` | Plan the starting five and the minutes of one game together with the genetic algorithm (GA) of the decisions service. See [Plan the game](#plan-the-game). Body: `locks`. The answer holds `lock_error`, `players`, `plan` (`starters`, `minutes`, `objective`, `feasible`, `seconds` and `history`, or null) and the `limits`. Status 404 when the game is not a game of the team and 422 for invalid data. | the players of the game (see `GamePlayersService`) and the decisions service |
| `POST /season/{team_id}/games/{game_id}/substitutions` | Plan the substitution order of one game with an exact finite-horizon MDP (Markov decision process), from the GA plan. See [Plan the substitutions](#plan-the-substitutions). Body: `locks`. The answer holds `lock_error`, `error`, `block_minutes`, `blocks`, `contexts`, `paths`, `expected_value`, `states` and `seconds`. Status 404 when the game is not a game of the team and 422 for invalid data. | the GA plan and the players of the game (see `PlanService`) |
| `GET /season/{team_id}/prediction-errors` | The running error of the predictions: one row for each game of the team in 2025-26, in date order, with the win chance scores (`win_chance`, `won`, `correct`, `log_loss`, `brier`), the mean absolute error of the player stats (`stats`: `points`, `rebounds`, `assists` and `players`) and the availability counts (`availability`). The top level holds `game_result_technique` and `player_technique`. See [Score the predictions](#score-the-predictions). The service builds the result on each call and reads the 4 stored models from the ML service once for the call. A call can take minutes. Status 404 when the team is not found or a model is not stored and 422 for invalid data. | the win chance and the players of every game, and the real box scores (see `PredictionErrorService`) |
| `GET /season/{team_id}/games/{game_id}/expected-wins` | The spread of the final wins of the team, where `game_id` is the next game. See [Simulate the expected wins](#simulate-the-expected-wins). The answer holds `wins_so_far`, `games_played`, `games_left`, `games` (the remaining games with `win_chance`), `mean`, `simulated_mean`, `std`, `interval` (`low` and `high`), `distribution` (`wins`, `exact` and `simulated`), `max_difference`, `simulations`, `seed`, `seconds`, `sigma` (always 0: the games are simulated as independent) and `target_probability`. The optional query `target` (an integer) gives `target_probability`, the chance of at least `target` final wins, from the exact distribution. It is null without a target. The first call after a start takes about 1.5 to 2 minutes. Status 404 when the game is not a game of the team and 422 for invalid data. | the win chances of the remaining games (see `ExpectedWinsService` and `HorizonChanceService`) |
| `GET /season/{team_id}/games/{game_id}/box-score` | The real box score of the team in one game: for each player `player_id`, `name`, `played`, `minutes`, `points`, `rebounds` and `assists`. A player who did not play has 0 in every value. Lines are sorted by minutes. The Season page uses it only in the game review. Status 404 when the game is not a game of the team, or has no result yet (a game that is only in the schedule). | prepared games and player games tables |
| `GET /season/{team_id}/win-chance/{game_id}` | The chance that the team wins one game of the last season of the data view. The answer holds `game_id`, `home`, `win_probability`, `margin`, `sigma`, `technique`, `cutoff` (the day before the game: the last day of data the prediction may use), `drivers` and `intercept`. The stored `game_result` model of the ML service predicts the home margin from the feature row of that game. `margin` is that margin from the side of the team. `sigma` is the standard deviation of the validation errors of the margin, and `win_probability` is the chance that a normal margin with this mean and `sigma` is above 0. `drivers` holds the 5 largest pushes on the margin: each is the coefficient of a feature times its distance from the train mean, in points, with a `label`. `intercept` holds the home edge and the other features, so `intercept` plus the driver points is `margin`. Status 404 when the game is not a game of the team or the model is not stored, 422 for invalid data. | prepared game features and the ML service |
| `GET /data/features` | The 3 feature tables: game features, player features and availability features | raw CSV files in `DATA_DIR` |
| `GET /data/features/{name}/summary` | Summary of one feature table | raw CSV files in `DATA_DIR` |
| `GET /data/features/{name}/rows` | Rows of one feature table. Query: `limit` and `offset`. | raw CSV files in `DATA_DIR` |
| `GET /season/{team_id}/games` | The real regular season games of a team in the last season of the data view (2025, that is 2025-26). The answer holds `season_start`, `team_id` and `games`. Each game has `game_id`, `date`, `home`, `opponent_id`, `team_score` and `opponent_score`. `teams` maps the team id of the team and of each opponent to `city`, `name` and `abbr`. `abbr` comes from the `teams` table (an empty string when a team has no row in it). Each game also has `tip`, the start time (`HH:MM`, US Eastern) from the `schedule` table, or null when the schedule has no such game. Games are sorted by date, then by game id. Status 404 when the team has no games. | the `games`, `teams` and `schedule` tables of the database |
| `GET /season/{team_id}/roster` | The real roster of a team before a date. Query: `before` (required, `YYYY-MM-DD`). A player is on the roster when his most recent played game of the last season of the data view before that date was for the team, so the roster follows trades. Each player has `player_id`, `name`, `position` (the most frequent starting position, or null), `games`, `starts`, `minutes`, `points`, `rebounds` and `assists` (averages over his games for this team) and `last_game_date`. Players are sorted by minutes. The list is empty before the first game. Status 404 for an unknown team and 422 for a missing or invalid date. The first call can take about a minute when the prepared player games table is not built yet. | prepared games and player games tables (see `SeasonService`), raw players table (see `RawDataService`) |
| `GET /season/{team_id}/players/{player_id}` | What is known about one player before a date, for the player page. Query: `before` (required, `YYYY-MM-DD`) and `season` (optional, the start year of an earlier season; the last season by default, echoed as `season_start`). `games`: his box score rows of that season before the date, with any team (a traded player keeps his games with the other team), each with `opponent_id`, `home`, `team_score`, `opponent_score`, `start`, `played` (false for a row with no minutes, true for 0 minutes: a few seconds) and his minutes, points, rebounds and assists. `seasons`: per game averages of each earlier regular season and team (`games`, `minutes`, `points`, `rebounds`, `assists`, `fg_pct`, `three_pct`, `plus_minus`); a game counts when he has minutes, also 0 minutes (a few seconds), and not when the minutes are missing (did not play). `reports`: his lines in the injury reports of that season, with any team, up to the date. Also `name`, `position` (G, F, C joined by a dash), `birth` and `age`. Status 404 for an unknown team or player and 422 for a missing or invalid date. | prepared games, player games and injury reports tables (see `SeasonService`), raw players table (see `RawDataService`) |

`RawDataService` reads each raw table once, on first use, and keeps it in memory. It uses one lock for each table.

`PreparationService` (`src/preparation/preparation_service.py`) builds the tables from the raw tables, and `POST /preparation` writes the 10 of them to the PostgreSQL database: games, team games, player games, game features, player features, availability features, the schedule, the teams, the injury reports and the injury audit. The Processed tab lists games, team games, player games, schedule, teams and injury reports. Read the [data guide](../docs/DATA_GUIDE.md) for the sources and for the injury report cutoff rule. The tables are created from `database/init/schema.sql` when the database volume is created. After you add a table there, reset the volume or create the table by hand, then run `POST /preparation`. The services that need a table read it from the database on each call. `src/data/table_view.py` holds the summary and page functions that the raw and prepared tables share.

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
| Name | Data | Target | Technique | Features | Train seasons |
|---|---|---|---|---|---|
| `game_result` | `game_features` | `home_margin` | linear regression | 13: the margins, the strength, the context and `diff_plan` | 2004 to 2023 |
| `player_performance` | `player_features` | `points`, `rebounds_total`, `assists` | ridge regression | all 19 | 1985 to 2023 |
| `player_minutes` | `player_features` | `minutes` | ridge regression | all 19 | 1985 to 2023 |
| `availability` | `availability_features` | `played` | logistic regression | all | every season of the table to 2023 |

The choices come from [the feature study](../notebooks/03_feature_study.ipynb). The prediction routes read these 4 names.

A spec may also hold `features` (the model columns to use; empty means every model column of the table), `first_season` and `exclude_seasons` (they narrow the train seasons). A feature that is not a model column of the table gives status 422.

`TrainingService` (`src/ai/training/training_service.py`) turns a spec into a `/train` request: the table name, the features, the target, the technique, the parameters and the split by `season_start` (train before 2024, validation 2024, test 2025, from `training.validation_season` and `training.test_season`, with the first season and the excluded seasons of the spec). The ML service reads the table from PostgreSQL, fits the model on the train rows and scores it on the validation rows. Then it fits the model again on the train and validation rows, scores it on the test rows and stores that final model. See the [ML service contract](../docs/ML_SERVICE.md) for the pipeline and the metrics.

| Route | What it does |
|---|---|
| `POST /training` | Sends the spec in the body to the ML service and returns the summary of the stored model |
| `GET /training/models` | Lists the summaries of the stored models |
| `GET /training/models/{name}` | Returns one summary. Status 404 for a missing model. |

### Game result features

The base set has 45 columns. The table `game_features` also holds 4 more columns that describe the strength of each team, as home minus away. They use only games on earlier days.

| Column | Meaning |
|---|---|
| `diff_previous_win` | The win share in the previous regular season. |
| `diff_previous_margin` | The margin per game in the previous regular season. |
| `diff_opponent_adjusted_margin` | The margin per game of the team this season, plus the mean current margin per game of its earlier opponents. These are plain averages, not a rating system. |
| `diff_plan` | The expected production of the players of the team in the game: for each player with a row in `player_features`, the points, rebounds and assists of his last 10 games times the `rotation.weights`. Step 5 will use the planned minutes. |

The previous season values are blank for 2019-20, and the ML service fills them with the mean of the train rows (the mean imputer). The previous season of 2020-21 is the shortened 2019-20 bubble season.

The table also holds the target `home_margin` (the home score minus the away score). The stored `game_result` model reads the 13 columns of its spec in `config.yaml`.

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

- **Roster.** The list uses only what is known before the game, so it does not read the box score of the game. A player is listed when his most recent game before the day of the game was for the team and is one of the last 10 games of the team before that day, counted across seasons (a row in `player_games` with any minutes; `ROSTER_TEAM_GAMES`), or when he is on the injury report of the team for the game. A player who is out stays in the list with his status. The game can be a game of the schedule that is not played yet. The first game of a season uses the end of the previous season.
- **Earlier games only.** Every value uses only games strictly before the date of the game.
- **Values of a player.** `minutes`, `points`, `rebounds` and `assists` are averages of the last 10 games. `fatigue` is the minutes of his last 3 played games within 7 days. `days_since_last_game` counts the days since his last game. `form` is the production per game in the last 3 games minus the production per game in the last 10 games. It is 0 when a value is missing. (The old definition was a ratio. It gave extreme values to bench players with small numbers.) `position` is his most frequent starting position, or the position flag of the raw players table. `age` comes from `birthDate` of the raw players table.
- **Prediction.** A player with at least 5 games this season gets the prediction of the stored `player_performance` model, with `source` set to `model`. Any other player with an earlier game gets his last-10 averages, with `source` set to `average`. A player with no earlier game has no prediction, and his averages are null.
- **Spread.** The `spread` of a model prediction is the validation MAE (mean absolute error) of the stored `player_performance` model for each statistic. It is null for an average.
- **Ranges.** `ranges` holds `points`, `rebounds` and `assists`, each as `{value, low, high}`. `value` is the prediction. The 80% range is `value` plus or minus 1.28 x 1.25 x the validation MAE (1.28 is the 80% point of a normal error, and the standard deviation is about 1.25 times the MAE). `low` is not below 0. `ranges` is null for a player with no prediction.
- **Value per minute.** `value_per_minute` is the predicted points, rebounds and assists times the `rotation.weights`, times `availability`, over `minutes`. The plan uses the same value (`value_per_minute` in `game_players_service.py`). It is null for a player with no prediction or no minutes.
- **Injury status.** `status` and `status_reason` come from the `injury_reports` table: the last report before 00:00 US Eastern of the day of the game. `report_time` of the answer is the time of that report. `report_time` null means that no report was read for the team. `status` null with a `report_time` means that the player was not on the last report. The plan and the substitutions treat a player with the status `Out` like a coach lock `out`. A coach lock on that player wins. `Doubtful` and `Questionable` players follow the availability rule. The names of players who are only on the report are turned from `Last, First` into `First Last`. A played game takes its date from the `games` table. The schedule date counts only for a game with no result.
- **Minutes.** `minutes_prediction` is `{value, low, high}` from the stored `player_minutes` model, for a player with a model prediction. The 80% range uses the validation MAE of minutes, like the stat ranges. It is null for the other players.
- **Not read yet.** `role` is null: no player roles exist yet. `cutoff` is the day before the game.

- **Availability.** Each player also has `availability`, the chance that he plays the game, rounded to 2 decimals. It comes from the stored `availability` model. The features use his listed games before the date of the game.
The answer holds `game_id`, `team_id`, `date`, `technique`, `report_time` and `players`. The first call after a start also builds the prepared tables and the player tables.

### Plan the game

`PlanService` (`src/ai/decision/plan_service.py`) plans the starting five and the minutes of one game together. It uses the players that `GamePlayersService` returns. A player with no prediction, no earlier game or no predicted minutes is left out. The decisions service runs a generic genetic algorithm (GA) and knows no basketball. The backend turns each player into an item with options, sends the problem through `DecisionsClient.genetic_algorithm(items, limits, settings)` (`src/ai/decisions_client.py`) and reads the choices. The setting `DECISIONS_URL` holds the address (default `http://localhost:8002`). The contract is in [docs/DECISIONS_SERVICE.md](../docs/DECISIONS_SERVICE.md). A status 400 from the service becomes an `InvalidDataError` (status 422).

- **Options.** Each player has the options `bench` (value 0), `play_<m>` (a bench player plays `m` minutes) and `start_<slot>_<m>` (he starts in the slot G, F or C and plays `m` minutes).
- **Value.** The value per minute is the production (points + 1.2 rebounds + 1.5 assists) times the chance to play, divided by the predicted minutes. The value of `play_<m>` is the value per minute times `m`. A `start_<slot>_<m>` option also multiplies by the fit: 1 in a slot of his own position and `off_position_fit` (0.8) in any other slot.
- **Minutes.** A player plays 0 minutes, or 8 to 36 in steps of 4. A starter plays at least 20. A tired player plays at most 28. A player is tired when his fatigue is 100 or more, or when he has no rest day.
- **Limits.** The total is 240 minutes. The rotation has 8 to 10 players. The starting five has 2 G, 2 F and 1 C.
- **Locks.** A player locked `out` has only `bench`. A player locked `starter` has only `start_*` options. A player with a chance to play under `availability_threshold` (0.5) has no `start_*` option, unless he is locked `starter`.
- **Settings.** The limits are in `decision.minutes` of `config.yaml`. The GA settings are in `decision.genetic_algorithm`: `population` (100), `generations` (300), `tournament` (3), `elites` (2), `mutation_rate` (0.05), `penalty` (1000) and `seed` (42). The same seed gives the same plan.

`POST /season/{team_id}/games/{game_id}/plan` takes the body `{"locks": {...}}`. `locks` maps a player id to `"out"` or `"starter"`. A player with no lock is free. The answer holds:

- `lock_error`: a text when the locks make a plan impossible, or null. `plan` is then null. A lock error does not fail the call. It happens when a player locked `starter` has no prediction, when more than 5 players are locked `starter`, when fewer players are available than the rotation needs, when a locked starter cannot play the minimum minutes of a starter, or when fewer than 5 players can start.
- `players`: for each player, `player_id`, `name`, `position`, `production`, `availability`, `predicted_minutes`, `value_per_minute`, `tired` and `can_start`.
- `plan`: `starters` (`player_id` and `slot`), `minutes` (`player_id` and `minutes` for every player, 0 for the bench), `objective` (the sum of the chosen values), `feasible` (true when every limit holds), `seconds` (the solve time of the GA) and `history` (the best fitness of each generation). A plan that breaks a limit is not an error. It comes back with `feasible` set to false.
- `limits`: the limits of the game (`total`, `min_player`, `max_player`, `min_rotation`, `max_rotation`, `max_tired`, `min_starter` and `step`).

Known limits:

- The GA is a heuristic. It does not prove the optimum.
- The objective is linear in the minutes, so the best players tend to get the cap of 36 minutes.

### Plan the substitutions

`SubstitutionMdpService` (`src/ai/decision/substitution_mdp_service.py`) plans the order of the substitutions of one game. It reads the GA plan from `PlanService` (see [Plan the game](#plan-the-game)), so the minutes of each player do not change. The MDP (`substitution_mdp.py`) chooses the 5 players of each block. A plan that breaks a limit has no substitution order. The backend has no CP-SAT solver.

**The model:**

- **Blocks.** The game has 12 blocks of 4 minutes (`rotation.block_minutes`). A player with m minutes plays m/4 blocks.
- **Budgets.** A greedy timeline (`build_timeline`) spreads the blocks of each player over the game. The MDP keeps only the number of blocks that each player plays in each quarter. The starters play block 0.
- **State.** The block, the blocks left in the quarter for each player, the streak of each player on court (capped at the rest limit of 3 blocks, `rotation.max_consecutive_blocks`), the current lineup and the context.
- **Contexts.** Balanced, playmaking and rebounding. The chance that the context stays is `substitutions.persistence` (0.6). The other 2 contexts share the rest.
- **Action.** Any 5 players with blocks left in the quarter. The rest rule is strict when a lineup that completes the quarter exists.
- **Reward.** The production weights (`rotation.weights`) times the predictions, plus a context bonus of 0.4 times the assists (playmaking) or the rebounds (rebounding). The fatigue factor (`substitutions.fatigue`) and 4/48 scale it. Each player who enters costs `substitutions.substitution_cost`. Block 0 is free.
- **Solution.** Backward dynamic programming with memoisation gives the exact policy.
- **State cap.** `substitution_mdp.max_states` (50,000 in `config.yaml`) counts both memos. A game with more states stops, and `error` holds a message. A plan with minutes spread over 9 or 10 players can exceed the cap.

**The route.** `POST /season/{team_id}/games/{game_id}/substitutions` takes the body `{"locks": {...}}`, like the plan route. The answer holds:

- `lock_error`: the lock problem, or null. `error`: a plan that breaks a limit, no timeline or the state cap, or null. With either one, `paths` is empty.
- `block_minutes`, `blocks` and `contexts`.
- `paths`: for each context, the MDP lineups (the player ids of each block) if that context held the whole game.
- `expected_value`: the exact expected value of the MDP.
- `states` and `seconds`. `seconds` is the MDP solve time only (timeline and dynamic programming), not the GA plan.

The answer has no fixed timeline, no greedy policy and no simulated gain.

Known limits:

- The contexts and the transition matrix are assumptions. We did not learn them from data.
- An even minutes plan can exceed the state cap.

The game review of past games still uses the browser `defaultMinutes` and `planMargin`.

### Score the predictions

`PredictionErrorService` (`src/ai/prediction/prediction_error_service.py`) scores the predictions of every game of a team in the last season against the real results. The route is `GET /season/{team_id}/prediction-errors` (`src/ai/prediction/routes/prediction_errors.py`). Every prediction uses only earlier days, and the stored models are fit on earlier seasons, so nothing leaks.

**The answer** holds `team_id`, `game_result_technique`, `player_technique` and `games`. `games` has one row for each game of the team, in date order:

- `game_id`, `date`, `opponent_id` and `home`.
- `win_chance`, `won`, `correct`, `log_loss` and `brier`. `correct` is true when a chance of 0.5 or more equals `won`. The log loss clips the chance to 1e-15 and 1 - 1e-15.
- `stats`: the mean absolute error (MAE) of `points`, `rebounds` and `assists` over the players who played and had a prediction, and `players`, the count of those players. A game with none has 0 in every value.
- `availability`: `hits`, `total` and `played` among the listed players. A player is expected to play at a chance of 0.5 or more. The sample is the union of the listed players and the players who played. A listed player with no line in the box score did not play. A player who played and was not listed is a miss. A listed player who did not play has no stat error.

**Pool the rows.** The MAE of a stat over several games is the mean of the game values weighted by `players`. Log loss and Brier are means over the games. The Season page does this for the games before the replay point.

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
- **Win chances.** `HorizonChanceService` gives the chance of each remaining game. It uses the stored `game_result` model and builds the features only from games before the date of the next game. All remaining games use this same cutoff, so nothing leaks. The expected wins use it.
- **Exact distribution.** A dynamic program gives the Poisson-binomial distribution of the wins. `mean` is `wins_so_far` plus the sum of the chances. `std` is the square root of the sum of p(1-p).
- **Simulation.** A Monte Carlo run plays the remaining games `simulations` times, with a win in each game at its chance. `simulated_mean` is the mean of the totals.
- **Interval.** `interval` holds the 5th and 95th percentiles of the simulated totals, with the `inverted_cdf` method. The bounds are integers and cover at least 90% of the runs.
- **Check.** `distribution` holds the exact and the simulated value for each total of wins. `max_difference` is the largest gap between them.

The answer also holds `games` (for each remaining game: `game_id`, `date`, `opponent_id`, `home` and `win_chance`), `simulations`, `seed` and `seconds`.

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
| `raw` | For `games`, `team_statistics`, `player_statistics`, `players`, `injury_reports` and `teams`: the `file` path relative to `DATA_DIR` and the `columns` to read. The path of `injury_reports` holds `{year}`. `schedule` is a list of files, each with its `columns`. The other columns are ignored. IDs are read as text. |
| `prepared` | The prepared tables, with snake_case names. `games` has one row for each regular season game, with `season_start`, `home_win` and `split`. `team_games` has one box score row for each team in each game. `player_games` has one box score row for each player in each game, with `minutes`, `plus_minus` and `participation_status`. `schedule`, `teams`, `injury_reports` and `injury_audit` are described in the [data guide](../docs/DATA_GUIDE.md). Each table has `rename` (raw name to prepared name) and `columns`. |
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
  ai/decision/      planning.py, plan_service.py, substitution_mdp.py, substitution_mdp_service.py,
                    request_cache.py, routes/
  data/             health.py, season.py, season_service.py, table_service.py, table_view.py, routes/
tests/              tests run with pytest
```

What each folder does:

- **`preparation/`** applies only the common fixes of the raw CSV files: types, renames, ids, dates, missing ids and scores, duplicates, regular season games and minutes. It builds the `games`, `team_games` and `player_games` tables, and writes them with the 3 feature tables to the database.
- **`features/`** builds the model inputs and targets: the game, player and availability features and the fixtures.
- **`ai/training/`** sends the training to the ML service and lists the stored models for the Models page. It holds no model code. See [Train the models](#train-the-models).
- **`ai/prediction/`** calls the stored models of the ML service by name, once for each request. It gives the win chance, the horizon chances, the players, the prediction errors and the expected wins.
- **`ai/decision/`** holds the plan of the starting five and the minutes, and the MDP of the substitution order. The plan builds the items and limits of a genetic algorithm. The decisions service runs it. The MDP runs in the backend. The backend has no OR-Tools.
- **`data/`** reads the tables for the web app: the season, the health check and the tables of the Data page.

Caches in memory (each process has its own):

- `RequestCache` (`ai/decision/request_cache.py`) keeps the last 16 requests. `ExpectedWinsService` uses it.
- `GamePlayersService` keeps nothing. It reads the database on each call.
- `RawDataService` keeps its tables. `TableService` keeps the catalogue and the table summaries.
- A cache of a decision service can hold a result from an old model. Restart the backend after you train a model again.

Rules for the code:

- Keep the code plain: no metaclasses, no `setattr` or `getattr` tricks, no dynamic imports and no monkey patching.
- Pass each dependency in the constructor. `create_app` in `main.py` builds every service by hand and keeps it on `app.state`. It registers one exception handler for each error class in `errors.py` and includes one router for each route file.
- Routes get a service by injection: `dependencies.py` holds `get_x_service(request)` and the `XServiceDep = Annotated[X, Depends(...)]` alias of each service.
- A route file has `router = APIRouter(tags=[...])` and one decorated function for each route. A route holds no logic. It returns a dataclass directly. The backend has no response schemas and no `to_*` converters. A request body is a Pydantic class in the route file.
- Services never import FastAPI. A folder may import another folder (for example, `ai/decision` uses `ai/prediction`).
- Build the app in tests with `create_app(settings, ml_client, decisions_client)` from `main`. The tests in `tests/` do this in `conftest.py`, with a fake `MlClient` and a `FakeDecisionsClient`. The fake answers the genetic algorithm with a function that the test sets. The default function makes the first 5 players start.
- Import from the folders directly, for example `from ai.ml_client import MlClient`. The `src` folder is on the Python path, so never write `from src.`.
