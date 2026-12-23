# AGENTS.md

This file tells AI (artificial intelligence) coding agents how to work in this repository. Read it before you change anything. The [README](README.md) explains the project for people.

## What this project is

Playgorithm challenge two is an academic machine learning project. It uses NBA (National Basketball Association) data to build a simple management system for basketball coaches. The system has 3 parts:

1. **Data and ML (machine learning):** Python scripts prepare the data, predict game results and player performance, and plan rotations and substitutions.
2. **Backend:** a FastAPI service that will expose the predictions and decisions.
3. **Frontend:** a React single-page app for coaches.

## Find your way around

| Folder or file | What it holds |
|---|---|
| `backend/` | FastAPI service, managed with uv. Read the [backend README](backend/README.md). |
| `ml/` | The generic ML service (FastAPI, port 8001, managed with uv). It fits linear and ridge regression and predicts with them. It stores nothing and knows no basketball. Read the [ML README](ml/README.md) and the [contract](docs/ML_SERVICE.md). |
| `decisions/` | The generic decisions service (FastAPI, port 8002, managed with uv, no database). It runs a genetic algorithm (`POST /genetic-algorithm`) and a Markov decision process (`POST /mdp`), with no settings, and knows no basketball. Read the [decisions README](decisions/README.md) and the [contract](docs/DECISIONS_SERVICE.md). |
| `frontend/` | React and Vite clickable prototype on mock data (no component library). Read the [frontend README](frontend/README.md). |
| `docker-compose.yaml` | Runs the backend (port 8000), the ML service (port 8001), the decisions service (port 8002), the frontend (port 4173) and the PostgreSQL database (port 5432). |
| `scripts/` | Data preparation, ML training and planning scripts. |
| `tests/` | Unit tests for `scripts/`. |
| `docs/` | Guides for the data and for each ML element. |
| `reports/` | Results of the ML experiments. Scripts write them. |
| `data/archive/` | The data as a split zip. `data/unzip.sh` and `data/unzip.ps1` rebuild `data/csv/`. |
| `latex/` | The written report, in Portuguese. |
| `notebooks/` | Data exploration notebooks. |
| `.claude/skills/` | Project rules for branches, commits and documentation. |

## Run and check the code

### Backend

Run these commands from `backend/`:

| Task | Command |
|---|---|
| Install dependencies | `uv sync` |
| Train, save and activate the models | `uv run python src/train.py` |
| Start the server with auto-reload | `uv run src/main.py --dev` |
| Run the tests | `uv run pytest` |
| Find lint errors | `uv run ruff check .` |
| Check the formatting | `uv run ruff format --check .` |
| Check the types | `uv run ty check` |

If `uv` is not on the PATH, use `.venv\Scripts\uv.exe` (Windows) from `backend/`.

Start the ML service and the decisions service first. The plan routes, the game read, the substitutions route and the next games route call the decisions service. Run `python src/train.py` before you start the API. It trains with the ML service and saves the models in the database. The predictions call the ML service. A route answers with status 404 when its model has no active version.

### ML service

Run these commands from `ml/`. The service needs no database:

| Task | Command |
|---|---|
| Install dependencies | `uv sync` |
| Start the server with auto-reload | `.venv\Scripts\python.exe src\main.py --dev` |
| Run the tests | `.venv\Scripts\pytest.exe` |
| Find lint errors | `.venv\Scripts\ruff.exe check .` |
| Check the formatting | `.venv\Scripts\ruff.exe format --check .` |
| Check the types | `.venv\Scripts\ty.exe check` |

If `uv` is not on the PATH, use `..\backend\.venv\Scripts\uv.exe`.

### Decisions service

Run these commands from `decisions/`. The service needs no database:

| Task | Command |
|---|---|
| Install dependencies | `uv sync` |
| Start the server with auto-reload | `.venv\Scripts\python.exe src\main.py --dev` |
| Run the tests | `.venv\Scripts\pytest.exe` |
| Find lint errors | `.venv\Scripts\ruff.exe check .` |
| Check the formatting | `.venv\Scripts\ruff.exe format --check .` |
| Check the types | `.venv\Scripts\ty.exe check` |

If `uv` is not on the PATH, use `..\backend\.venv\Scripts\uv.exe`.

### Frontend

Run these commands from `frontend/`. You need Node.js 22.22 or newer:

| Task | Command |
|---|---|
| Install dependencies | `npm ci` |
| Start the development server | `npm run start:dev` (same as `npm run dev`) |
| Type check and build | `npm run build` |
| Check the mock numbers | `npm run check:mock` |
| Extract the real data again from `data/csv/` | `npm run extract` |

