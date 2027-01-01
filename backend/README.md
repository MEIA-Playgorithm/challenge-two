# Backend

The backend is a Python API (application programming interface) for the Playgorithm coach management system. We build it with FastAPI, manage it with uv and check it with ruff and ty.

## Run with Docker

From the repository root, run:

```bash
docker compose up -d --build backend
```

Docker starts the `db`, `ml` and `decisions` services first. The backend calls the ML service at `ML_URL` (`http://ml:8001` in Docker) and the decisions service at `DECISIONS_URL` (`http://decisions:8002` in Docker). The prediction routes need active models, so fill the tables and train the models once the services run (see [Train the models](#train-the-models)).

The API answers at [http://localhost:8000](http://localhost:8000). `GET /health` returns `status`, `version`, `services` and `models` (see the route table). The interactive API documentation is at [http://localhost:8000/docs](http://localhost:8000/docs).

## Run on your computer

You need [uv](https://docs.astral.sh/uv/). uv installs Python 3.13 for you if you do not have it.

1. Go to the folder: `cd backend`
2. Install the dependencies: `uv sync`
3. Start the database and the ML service (see the [ML service README](../ml/README.md)).
4. Start the decisions service (see the [decisions README](../decisions/README.md)). The plan, game read, substitutions, next games and trade routes need it.
5. Fill the tables and train the models: `uv run python src/prepare.py`, then `uv run python src/train.py`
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

The endpoints read the prepared tables of the database and the raw data in `DATA_DIR`, call the ML service to train and predict and call the decisions service for the genetic algorithm. See [Train the models](#train-the-models). Each route returns a dataclass as it is. The backend has no separate response schemas.

| Method and path | What it returns | Source |
|---|---|---|
| `GET /health` | The answer holds `status` (`ok`, or `degraded` when a service is down), `version`, `services` (`ml`, `decisions` and `database`, each true or false) and `models` (one entry for each model of the `training` section of `config.yaml`, true when the database holds an active version of it; all false when the database is down). Each check has a 2 second timeout and never raises. The ML service and the decisions service have no health route, so the checks read their `/openapi.json`. The database check runs `SELECT 1`. | the ML service, the decisions service and the database |
| `POST /training/models/{name}` | Train a new version of a model of `config.yaml` and return it. See [Train the models](#train-the-models). Status 404 for a name that is not in the config. | the feature tables and the ML service |
| `GET /training/models` | The active version of each model, by name | the table `model_versions` |
| `GET /training/models/{name}` | The active version of one model. Status 404 when it has none. | the table `model_versions` |
| `GET /training/models/{name}/versions` | Every version of one model, newest first. An empty list for an unknown name. | the table `model_versions` |
| `POST /training/models/{name}/versions/{version}/activate` | Make this version the active one and return it. Status 404 when it does not exist. | the table `model_versions` |
| `GET /data/catalogue` | Every CSV file in `DATA_DIR`, with its source, size and column count. It reads only the file headers. | CSV files in `DATA_DIR` |
| `GET /data/injury-audit` | One entry for each season with a report file, up to the last season of the games: `season` (start year), `rows`, `player_rows`, `matched_ids` and `games_with_report`. Preparation computes the counts and stores them in the table `injury_audit`, so the route reads a few rows. The list is empty before the first preparation. | the table `injury_audit` of the database |
| `GET /data/raw` | The 4 raw tables that training reads | raw CSV files in `DATA_DIR` |
| `GET /data/raw/{name}/summary` | Summary of one raw table: rows, column types and missing values | raw CSV file in `DATA_DIR` |
| `GET /data/raw/{name}/rows` | Rows of one raw table. Query: `limit` and `offset`. | raw CSV file in `DATA_DIR` |
| `GET /data/processed` | The 6 prepared tables: games, team games, player games, schedule, teams and injury reports | the database |
| `GET /data/processed/{name}/summary` | Summary of one prepared table: rows, column types and missing values | the database |
| `GET /data/processed/{name}/rows` | Rows of one prepared table. Query: `limit` and `offset`. | the database |
| `GET /season/{team_id}/games/{game_id}/players` | The players of one game, for either team of the game, with their form before the game, a prediction and whether each player plays (`availability`). The query `joining` (it can repeat) adds players of other teams, for example after a trade. See [Describe the players of a game](#describe-the-players-of-a-game). Status 404 when the game is not a game of the team, 422 for invalid data. | prepared games and player games tables, raw players table, the active `player_performance` model |
| `GET /season/{team_id}/games/{game_id}/roles` | The players of both teams with 8 or more predicted minutes, each with a role and a place on a chart. See [docs/MODELS.md](../docs/MODELS.md). | the players of both teams |
| `GET /season/{team_id}/games/{game_id}/trade/players/{roster_team_id}` | The players of any team on the day of the game, for a trade. | the features and the active `player_performance` model |
| `POST /season/{team_id}/games/{game_id}/trade` | A trade with any team, judged for both teams. Body: `partner_id`, `send` and `receive`. See [docs/TRADES.md](../docs/TRADES.md). Status 422 for a player who is not in the right team and for a trade with nobody. | the active models and the decisions service |
| `POST /season/{team_id}/games/{game_id}/trade/search` | The trades that both teams can accept, the best first. Body: `partner_id`, `untouchable` and `wanted`. | the active models and the decisions service |
| `POST /season/{team_id}/games/{game_id}/plan` | The starting five and the minutes, chosen by the genetic algorithm (GA) of the decisions service. See [Plan the game](#plan-the-game). Body: `PlanRequest`. Status 404 when the game is not a game of the team and 422 for invalid data. | the players of the game and the decisions service |
| `POST /season/{team_id}/games/{game_id}/plan/win-chance` | The plan with its win chance (`PlanScore`). | the plan and the active `game_result` model |
| `POST /season/{team_id}/games/{game_id}/plan/checks` | 10 new runs of the GA. | the plan |
| `GET /season/{team_id}/games/{game_id}/game-read` | The needs of the game, their weights and a plan for each priority. | the players of both teams and the plan |
| `GET /priorities/profiles` | The fixed coach priorities. | none |
| `POST /priorities/ahp` | Weights from pair comparisons of the coach. Body: `pairs`. | none |
| `POST /season/{team_id}/games/{game_id}/goals` | The plans of a game in the order that the goals of the coach give. Body: `pairs`, `locks` and `profile`. See [docs/GOALS.md](../docs/GOALS.md). | the same as `/plan/win-chance` |
| `GET /season/{team_id}/games/{game_id}/closing` | When the starters can rest in the last quarter. Query: `risk` (`careful`, `normal` or `bold`). See [docs/CLOSING.md](../docs/CLOSING.md). | the win chance, the decisions service and `evidence/closing_model.json` |
| `POST /season/{team_id}/games/{game_id}/substitutions` | The substitution order of the plan, 1 MDP (Markov decision process) for each quarter. See [Plan the substitutions](#plan-the-substitutions). Body: `PlanRequest`. The answer holds `lock_error`, `error`, `block_minutes`, `blocks`, `contexts`, `paths`, `expected_value`, `states` and `seconds`. Status 404 when the game is not a game of the team and 422 for invalid data. | the plan and the decisions service |
| `POST /season/{team_id}/games/{game_id}/rest` | What each rest night of the key players costs, and the best nights together. See [docs/NEXT_GAMES.md](../docs/NEXT_GAMES.md). Body: the one of `/horizon` and `resting`. Same statuses. | the same as `/horizon` |
| `POST /season/{team_id}/games/{game_id}/plan/absences` | Plan B: the plan without each key player. See [docs/GAME_PLAN.md](../docs/GAME_PLAN.md). Body: `PlanRequest`. | the same as `/plan/win-chance` |
| `POST /season/{team_id}/games/{game_id}/horizon` | How hard to play the next games, to win at least a number of them. See [Plan the next games](#plan-the-next-games). Body: `games` (1 to 5), `target`, `locks`, `profile` and `max_rotation`. Status 404 when the game is not a played game of the team and 422 for invalid data. | the players of the game, the win chances of the games, the decisions service |
| `GET /season/{team_id}/prediction-errors` | The running error of the predictions: one row for each game of the team in 2025-26, in date order, with the win chance scores (`win_chance`, `won`, `correct`, `log_loss`, `brier`), the mean absolute error of the player stats (`stats`: `points`, `rebounds`, `assists` and `players`) and the availability counts (`availability`). The top level holds `game_result_algorithm` and `player_algorithm`. See [Score the predictions](#score-the-predictions). The service keeps the result of a team for the 2 active models. The first call takes about 12 s. Status 404 when the team is not found or a model has no active version and 422 for invalid data. | the win chance and the players of every game, and the real box scores (see `PredictionErrorService`) |
| `GET /evaluation` | The scores of the decisions on real games, from the last run of `src/evaluate.py`. Status 404 when no run is saved. | `evidence/decisions.json` |
| `GET /evaluation/close-games` | The plan against the coach, split by the final margin, from the last run of `src/study_close_games.py`. Status 404 when no run is saved. | `evidence/close_games.json` |
| `GET /season/{team_id}/games/{game_id}/expected-wins` | The spread of the final wins of the team, where `game_id` is the next game. See [Simulate the expected wins](#simulate-the-expected-wins). The answer holds `wins_so_far`, `games_played`, `games_left`, `games` (the remaining games with `win_chance`), `mean`, `simulated_mean`, `std`, `interval` (`low` and `high`), `distribution` (`wins`, `exact` and `simulated`), `max_difference`, `simulations`, `seed`, `seconds`, `sigma` (the spread of the strength shift of the team, in points of margin) and `target_probability`. The optional query `target` (an integer) gives `target_probability`, the chance of at least `target` final wins, from the exact distribution. It is null without a target. Status 404 when the game is not a game of the team and 422 for invalid data. | the win chances of the remaining games (see `ExpectedWinsService` and `HorizonChanceService`) |
| `GET /season/{team_id}/games/{game_id}/box-score` | The real box score of the team in one game: for each player `player_id`, `name`, `played`, `minutes`, `points`, `rebounds` and `assists`. A player who did not play has 0 in every value. Lines are sorted by minutes. The prediction errors use it. Status 404 when the game is not a game of the team, or has no result yet (a game that is only in the schedule). | prepared games and player games tables |
| `GET /season/{team_id}/win-chance/{game_id}` | The chance that the team wins one game of the last season of the data view. The answer holds `game_id`, `home`, `win_probability`, `margin`, `sigma`, `algorithm`, `model_version`, `cutoff` (the day before the game: the last day of data the prediction may use), `drivers` and `intercept`. The active `game_result` model predicts the home margin from the feature row of that game. `margin` is that margin from the side of the team. `sigma` is the standard deviation of the validation errors of the margin, and `win_probability` is the chance that a normal margin with this mean and `sigma` is above 0. `drivers` holds the 5 largest pushes on the margin: each is the coefficient of a feature times its distance from the train mean, in points, with a `label`. `intercept` holds the home edge and the other features, so `intercept` plus the driver points is `margin`. Status 404 when the game is not a game of the team or the model has no active version, 422 for invalid data. | prepared game features and the ML service |
| `GET /data/features` | The 2 feature tables: game features and player features | the database |
| `GET /data/features/{name}/summary` | Summary of one feature table | the database |
| `GET /data/features/{name}/rows` | Rows of one feature table. Query: `limit` and `offset`. | the database |
| `POST /preparation` | Cleans the raw data, builds the features and writes the 11 tables again, in about 7 minutes. The answer holds the name and the rows of each table. | raw CSV files in `DATA_DIR` |
| `GET /season/{team_id}/games` | The real regular season games of a team in the last season of the data view (2025, that is 2025-26). The answer holds `season_start`, `team_id` and `games`. Each game has `game_id`, `date`, `home`, `opponent_id`, `team_score`, `opponent_score` and `overtime`. `teams` maps the team id of the team and of each opponent to `city`, `name` and `abbr`. `abbr` comes from the `teams` table (an empty string when a team has no row in it). Each game also has `tip`, the start time (`HH:MM`, US Eastern) from the `schedule` table, or null when the schedule has no such game. Games are sorted by date, then by game id. Status 404 when the team has no games. | the `games`, `teams` and `schedule` tables of the database |
| `GET /season/{team_id}/roster` | The real roster of a team before a date. Query: `before` (required, `YYYY-MM-DD`). A player is on the roster when his most recent played game of the last season of the data view before that date was for the team, so the roster follows trades. Each player has `player_id`, `name`, `position` (the most frequent starting position, or null), `games`, `starts`, `minutes`, `points`, `rebounds` and `assists` (averages over his games for this team) and `last_game_date`. Players are sorted by minutes. The list is empty before the first game. Status 404 for an unknown team and 422 for a missing or invalid date. The first call can take about a minute when the prepared player games table is not built yet. | prepared games and player games tables (see `SeasonService`), raw players table (see `RawDataService`) |
| `GET /season/{team_id}/players/{player_id}` | What is known about one player before a date, for the player page. Query: `before` (required, `YYYY-MM-DD`) and `season` (optional, the start year of an earlier season; the last season by default, echoed as `season_start`). `games`: his box score rows of that season before the date, with any team (a traded player keeps his games with the other team), each with `opponent_id`, `home`, `team_score`, `opponent_score`, `start`, `played` (false for a row with no minutes, true for 0 minutes: a few seconds) and his minutes, points, rebounds and assists. `seasons`: per game averages of each earlier regular season and team (`games`, `minutes`, `points`, `rebounds`, `assists`, `fg_pct`, `three_pct`, `plus_minus`); a game counts when he has minutes, also 0 minutes (a few seconds), and not when the minutes are missing (did not play). `reports`: his lines in the injury reports of that season, with any team, up to the date. Also `name`, `position` (G, F, C joined by a dash), `birth` and `age`. Status 404 for an unknown team or player and 422 for a missing or invalid date. | prepared games, player games and injury reports tables (see `SeasonService`), raw players table (see `RawDataService`) |

`RawDataService` reads each raw table once, on first use, and keeps it in memory. It uses one lock for each table.

`PreparationService` (`src/preparation/preparation_service.py`) builds the tables from the raw tables, and `POST /preparation` writes 11 tables to the PostgreSQL database: games, team games, player games, game features, player features, the schedule, the teams, the injury reports, the injury audit, the chances to play and the inputs of these chances (`play_rows`). The Processed tab lists games, team games, player games, schedule, teams and injury reports. Read the [data guide](../docs/DATA_GUIDE.md) for the sources and for the injury report cutoff rule. The tables are created from `database/init/schema.sql` when the database volume is created. After you add a table there, reset the volume or create the table by hand, then run `POST /preparation`. The services that need a table read it from the database on each call. `src/data/table_view.py` holds the summary and page functions that the raw and prepared tables share.

### Prepare, train and score in 1 command

If your database is older than 31 December 2026, first change its tables. The [README](../README.md) of the project has the 4 commands.

`uv run python src/run_all.py` runs `prepare.py`, `train.py` and `evaluate.py` in this order. Use it for a new database, or after new data. The database, the ML service and the decisions service must run. The evaluation alone takes more than 10 minutes. Each run saves and activates new model versions.

### Train the models

The [ML service](../ml/README.md) fits and predicts. It keeps nothing. The backend chooses the data, scores the model and saves it. The contract is in [ML service contract](../docs/ML_SERVICE.md). The backend calls the service with `MlClient` (`src/ai/ml_client.py`). The setting `ML_URL` holds the address (default `http://localhost:8001`).

Start the database and the ML service, fill the tables, then run `python src/train.py` from `backend/` (with uv: `uv run python src/train.py`). The script trains every model of `training.models` in `config.yaml`, activates each new version and prints the scores.

The specs in `config.yaml` are:

| Name | Data | Targets | Algorithm | Features | Seasons |
|---|---|---|---|---|---|
| `game_result` | `game_features` | `home_margin` | linear regression | 4: the value of the players who can play, the results of the season corrected for the opponents, and if each team played the day before | from 2019 |
| `player_performance` | `player_features` | `points`, `rebounds_total`, `assists`, `minutes` | ridge in 2 steps (`two_stage_ridge`): the minutes, then the statistics | 36: the decayed averages, the last minutes, who can play tonight, the team mates, the opponent, home and rest | from 2019 |

The choices of features come from [the feature study](../notebooks/03_feature_study.ipynb). A spec holds `name`, `data` (`game_features` or `player_features`), `algorithm` (`linear_regression`, or `two_stage_ridge` for the players), `targets`, `first_season` and, optionally, `features`. Without `features`, the model uses every model column of the table. A feature that is not a model column gives status 422.

`TrainingService` (`src/ai/training/training_service.py`) does these steps:

1. Read the rows of the feature table from `first_season` to the season after the test season. That last season only scores the evidence (`forward`). Skip the rows with a missing target.
2. Split them by season: train (before `training.validation_season`), validation and test (`training.test_season`).
3. Fit on the train rows and score the validation rows. Keep the standard deviation of the validation errors of each target (`residual_std`).
4. Fit again on the train and validation rows, and score that model on the test rows.
5. Measure the evidence of each target, and save the model and its evidence as a new version.

The scores are `mae_<target>`, `rmse_<target>`, `r2_<target>` and `mean_mae` (`src/ai/training/scores.py`).

The evidence is described in [docs/MODELS.md](../docs/MODELS.md). The version routes return it in `evidence`. A spec also holds `baselines` (for each target, the `name` and the `column` of its simple rule) and `ablation` (the feature groups by name). The other fits of the evidence use the same rows, and 1 fit gives all the targets.

| File (`src/ai/training/`) | What it does |
|---|---|
| `evidence.py` | Builds the entry of each target: baselines, algorithms, ablation, coefficients, residuals and the season after the test season (`forward`). |
| `evidence_types.py` | The dataclasses of the entry. |
| `learning_curve.py` | The error of the model when it learns from more and more rows. |
| `outcome.py` | The calibration, the confusion and the ROC curve of the win chances. |
| `leakage.py` | The 3 leakage checks. The third one builds 1 day of the test season again with the functions of the app. |
| `fitting.py` | Sends the rows of a frame to the ML service. |

A training takes about 5 s for `game_result` and 1 minute for `player_performance`. The `algorithms` list is empty when no season comes before the 2 scored seasons.

`ModelRepository` (`src/ai/training/model_repository.py`) keeps the versions in the table `model_versions`. The versions of a name are 1, 2, 3 and so on. They are never overwritten or deleted. The first version of a name is active. A later one is active only after you activate it. The prediction and decision routes use the active version, so an activation takes effect at once.

### Game result features

The base set has 45 columns. The table `game_features` also holds 5 more columns that describe the strength of each team and its missing players, as home minus away. They use only games on earlier days.

| Column | Meaning |
|---|---|
| `diff_previous_win` | The win share in the previous regular season. |
| `diff_previous_margin` | The margin per game in the previous regular season. |
| `diff_opponent_adjusted_margin` | The margin per game of the team this season, plus the mean current margin per game of its earlier opponents. These are plain averages, not a rating system. |
| `diff_plan` | Not an input of the active model since 31 December 2026. The production of the usual rotation of the home team minus the one of the away team (`features/usual_rotation.py`). The rotation comes from what is known before the game: see [docs/GAME_PLAN.md](../docs/GAME_PLAN.md). A player needs 5 games in the season, and a team needs 5 such players. |
| `diff_missing` | Not an input of the active model since 31 December 2026. The recent production of the players of the home team who are `Out` or `Doubtful`, minus the one of the away team (`features/usual_rotation.py`). It follows the rules of `diff_plan`. See [docs/MODELS.md](../docs/MODELS.md#the-missing-players). |
| `diff_impact` | Not an input of the active model since 31 December 2026. The plus-minus of the usual squad for each game, this season and last season, home minus away (`features/usual_rotation.py`). It counts the reported players too. See [docs/MODELS.md](../docs/MODELS.md#the-impact-of-the-squad). |

The previous season values are blank for 2019-20, and the ML service fills them with the mean of the train rows (the mean imputer). The previous season of 2020-21 is the shortened 2019-20 bubble season.

The table also holds the target `home_margin` (the home score minus the away score). The stored `game_result` model reads the 15 columns of its spec in `config.yaml`.

### Chance to play

The classifier `player_availability` gives each listed player his chance to play (`play_chance`). `POST /preparation` stores the chances in the table `play_chances`, and each season uses a classifier of the earlier seasons only. A player with the status `Out`, or with a chance under 60%, does not play (`availability` 0). With fewer than 8 players left, the next most likely ones who are not `Out` also count (`availability` 1). Without a chance, a `Doubtful` player and a player who missed 2 games with no report do not play. Read [docs/AVAILABILITY.md](../docs/AVAILABILITY.md).

### Describe the players of a game

`GamePlayersService` (`src/ai/prediction/game_players_service.py`) answers `GET /season/{team_id}/games/{game_id}/players`. The game can be a game of either team: call the route with the team id of the home or the away team to get that team.

- **Roster.** The list uses only what is known before the game, so it does not read the box score of the game. A player is listed when his most recent game before the day of the game was for the team and is one of the last 10 games of the team before that day (a row in `player_games` with any minutes; `ROSTER_TEAM_GAMES`), or when he is on the injury report of the team for the game. A player who is out stays in the list with his status. The game can be a game of the schedule that is not played yet. The first game of a season uses the end of the previous season. The later games use only the games of their season, so the players who left in the summer are not in the list.
- **Earlier games only.** Every value uses only games strictly before the date of the game.
- **Values of a player.** `minutes`, `points`, `rebounds` and `assists` are averages of the last 10 games. `fatigue` is the minutes of his last 3 played games within 7 days. `days_since_last_game` counts the days since his last game. `form` is the production per game in the last 3 games minus the production per game in the last 10 games. It is 0 when a value is missing. (The old definition was a ratio. It gave extreme values to bench players with small numbers.) `position` is his most frequent starting position, or the position flag of the raw players table. `age` comes from `birthDate` of the raw players table.
- **Prediction.** A player with at least 5 games this season gets the prediction of the active `player_performance` model, with `source` set to `model`. Any other player with an earlier game gets his last-10 averages, with `source` set to `average`. A player with no earlier game has no prediction, and his averages are null.
- **Spread.** The `spread` of a model prediction is the validation MAE (mean absolute error) of the active `player_performance` model for each statistic. It is null for an average.
- **Ranges.** `ranges` holds `points`, `rebounds` and `assists`, each as `{value, low, high}`. `value` is the prediction. The 80% range adds the 10% and the 90% points of the validation errors of the predictions of the same size (`error_groups` in the evidence). A version without them uses 1.28 x 1.25 x the validation MAE on each side. `low` is not below 0. `ranges` is null for a player with no prediction.
- **Value per minute.** `value_per_minute` is the predicted production (points, rebounds and assists times the `rotation.weights`) over the predicted minutes. A player with too few games this season uses the averages of his last 10 games. It is null for a player with no prediction.
- **Injury status.** `status` and `status_reason` come from the `injury_reports` table: the last report before 00:00 US Eastern of the day of the game. `report_time` of the answer is the time of that report. `report_time` null means that no report was read for the team. `status` null with a `report_time` means that the player was not on the last report. See [Chance to play](#chance-to-play) for what a status means. The names of players who are only on the report are turned from `Last, First` into `First Last`. A played game takes its date from the `games` table. The schedule date counts only for a game with no result.
- **Minutes.** `minutes_prediction` is `{value, low, high}` from the same `player_performance` model, for a player with a model prediction. The 80% range follows the same rule. It is null for the other players.
- **Role.** `role` comes from the active `player_roles` model (`ai/prediction/learned_roles.py`), or from fixed rules when none is active (`ai/prediction/roles.py`). See [docs/MODELS.md](../docs/MODELS.md). It is null with fewer than 4 predicted minutes, or with too few minutes for the model.
- **Cutoff.** `cutoff` is the day before the game.
- **Availability.** Each player also has `availability`, 0 or 1. See [Chance to play](#chance-to-play).
The answer holds `game_id`, `team_id`, `date`, `algorithm`, `model_versions` (model name to version), `report_time` and `players`. The first call after a start also builds the prepared tables and the player tables.

### Plan the game

[docs/GAME_PLAN.md](../docs/GAME_PLAN.md) holds the metrics, the formulas, the routes and the JSON. This section says where each rule lives in `src/ai/decision/`.

| File | What it does |
|---|---|
| `planning.py` | The dataclasses: the settings, `PlanRequest` and the answers. |
| `priorities.py` | The fixed profiles, the weights of a profile and the AHP (analytic hierarchy process). |
| `plan_problem.py` | The basketball rules as items and limits of the GA, and the lock errors. |
| `plan_service.py` | `PlanService`: reads the players, sends the problem and reads the choices. |
| `rule_plans.py` | Scores the 3 simple rules. |
| `plan_score_service.py` | `PlanScoreService`: the win chance of a plan. |
| `plan_checks_service.py` | `PlanChecksService`: 10 runs with the players in another order. |
| `absences.py` | `AbsenceService`: plan B, the plan without each key player. |
| `goals.py`, `goals_service.py` | `GoalsService`: 8 plans, ranked with the goals of the coach. |
| `closing.py`, `closing_service.py` | `ClosingService`: the rest of the starters in the last quarter. |
| `rest_nights.py`, `rest_service.py` | `RestService`: the cost of each rest night and the best nights together. |
| `game_read.py`, `game_reasons.py`, `game_read_service.py` | The game read. |

- **Body.** Every plan route and the substitutions route take `PlanRequest`: `locks`, `profile`, `max_rotation` (5 to 12, default 10) and `caps`. Every field has a default.
- **Options.** Each player has the options `bench`, `play_<m>` and `start_<slot>_<m>`. The value is the value per minute times the minutes times the position fit, minus `decision.minutes_change_cost` times (minutes - predicted minutes) squared. A starter also adds `decision.lineup_weight` times his lineup coefficient, when he has one.
- **Limits.** 240 minutes, 5 to `max_rotation` players, and 2 G, 2 F and 1 C. A player plays 0, or 8 to 36 minutes in steps of 4. A starter plays at least 20. A player who played the day before plays at most 32. A player who is out has no option but the bench, with no cost.
- **No plan.** `lock_error` says why, and `plan` is null. This also happens when the GA returns a plan that breaks a limit.

Known limits:

- The GA is a heuristic. It does not prove the optimum.

### Plan the substitutions

`SubstitutionMdpService` (`src/ai/decision/substitution_mdp_service.py`) orders the substitutions of the plan. The minutes of the plan never change.

- **Blocks.** A timeline (`substitution_timeline.py`) spreads the minutes over 12 blocks of 4 minutes as real coaches do (`rotation.starter_pattern`), and gives the blocks of each player in each quarter. The starters play the first block, and the 5 players with the most minutes play the last one.
- **MDP.** `substitution_states.py` writes 1 MDP for each quarter. The decisions service solves it (`POST /mdp`).
- **State.** The block, the blocks left of each player in the quarter, the blocks in a row that each player played in the quarter, and the context (balanced, playmaking or rebounding).
- **Reward.** The value of the 5 players in the context, minus `substitutions.substitution_cost` for each player who comes on, plus `substitutions.order_bonus` for each player who keeps his block of the timeline. The first block of a quarter costs nothing.
- **Value of a player in a block.** (Value per minute under the coach priorities + context bonus) x 4 x (1 - `substitutions.fatigue` x blocks in a row before this one). The bonus is 0.4 times his assists per minute (playmaking) or rebounds per minute (rebounding).
- **Context.** It stays the same with the chance `substitutions.persistence` (0.6).

The answer holds `paths` (the lineups when the context stays the same all game), `expected_value` (the sum over the quarters from a balanced start), `states` (all the states sent) and `seconds`. A plan with 12 players sends about 220,000 states and takes about 10 s. A plan with 10 players takes about 2 s.

### Plan the next games

[docs/NEXT_GAMES.md](../docs/NEXT_GAMES.md) holds the efforts, the 2 rules, the MDP, the strategies and the JSON. The settings are in `decision.next_games` of `config.yaml`.

| File (`src/ai/decision/`) | What it does |
|---|---|
| `next_games.py` | The dataclasses: the settings, `HorizonRequest` and the answer. |
| `effort_plans.py` | Plans each game with each effort with the GA. Games that are the same problem are planned once. |
| `effort_states.py` | The 2 rules, the states of the MDP and the forward pass. |
| `next_games_service.py` | `NextGamesService`: the chances, the 3 strategies and the answer. |

- **Load management.** A player aged 33 or more is out in the second game of a back-to-back. A lock of the coach on the first game wins over this rule.
- **`closest_game`.** The most effort goes to the game with the model win chance nearest to 50%, then to the next nearest.
- **Policy.** When 2 ways to the same number of wins leave different minutes, the answer shows the effort of the more likely way.
- **Time.** Each plan is 1 run of the GA. 3 games take about 12 s, or 17 s with a back-to-back.

### Score the predictions

`PredictionErrorService` (`src/ai/prediction/prediction_error_service.py`) scores the predictions of every game of a team in the last season against the real results. The route is `GET /season/{team_id}/prediction-errors` (`src/ai/prediction/routes/prediction_errors.py`). Every prediction uses only earlier days, and the saved models are fit on seasons before the test season, so nothing leaks for the games of that season.

**The answer** holds `team_id`, `game_result_algorithm`, `player_algorithm` and `games`. `games` has one row for each game of the team, in date order:

- `game_id`, `date`, `opponent_id` and `home`.
- `win_chance`, `won`, `correct`, `log_loss` and `brier`. `correct` is true when a chance of 0.5 or more equals `won`. The log loss clips the chance to 1e-15 and 1 - 1e-15.
- `stats`: the mean absolute error (MAE) of `points`, `rebounds` and `assists` over the players who played and had a prediction, and `players`, the count of those players. A game with none has 0 in every value.
- `availability`: `hits`, `total` and `played` among the listed players. A player is expected to play when his `availability` is 1, the rule of the players route. The sample is the union of the listed players and the players who played. A listed player with no line in the box score did not play. A player who played and was not listed is a miss. A listed player who did not play has no stat error.

**Pool the rows.** The MAE of a stat over several games is the mean of the game values weighted by `players`. Log loss and Brier are means over the games. The Season page does this for the games before the replay point.

**Time.** The service keeps the result of each team and pair of model versions in a `RequestCache`, so an activated model takes effect at once. `POST /preparation` clears it. The first call for a team takes about 12 s. Status 404 when the team is not found or a model has no active version and 422 for invalid data.

Known limits:

- A game with no player rows shows zero counts.

### Simulate the expected wins

`ExpectedWinsService` (`src/ai/prediction/expected_wins_service.py`) gives the spread of the final wins of a team. `expected_wins.py` holds the math. The route is `GET /season/{team_id}/games/{game_id}/expected-wins`, where `game_id` is the next game. Settings are in `expected_wins` of `config.yaml`: `simulations` (10,000), `seed` (42) and `strength_shift` (4 points of margin).

- **Record.** `wins_so_far` and `games_played` come from the real games before the next game. `games_left` counts the next game and the games after it.
- **Margins.** `HorizonChanceService` predicts the margin of each remaining game. It uses the active `game_result` model and builds the features only from games before the date of the next game. All remaining games use this same cutoff, so nothing leaks. The expected wins use it.
- **Strength shift.** The model does not know exactly how good a team will be. Each simulated season draws 1 shift from a normal distribution with the spread `strength_shift`, and adds it to the margin of every remaining game. Without it the interval is too narrow. [DECISION_EVALUATION.md](../docs/DECISION_EVALUATION.md) holds the test.
- **Luck.** The spread of the validation errors of the model holds both the shift and the luck of 1 game. So the luck has the spread `sqrt(sigma² - strength_shift²)`, and the win chance of each game does not change.
- **Exact distribution.** With a fixed shift, the games are independent, and a dynamic program gives the Poisson-binomial distribution of the wins. The answer is the mean over 41 equally likely shifts. `mean` and `std` come from it.
- **Simulation.** A Monte Carlo run plays the remaining games `simulations` times. A game is a win when its margin, with the shift and the luck of the game, is above 0. `simulated_mean` is the mean of the totals.
- **Interval.** `interval` holds the 5th and 95th percentiles of the simulated totals, with the `inverted_cdf` method. The bounds are integers and cover at least 90% of the runs.
- **Check.** `distribution` holds the exact and the simulated value for each total of wins. `max_difference` is the largest gap between them.

The answer also holds `games` (for each remaining game: `game_id`, `date`, `opponent_id`, `home` and `win_chance`), `simulations`, `seed` and `seconds`.

**Time.** The service keeps the result for each team, game and version of the `game_result` model in a `RequestCache`. A new game takes about 2 seconds, and a cached call is instant. Status 404 when the game is not a game of the team and 422 for invalid data.

Known limits:

- The chances of all the remaining games stay frozen at the cutoff, so the form of the team does not update during the simulated season.
- The strength shift has the same spread for each team and each date.

### Score the decisions

`python src/evaluate.py` plans real games of the test season and compares the plans with the real minutes, simple rules and exact solutions. It saves `evidence/decisions.json`, and `GET /evaluation` serves that file. Run it again after you train a model. `python src/study_plans.py` tests the plan settings on the validation season, and `python src/study_decisions.py` measures how much a decision can change. The app does not read their results. The services and the database must run. Read [DECISION_EVALUATION.md](../docs/DECISION_EVALUATION.md).

### Data schema

The data schema lives in `config.yaml`. `src/config.py` holds its types and loaders. The app reads it once at start. A column is `name: pandas type`. The code reads and writes only these columns, in this order.

| Section | What it holds |
|---|---|
| `raw` | For `games`, `team_statistics`, `player_statistics`, `players`, `injury_reports` and `teams`: the `file` path relative to `DATA_DIR` and the `columns` to read. The path of `injury_reports` holds `{year}`. `schedule` is a list of files, each with its `columns`. The other columns are ignored. IDs are read as text. |
| `prepared` | The prepared tables, with snake_case names. `games` has one row for each regular season game, with `season_start` and the scores. `team_games` has one box score row for each team in each game. `player_games` has one box score row for each player in each game, with `minutes` and `plus_minus`. `schedule`, `teams`, `injury_reports` and `injury_audit` are described in the [data guide](../docs/DATA_GUIDE.md). Each table has `rename` (raw name to prepared name) and `columns`. |
| `features` | The feature table. `keys` are the key columns (`game_id`, `game_date`, `season_start`, team IDs, `home_win`, `home_margin`). `windows`, `metrics` and `context` build the 45 base model columns: `diff_<window>_<metric>` for each window and metric, then the context columns. `strength` holds the 4 extra columns, home minus away (see [Game result features](#game-result-features)). Features use only games on earlier days. |
| `player_features` | The player feature table. `targets` are the statistics to predict. `history` are the statistics that are averaged over the `windows` (the last 5 and the last 10 games of the player in the season). `min_games` is the number of earlier games that a row needs. `decayed` are the statistics with decayed averages, `decays` the numbers of games after which a game counts half, and `level_decay` the one of the usual minutes. They build the 46 model columns: `home`, `history_count`, `rest_days`, `<stat>_last<window>`, `<stat>_decay<games>`, `last_minutes`, `minutes_scale` and `<stat>_scaled` (see [the player model](../docs/MODELS.md#the-player-model)). |

The `training` section holds the validation season, the test season and the model specs. Preparation (`src/preparation/clean_data.py`) drops a row that breaks a rule, for example a game with a tied score, a team that is not in the game, a box score that does not match the game score, or a player row with a missing player ID or negative minutes. A missing team ID of a player is repaired only when the home flag and the city and name of both teams match the game.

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
| `EVALUATION_FILE` | `evidence/decisions.json` in the backend folder | File with the results of `src/evaluate.py` |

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
  train.py          python src/train.py: trains and activates every model of the config
  evaluate.py       python src/evaluate.py: scores the decisions on real games
  study_plans.py    python src/study_plans.py: tests the plan settings on the validation season
  study_decisions.py  python src/study_decisions.py: measures how much a decision can change
  study_rest.py       python src/study_rest.py: tests the rest nights and the plan without a player
  study_player_value.py  python src/study_player_value.py: tests the value of a player in the win model
  study_win_inputs.py  python src/study_win_inputs.py: tests how many inputs the win model needs
  study_close_games.py  python src/study_close_games.py: compares the plan with the coach in close games and in the others
  study_plan_value.py  python src/study_plan_value.py: tests the weight of the value of the players in a plan
  study_availability.py  python src/study_availability.py: tests which players the app should count on
  study_seasons.py    python src/study_seasons.py: scores the models and the plan season by season
  study_missing_players.py  python src/study_missing_players.py: tests an input of the win model for the missing players
  run_all.py        python src/run_all.py: prepares the data, trains the models and scores the decisions
  preparation/      clean_data.py, raw_data_repository.py, raw_data_service.py, preparation_service.py, routes/
  features/         game_features.py, player_features.py, usual_rotation.py
  ai/               ml_client.py (MlClient, the client of the ML service),
                    decisions_client.py (DecisionsClient, the client of the decisions service),
                    service_client.py (the HTTP connection of both), parallel.py (independent work at the same time)
  ai/training/      training.py, training_service.py, model_repository.py, scores.py, evidence.py, evidence_types.py,
                    learning_curve.py, outcome.py, leakage.py, fitting.py, player_roles.py, routes/
  ai/evaluation/    evaluation.py, evaluation_service.py, decision_backtest.py, exact_plan.py, order_value.py, real_value.py,
                    range_coverage.py, season_backtest.py, season_spread.py, sensitivity.py, routes/
  ai/prediction/    prediction.py, player_reader.py, player_predictor.py, player_description.py, production.py,
                    game_players_service.py, box_score_service.py, win_chance_service.py, horizon_chance_service.py,
                    prediction_error_service.py, expected_wins.py, expected_wins_service.py, roles.py,
                    learned_roles.py, roles_service.py, routes/
  ai/decision/      the files of Plan the game, substitution_timeline.py, substitution_states.py,
                    substitution_mdp_service.py, the files of Plan the next games,
                    trade.py, trade_service.py, request_cache.py, routes/
  data/             health.py, season.py, season_service.py, table_service.py, table_view.py, routes/
tests/              tests run with pytest
```

What each folder does:

- **`preparation/`** applies only the common fixes of the raw CSV files: types, renames, ids, dates, missing ids and scores, duplicates, regular season games and minutes. It builds the `games`, `team_games` and `player_games` tables, and writes them with the 2 feature tables to the database.
- **`features/`** builds the model inputs and targets: the game and player features and the fixtures.
- **`ai/training/`** trains with the ML service, scores the model and keeps its versions. It holds no model code. See [Train the models](#train-the-models).
- **`ai/prediction/`** reads the active model versions and sends them to the ML service to predict. It gives the win chance, the horizon chances, the players and their roles, the prediction errors and the expected wins.
- **`ai/decision/`** holds the plan, its win chance and checks, the game read, the substitution order, the plan of the next games and the trades. The backend writes the problems. The decisions service runs the genetic algorithm and the MDP.
- **`data/`** reads the tables for the web app: the season, the health check and the tables of the Data page.

Caches in memory (each process has its own):

- `RequestCache` (`ai/decision/request_cache.py`) keeps the last answers of the slow services, such as the expected wins, the goals and the trades. `POST /preparation` clears them. Equal requests at the same time share 1 computation, and an error is not kept.
- `GamePlayersService` and `LineupService` keep the players and the starting-five coefficients of a game for each model version. Every page of a game reads them.
- `DecisionsClient` keeps the answers of the decisions service. Its searches start from a fixed seed, so the same problem always has the same answer. Restart the backend after a change in the algorithms.
- `GamePlayersService` keeps nothing. It reads the database on each call.
- `RawDataService` keeps its tables. `TableService` keeps the catalogue and the table summaries.

Rules for the code:

- Keep the code plain: no metaclasses, no `setattr` or `getattr` tricks, no dynamic imports and no monkey patching.
- Pass each dependency in the constructor. `create_app` in `main.py` builds every service by hand and keeps it on `app.state`. It registers one exception handler for each error class in `errors.py` and includes one router for each route file.
- Routes get a service by injection: `dependencies.py` holds `get_x_service(request)` and the `XServiceDep = Annotated[X, Depends(...)]` alias of each service.
- A route file has `router = APIRouter(tags=[...])` and one decorated function for each route. A route holds no logic. It returns a dataclass directly. The backend has no response schemas and no `to_*` converters. A request body is a Pydantic class in the route file. `PlanRequest` is a dataclass in `planning.py`, because the services and `PlanScore` use it.
- Services never import FastAPI. A folder may import another folder (for example, `ai/decision` uses `ai/prediction`).
- Build the app in tests with `create_app(settings, ml_client, decisions_client)` from `main`. The tests in `tests/` do this in `conftest.py`, with a fake `MlClient` and a `FakeDecisionsClient`. The fake answers the genetic algorithm with a function that the test sets. The default function makes the first 5 players start.
- Import from the folders directly, for example `from ai.ml_client import MlClient`. The `src` folder is on the Python path, so never write `from src.`.