### Whole stack

From the repository root, run `docker compose up -d --build`. Open the frontend at http://localhost:4173 and the API at http://localhost:8000/docs.

### Data and ML scripts

Run these commands from the repository root, inside the root `.venv`:

| Task | Command |
|---|---|
| Install dependencies | `python -m pip install -r requirements.txt` |
| Run the tests | `python -m unittest discover -s tests` |

The scripts need Python 3.11 or newer. Most scripts also need `data/processed/`, which `scripts/prepare_data.py` creates from `data/csv/`.

## Before you finish a change

Run the checks for every part you changed. A change is done only when all of them pass:

- **Backend:** `uv run ruff check .`, `uv run ruff format --check .`, `uv run ty check` and `uv run pytest`.
- **ML service:** `.venv\Scripts\ruff.exe check .`, `.venv\Scripts\ruff.exe format --check .`, `.venv\Scripts\ty.exe check` and `.venv\Scripts\pytest.exe`, from `ml/`.
- **Decisions service:** `.venv\Scripts\ruff.exe check .`, `.venv\Scripts\ruff.exe format --check .`, `.venv\Scripts\ty.exe check` and `.venv\Scripts\pytest.exe`, from `decisions/`.
- **Frontend:** `npm run build` and `npm run check:mock`, from `frontend/`.
- **Scripts:** `python -m unittest discover -s tests`.

### Test in the running app

Test every change in the running app. Use Docker (`docker compose up -d --build`) or the development servers:

- **ML service:** `.venv\Scripts\python.exe src\main.py --dev` (from `ml/`)
- **Decisions service:** `.venv\Scripts\python.exe src\main.py --dev` (from `decisions/`)
- **Backend:** `uv run src/main.py --dev`
- **Frontend:** `npm run start:dev`

If the user already runs the backend or the frontend in a terminal, use that instance. Do not start a second one. Lint and build checks alone do not count as a test.

## Write backend code

The backend code in `backend/src/` is split into 4 paths: `preparation/` and `features/` build the data, `ai/` trains, predicts and decides, and `data/` reads tables for the web app. Each folder holds its frozen dataclasses, its services and its logic. Each folder with routes holds them in `routes/<topic>.py`.

| Part | Folder | Rules |
|---|---|---|
| Entry point and wiring | `src/main.py` | `create_app(settings, ml_client, decisions_client)` builds every service by hand and keeps it on `app.state`. It registers one exception handler for each error class in `errors.py` and includes one router for each route file. The file also creates the one `app` instance and starts uvicorn. It passes the `app` object, or `"main:app"` with `--dev` so uvicorn can reload. Docker runs it with `python src/main.py`. |
| Providers | `src/dependencies.py` | One provider `get_x_service(request)` and one alias `XServiceDep = Annotated[X, Depends(...)]` for each service. Routes get their services by injection. |
| Routes | `src/<folder>/routes/<topic>.py` | Each file has `router = APIRouter(tags=[...])` and one decorated function for each route. A route holds no logic. It returns a dataclass directly. The backend has no response schemas and no `to_*` converters. A request body (Pydantic) lives in the route file. The one exception is `PlanRequest`, a dataclass in `ai/decision/planning.py`. |
| Settings and errors | `src/settings.py`, `src/config.py`, `src/errors.py` | `settings.py` reads the environment variables, including `APP_HOST`, `APP_PORT`, `DATA_DIR`, `ML_URL` (the ML service, default `http://localhost:8001`), `DECISIONS_URL` (the decisions service, default `http://localhost:8002`) and `CONFIG_FILE`. They can come from `backend/.env` (copy `backend/.env.example`). `config.py` holds the types and the loaders of `backend/config.yaml`, read once at startup. `errors.py` holds the error classes. |
| Preparation | `src/preparation/` | Only the common fixes of the raw CSV (comma-separated values) files: types, renames, ids, dates, missing ids and scores, duplicates, regular season games and minutes. It builds the `games`, `team_games` and `player_games` tables, and the 2 feature tables are built from them. It also builds `schedule` (the regular season games of `LeagueSchedule24_25.csv` and `LeagueSchedule25_26.csv`, with the start time), `teams` (the current row of each franchise of `TeamHistories.csv`), `injury_reports` (for each game and team, the rows of the last injury report before 00:00 US Eastern of the game day, read from `injury_report_<year>.csv`) and `injury_audit` (the counts of each report file). `POST /preparation` writes 9 tables to the database. It never empties `model_versions`. Read [docs/DATA_GUIDE.md](docs/DATA_GUIDE.md). |
| Features | `src/features/` | The model inputs and targets: the game and player features and the fixtures. `usual_rotation.py` holds the one rule of the usual rotation: it fills `diff_plan` (stored and fixtures) from what is known before the game, and the win chance of a plan uses it too. |
| Training | `src/ai/training/`, `src/ai/ml_client.py` | The ML service fits and predicts and keeps nothing. `MlClient` (httpx) calls it (`docs/ML_SERVICE.md`): `train`, `predict` and `check`. `TrainingSpec` (name, data, algorithm, targets, first season, features) sits in `training.models` of `config.yaml`. `TrainingService` reads the feature table, splits it by season, scores the model (`scores.py`, numpy) and saves it. `ModelRepository` (plain SQL) keeps every version in the table `model_versions`; at most 1 version of a name is active. `python src/train.py` trains every model and activates the new versions. Routes: `POST /training/models/{name}`, `GET /training/models`, `GET /training/models/{name}`, `GET /training/models/{name}/versions` and `POST /training/models/{name}/versions/{version}/activate`. |
| Prediction | `src/ai/prediction/` | Builds the feature rows and sends them to the ML service (`MlClient.predict`) for the models `game_result` (the home margin) and `player_performance` (points, rebounds, assists and minutes). It reads the active version of each from `ModelRepository`: the model, the feature columns, the algorithm, the validation MAE and the residual spread. A player with the injury status `Out` or `Doubtful` does not play; every other listed player plays. It gives the win chance, the horizon chances, the players of a game (listed from what is known before the game: the players whose last game was for the team and one of its last 10 games and the players of the injury report, with their status), the prediction errors and the expected wins. The players are split into `player_reader.py` (database), `player_predictor.py` (model), `player_description.py` (one player), `game_players_service.py` and `box_score_service.py`. Services never import FastAPI. |
| Decision | `src/ai/decision/` | The planners. Services never import FastAPI. A folder may import another folder (for example, decision uses prediction). The app has 2 decision algorithms only: the genetic algorithm (GA) and the Markov decision process (MDP). Both run in the decisions service: `DecisionsClient.genetic_algorithm(items, limits)` and `DecisionsClient.mdp(start, states)` (`src/ai/decisions_client.py`, httpx, `DECISIONS_URL`). A status 400 from the service becomes an `InvalidDataError` (status 422). `plan_problem.py` writes the plan as items and limits, `plan_service.py` plans, `plan_score_service.py` gives the win chance of a plan, `plan_checks_service.py` checks it, `game_read_service.py` and `game_reasons.py` make the game read, `priorities.py` holds the coach priorities and the AHP, and `substitution_states.py` and `substitution_mdp_service.py` write 1 MDP for each quarter. For the next games, `effort_plans.py` plans each game with each effort, `effort_states.py` holds the rules and the states of the MDP, and `next_games_service.py` compares the 3 strategies (route `horizon`, rules in [docs/NEXT_GAMES.md](docs/NEXT_GAMES.md)). The routes are `plan`, `plan/win-chance`, `plan/checks`, `game-read`, `substitutions` and `horizon` under `/season/{team_id}/games/{game_id}`, and `/priorities/profiles` and `/priorities/ahp`. The plan routes and the substitutions route share the body `PlanRequest`. The rules are in [docs/GAME_PLAN.md](docs/GAME_PLAN.md). |
| Caches | in memory | `RequestCache` serves the expected wins service. `GamePlayersService` keeps nothing: it reads the database on each call. `RawDataService` and `TableService` keep their tables. `PredictionErrorService` keeps nothing. |
| Models | none | The ML service holds the scikit-learn classes. The backend has no scikit-learn. The genetic algorithm runs in the decisions service. The backend has no OR-Tools, and the decisions service has none either. |
| Data | `src/data/` | Reads the tables for the web app: the season (`season_service.py`, which fills `abbr` from `teams` and `tip` from `schedule`), the injury audit (`injury_audit_service.py`, `GET /data/injury-audit`), the health check (`health.py`, which checks the ML service, the decisions service and the database with a 2 second timeout and never raises) and the tables of the Data page (`table_service.py`, `table_view.py`). |

Follow these rules:

- **Keep the code plain.** Use no metaprogramming: no metaclasses, no `setattr` or `getattr` tricks, no dynamic imports, no monkey patching and no clever decorators.
- **Keep scikit-learn out of the backend.** The ML service (`ml/`) holds every model class, fits the models and predicts. The backend sends it feature rows and reads the answers through `MlClient`. The basketball rules of the planners stay in `src/ai/decision/`. Read [docs/ML_SERVICE.md](docs/ML_SERVICE.md).
- **Keep the algorithms to a genetic algorithm and an MDP.** The decisions service (`decisions/`) runs a genetic algorithm and an MDP. The backend calls both. It turns each player into an item with options (`player_options` and `build_limits` in `plan_problem.py`), sends the problem through `DecisionsClient.genetic_algorithm` and reads the choices (`read_choices`). Read [docs/DECISIONS_SERVICE.md](docs/DECISIONS_SERVICE.md).
- **Wire by hand.** Pass every dependency through the constructor. `create_app(settings, ml_client, decisions_client)` in `src/main.py` creates every service, so the whole wiring sits in that function. It keeps each service on `app.state`.
- **Inject services in routes.** Add a provider and an `XServiceDep` alias in `src/dependencies.py` for each new service. A route takes the alias as a parameter. Use `Depends` for nothing else.
- **Keep routes thin.** A route file has one `APIRouter` and one decorated function for each route. A route calls one service method and returns the dataclass. Write no response schemas and no `to_*` converters. Add the router to `create_app` with `app.include_router(...)`.
- **Map each error class to one status.** Raise an error class from `src/errors.py` in a service. `create_app` registers one handler for each class.
- **Import from the folders directly.** `src/` is on the Python path, so write `from ai.ml_client import MlClient` or `from data.health import HealthService`. Never write `from src.`.
- **Respect the ruff rules.** `backend/pyproject.toml` holds a strict rule set. Fix the code, not the config. Add an ignore only when the user agrees.
- **Respect the type checker.** Fix the code so `uv run ty check` passes. Add an ignore only when the user agrees.
- **Pin dependencies.** Pin each new runtime dependency with an exact version (`==`). For dev tools, follow the pattern in `pyproject.toml`. Commit `uv.lock`.
- **Test each part.** Put tests in `backend/tests/`. Import `create_app` from `main` and build the app with `create_app(settings, ml_client, decisions_client)`, a fake `MlClient` and a `FakeDecisionsClient` from `conftest.py`, not the `app` instance in `main`.

## Write frontend code

The frontend is a clickable prototype. It uses React 19, Vite 6, TypeScript (strict) and React Router 7 (`react-router-dom`). It uses no component library and no chart library. The app runs on mock data by default. The build setting `VITE_USE_MOCK=false` makes it call the backend. The Game plan tabs Matchup, Rotation, Strategy and Substitutions follow the contract in [docs/GAME_PLAN.md](docs/GAME_PLAN.md), and the Next games tab follows [docs/NEXT_GAMES.md](docs/NEXT_GAMES.md). The Vite `/health` plugin in `vite.config.ts` answers `GET /health` in development and in `vite preview`. Docker runs `vite preview` on port 4173. Read the [frontend README](frontend/README.md).

Code tree under `frontend/`:

| Path | What it holds |
|---|---|
| `src/main.tsx` | Loads the fonts and the CSS, and builds the router. |
| `src/api/index.ts` | The only entry point of the data access. It re-exports every folder of `src/api/`. |
| `src/api/<algorithm>/` | One folder for each algorithm: `data/`, `linear-regression/`, `ridge/`, `genetic-algorithm/`, `mdp/`, `ahp/` and `undecided/`. Each holds `types.ts` and, when the algorithm has its own routes, `routes.ts` with one function for each route. |
| `src/api/combined.ts` | The routes that mix algorithms: `getGamePlayers`, `getPredictionErrors` and `getGameRead`. |
| `src/api/common.ts`, `src/api/client.ts` | The small types that several algorithms share, and the mock request helpers. |
| `src/api/mock/` | The mock layer. It computes the numbers from the real 2025-26 Boston facts in `src/data/`. |
| `src/state/` | The replay point, the locks and the coach priorities (`replay.tsx`). |
| `src/views/` | One file for each view. |
| `src/components/` | The shell, the court, the charts and small UI parts. |
| `src/hooks/` | The logic of the views, for example `useResource.ts`. |
| `src/lib/` | Helpers, the glossary and the "Comes from" texts. |
| `src/styles/app.css` | All the CSS. |
| `src/data/` | The real facts as JSON. `scripts/extract_data.py` writes them from `data/csv/`. |
| `scripts/` | `extract_data.py` and `check-mock.ts`. |

Routes today: Home (`/`: team, replay point and services), Season (`/season`), Game plan (`/plan`, with the tabs Matchup, Rotation, Strategy, Substitutions and Next games), Predictions (`/predict`), Trades (`/trades`), Models (`/models`) and Data (`/data`). The route `/decide` redirects to `/plan?tab=subs`. A Not found page answers every other address. The app has no Game page and no Review page. Add `?state=loading`, `slow`, `empty`, `error` or `offline` to an address to preview a screen state. The Strategy tab and Trades use the coach priorities. The coach picks a fixed profile or compares the stats in pairs with AHP (analytic hierarchy process). The priorities are choices of the coach, not a decision algorithm. A TODO in `src/api/mock/plan.ts` asks whether TOPSIS ranks the priorities better than AHP.

Follow these rules:

- **Use plain CSS.** Write all the CSS in `src/styles/app.css`. Add no component library, no CSS framework and no chart library. Draw each chart as a small SVG component.
- **Keep the brand colours.** Floor green `#061713`, mint `#2ef2b3` (the court lines and your team) and opponent ball orange `#ff8f4a`. Set the colours once, as CSS variables in `src/styles/app.css`. `src/components/Court.tsx` and `src/components/charts.tsx` still hold 3 hard-coded shades (`#0b2621`, `#0f2f29`, `#c96a30`). New code must use the CSS variables of `app.css`.
- **Use the Barlow fonts.** Barlow for text and Barlow Condensed for numbers and headlines, from `@fontsource/barlow` and `@fontsource/barlow-condensed`.
- **Send every data call through `src/api`.** A view or component imports only from `src/api` (the index). It never reads `src/api/mock/`, an algorithm folder or `src/data/` directly. To use the real backend later, change the function bodies in `src/api/` only.
- **Put each data item in the folder of its algorithm.** Add a one-line comment that names the algorithm and the page. A route that mixes algorithms goes in `src/api/combined.ts`, with a type built from the parts in the algorithm folders. Read the [frontend data map](docs/FRONTEND_DATA_MAP.md).
- **Keep the mock honest.** `npm run check:mock` must pass. It checks the plan limits, the locks, the MDP grid and the weights. Update the check when you change a mock rule.
- **Separate drawing from logic.** Components draw. Hooks hold the logic.
- **Keep TypeScript strict.** Use no `any`.
- **Add a view in 2 steps.** Create `src/views/<Name>.tsx`. Add its `Route` in `src/main.tsx` and its link in `src/components/Shell.tsx`. A front-office page goes in `OFFICE`. A game-day step goes in `STORY`.
- **Keep the mock behind the flag.** `src/config.ts` is the only file that reads `VITE_USE_MOCK` (default true) and `VITE_API_URL` (default `http://localhost:8000`). Each route function is `USE_MOCK ? <mock call> : getJson(...)` or `postJson(...)`, with the route of its comment. Never hard-code a backend URL elsewhere.

## Work with the data

- **Leave the extracted data out of git.** Never commit `data/csv/`, `data/processed/`, `.venv/` or files over 100 MB.
- **Prevent leakage.** Build features only from games on earlier days. Split the data by season.
- **Keep the experiments.** The scripts refuse to overwrite an existing output folder. Choose a new folder rather than deleting old results.

## Branches, commits and documentation

- **Branches:** `development` is the default branch, and `main` holds releases. Work on a `type/task` branch, for example `feature/coach-api`, and merge through a pull request. Read the [branch guide](.claude/skills/branch-naming/SKILL.md).
- **Commits:** Commit only when the user asks. Write messages in English, in the NASA cFS format, for example `Fix #12, Add data overview notebook`. Make one commit per topic. Read the [commit guide](.claude/skills/commit/SKILL.md).
- **Documentation:** Write README files and guides in plain English. Read the [documentation guide](.claude/skills/docs-style/SKILL.md).
- **Secrets:** Never read or commit `.env` files or credentials. The `backend/.env.example` and `frontend/.env.example` files hold no secrets. You may read and commit them.

## Known issues

- **`scripts/prepare_data.py` crashes on Windows at the end of a run.** `inventory()` keys inputs with backslashes, but the cross-source reads use forward slashes. `finish()` then raises `KeyError: 'mtime_ns'`.
- **`tests/test_horizon.py` fails on every system.** The test patches `plan_horizon.build_features`, but it imports `scripts.plan_horizon`, which is a different module object.
