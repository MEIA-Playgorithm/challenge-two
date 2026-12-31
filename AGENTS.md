# AGENTS.md

This file tells AI (artificial intelligence) coding agents how to work in this repository. Read it before you change anything. The [README](README.md) explains the project for people.

## What this project is

Playgorithm challenge two is an academic machine learning project. It uses NBA (National Basketball Association) data to build a simple management system for basketball coaches. The system has 3 parts:

1. **Data and ML (machine learning):** Python scripts prepare the data, predict game results and player performance, and plan rotations and substitutions.
2. **Backend:** a FastAPI service that exposes the predictions and decisions.
3. **Frontend:** a React single-page app for coaches.

## Find your way around

| Folder or file | What it holds |
|---|---|
| `backend/` | FastAPI service, managed with uv. Read the [backend README](backend/README.md). |
| `ml/` | The generic ML service (FastAPI, port 8001, managed with uv). It fits linear, ridge and logistic regression, random forests and gradient boosting, and predicts with them. It also groups rows with k-means. It stores nothing and knows no basketball. Read the [ML README](ml/README.md) and the [contract](docs/ML_SERVICE.md). |
| `decisions/` | The generic decisions service (FastAPI, port 8002, managed with uv, no database). It runs a genetic algorithm (`POST /genetic-algorithm`) and a Markov decision process (`POST /mdp`), with no settings, and knows no basketball. Read the [decisions README](decisions/README.md) and the [contract](docs/DECISIONS_SERVICE.md). |
| `frontend/` | React and Vite app for the coach (no component library). Read the [frontend README](frontend/README.md). |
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
| Prepare the data, train and score, in 1 command | `uv run python src/run_all.py` |
| Score the decisions on real games | `uv run python src/evaluate.py` |
| Start the server with auto-reload | `uv run src/main.py --dev` |
| Run the tests | `uv run pytest` |
| Find lint errors | `uv run ruff check .` |
| Check the formatting | `uv run ruff format --check .` |
| Check the types | `uv run ty check` |

If `uv` is not on the PATH, use `.venv\Scripts\uv.exe` (Windows) from `backend/`.

Start the ML service and the decisions service first. The plan routes, the game read, the substitutions, next games and trade routes call the decisions service. Run `python src/train.py` before you start the API. It trains with the ML service and saves the models in the database. The predictions call the ML service. A route answers with status 404 when its model has no active version.

### ML service

Run these commands from `ml/`. The service needs no database:

| Task | Command |
|---|---|
| Install dependencies | `uv sync` |
| Start the server with auto-reload | `uv run python src/main.py --dev` |
| Run the tests | `uv run pytest` |
| Find lint errors | `uv run ruff check .` |
| Check the formatting | `uv run ruff format --check .` |
| Check the types | `uv run ty check` |

If `uv` is not on the PATH, use `..\backend\.venv\Scripts\uv.exe`.

### Decisions service

Run these commands from `decisions/`. The service needs no database:

| Task | Command |
|---|---|
| Install dependencies | `uv sync` |
| Start the server with auto-reload | `uv run python src/main.py --dev` |
| Run the tests | `uv run pytest` |
| Find lint errors | `uv run ruff check .` |
| Check the formatting | `uv run ruff format --check .` |
| Check the types | `uv run ty check` |

If `uv` is not on the PATH, use `..\backend\.venv\Scripts\uv.exe`.

### Frontend

Run these commands from `frontend/`. You need Node.js 22.22 or newer:

| Task | Command |
|---|---|
| Install dependencies | `npm ci` |
| Start the development server | `npm run start:dev` (same as `npm run dev`) |
| Type check and build | `npm run build` |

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
- **ML service:** `uv run ruff check .`, `uv run ruff format --check .`, `uv run ty check` and `uv run pytest`, from `ml/`.
- **Decisions service:** `uv run ruff check .`, `uv run ruff format --check .`, `uv run ty check` and `uv run pytest`, from `decisions/`.
- **Frontend:** `npm run build`, from `frontend/`.
- **Scripts:** `python -m unittest discover -s tests`.

### Test in the running app

Test every change in the running app. Use Docker (`docker compose up -d --build`) or the development servers:

- **ML service:** `uv run python src/main.py --dev` (from `ml/`)
- **Decisions service:** `uv run python src/main.py --dev` (from `decisions/`)
- **Backend:** `uv run src/main.py --dev`
- **Frontend:** `npm run start:dev`

If the user already runs the backend or the frontend in a terminal, use that instance. Do not start a second one. Lint and build checks alone do not count as a test.

## Write backend code

The backend code in `backend/src/` is split into 4 paths: `preparation/` and `features/` build the data, `ai/` trains, predicts and decides, and `data/` reads tables for the web app. Each folder holds its frozen dataclasses, its services and its logic. Each folder with routes holds them in `routes/<topic>.py`.

| Part | Folder | Rules |
|---|---|---|
| Entry point and wiring | `src/main.py` | `create_app(settings, ml_client, decisions_client)` builds every service by hand, keeps it on `app.state`, registers one exception handler for each error class and includes one router for each route file. The file also creates the one `app` instance and starts uvicorn (`--dev` reloads). Docker runs `python src/main.py`. |
| Providers | `src/dependencies.py` | One provider `get_x_service(request)` and one alias `XServiceDep = Annotated[X, Depends(...)]` for each service. Routes get their services by injection. |
| Routes | `src/<folder>/routes/<topic>.py` | Each file has `router = APIRouter(tags=[...])` and one decorated function for each route. A route holds no logic. It returns a dataclass directly. The backend has no response schemas and no `to_*` converters. A request body (Pydantic) lives in the route file. The one exception is `PlanRequest`, a dataclass in `ai/decision/planning.py`. |
| Settings and errors | `src/settings.py`, `src/config.py`, `src/errors.py` | `settings.py` reads the environment variables, including `APP_HOST`, `APP_PORT`, `DATA_DIR`, `ML_URL` (the ML service, default `http://localhost:8001`), `DECISIONS_URL` (the decisions service, default `http://localhost:8002`) and `CONFIG_FILE`. They can come from `backend/.env` (copy `backend/.env.example`). `config.py` holds the types and the loaders of `backend/config.yaml`, read once at startup. `errors.py` holds the error classes. |
| Preparation | `src/preparation/` | Only the common fixes of the raw CSV (comma-separated values) files. `POST /preparation` writes 11 tables and calls the ML service for the chances to play, and it never empties `model_versions`. Read [docs/DATA_GUIDE.md](docs/DATA_GUIDE.md). |
| Features | `src/features/` | The model inputs and targets: the game and player features and the fixtures. `usual_rotation.py` holds the one rule of the usual rotation and the one rule of who plays (`is_absent`). `player_value.py` gives each player 1 value in points of margin and fills `diff_lineup_value`, which the win chance, the plans, the trades and the rest nights use. `availability_features.py` builds the inputs of the chance to play. `opening_squads.py` holds the one rule of who belongs to a team before a game (`TeamLists`). |
| Training | `src/ai/training/`, `src/ai/ml_client.py` | The ML service fits and predicts and keeps nothing ([docs/ML_SERVICE.md](docs/ML_SERVICE.md)). The specs are in `training.models` of `config.yaml`. `TrainingService` splits the rows by season, scores the model, measures its evidence (`evidence.py`, `outcome.py`, `leakage.py`, rules in [docs/MODELS.md](docs/MODELS.md)) and saves it as a new version in `model_versions`. At most 1 version of a name is active. `python src/train.py` trains and activates every model. |
| Prediction | `src/ai/prediction/` | Builds the feature rows and sends them to the ML service for the models `game_result` (the home margin) and `player_performance` (points, rebounds, assists and minutes). `LineupService` gives the starting-five coefficients to the planner, and only from versions that learned from seasons before the game. The models `game_win` and `player_production` are comparisons for the Models page. A player with the injury status `Out`, or with a chance to play under 60%, does not play ([docs/AVAILABILITY.md](docs/AVAILABILITY.md)). With fewer than 8 players left, the next most likely ones count too (`fill_short_squad`). It gives the win chance, the horizon chances, the players of a game and their roles (from what is known before the game), the prediction errors and the expected wins. Services never import FastAPI. |
| Decision | `src/ai/decision/` | The planners: the plan of a game (GA) with its win chance, checks and game read, the trades, the substitution order (1 MDP for each quarter), the rest of the starters in the last quarter (MDP) and the plan of the next games (MDP). `goals_service.py` ranks 8 plans with the goals of the coach (AHP). Both algorithms run in the decisions service, through `DecisionsClient` (`src/ai/decisions_client.py`). A status 400 from it becomes an `InvalidDataError` (status 422). A service or a database that does not answer becomes a `ServiceDownError` (status 503). The rules are in [docs/GAME_PLAN.md](docs/GAME_PLAN.md), [docs/GOALS.md](docs/GOALS.md), [docs/CLOSING.md](docs/CLOSING.md), [docs/TRADES.md](docs/TRADES.md) and [docs/NEXT_GAMES.md](docs/NEXT_GAMES.md). Services never import FastAPI. |
| Starting five | `src/ai/prediction/lineup_service.py` | `LineupService.coefficients(team_id, game_id)` gives the starting-five coefficient of each player, in points of margin. It uses only saved `starting_fives` versions fitted on seasons before the game. A player whom the model does not know is left out. `decision.lineup_weight` in `config.yaml` sets the weight of a coefficient in the plan. |
| Evaluation | `src/ai/evaluation/`, `src/evaluate.py` | Scores the decisions on real games. `python src/evaluate.py` saves the results in `backend/evidence/decisions.json` and `GET /evaluation` serves them. `python src/study_plans.py` studies the plan settings on the validation season with its own models, in `backend/evidence/plan_settings.json`. `python src/study_absences.py` tests the rule for absent players, in `backend/evidence/absences.json`. `python src/study_decisions.py` measures how much a decision can change, in `backend/evidence/decision_study.json`. Read [docs/DECISION_EVALUATION.md](docs/DECISION_EVALUATION.md). |
| Policy comparison | `src/ai/evaluation/policy_comparison.py` | Compares 4 policies of the substitution order: the exact MDP, a genetic algorithm, the fixed order and the best lineup of each block. It serves the evaluation only. The app never plans with it. |
| Caches | in memory | `RequestCache` keeps the answers of the slow services, the players of a game for each model version, and the answers of the decisions service (the same problem always has the same answer). Equal requests at the same time share 1 computation. Never change an object that comes from a cache. `RawDataService` and `TableService` keep their tables. |
| Data | `src/data/` | Reads the tables for the web app: the season, the injury audit, the health check (it never raises) and the tables of the Data page. |

Follow these rules:

- **Keep the code plain.** Use no metaprogramming: no metaclasses, no `setattr` or `getattr` tricks, no dynamic imports, no monkey patching and no clever decorators.
- **Keep scikit-learn out of the backend.** The ML service (`ml/`) holds every model class, fits the models and predicts. The backend sends it feature rows and reads the answers through `MlClient`. The basketball rules of the planners stay in `src/ai/decision/`. Read [docs/ML_SERVICE.md](docs/ML_SERVICE.md).
- **Keep the algorithms to a genetic algorithm and an MDP.** The decisions service (`decisions/`) runs a genetic algorithm and an MDP. The backend calls both. Read [docs/DECISIONS_SERVICE.md](docs/DECISIONS_SERVICE.md).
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

The frontend uses React 19, Vite 6, TypeScript (strict) and React Router 7 (`react-router-dom`). It uses no component library and no chart library. It reads every number from the backend. The Game plan tabs follow [docs/GAME_PLAN.md](docs/GAME_PLAN.md) and [docs/NEXT_GAMES.md](docs/NEXT_GAMES.md). Trades follows [docs/TRADES.md](docs/TRADES.md). The Models page follows [docs/MODELS.md](docs/MODELS.md). The Vite `/health` plugin in `vite.config.ts` answers `GET /health` in development and in `vite preview`. Docker runs `vite preview` on port 4173. Read the [frontend README](frontend/README.md).

Code tree under `frontend/`:

| Path | What it holds |
|---|---|
| `src/main.tsx` | Loads the fonts and the CSS, and builds the router. |
| `src/api/index.ts` | The only entry point of the data access. It re-exports every folder of `src/api/`. |
| `src/api/<algorithm>/` | One folder for each algorithm: `data/`, `linear-regression/`, `ridge/`, `genetic-algorithm/`, `mdp/`, `ahp/` and `evaluation/` (the scores of the decisions). Each holds `types.ts` and, when the algorithm has its own routes, `routes.ts` with one function for each route. |
| `src/api/combined.ts` | The routes that mix algorithms: `getGamePlayers`, `getPredictionErrors` and `getGameRead`. |
| `src/api/common.ts`, `src/api/client.ts` | The shared types and constants, and the helpers that call the backend. |
| `src/state/` | The replay point and the game plan of the next game (`replay.tsx`), the Play button (`play.tsx`), and the change of team (`entrance.tsx`). |
| `src/views/` | One file for each view. |
| `src/components/` | The shell, the court, the charts and small UI parts. |
| `src/hooks/` | The logic of the views, for example `useResource.ts`. |
| `src/lib/` | Helpers, the glossary, and the texts that say where each number comes from. |
| `src/assets/logos/` | The 30 team logos of 2025-26, 1 SVG (vector image) file for each team id. `TeamLogo` in `src/components/Media.tsx` loads them. Only the player photos come from the NBA CDN (content delivery network). |
| `src/styles/app.css` | All the CSS. |

Routes today: Home (`/`: the next game, what decides it, who is out, and the season with the Play button), Season (`/season`, a player at `/season/player/:playerId`, and Look back at `/season/game/:gameId`, the plan next to a played game), Game plan (`/plan`, with the tabs Matchup, Rotation, Strategy, Substitutions, Last quarter and Next games), Game sheet (`/sheet`, 1 printable page for the bench), Predictions (`/predict`), Trades (`/trades`), Trust (`/models`) and Data (`/data`). The route `/decide` redirects to `/plan?tab=subs`. A Not found page answers every other address. The coach picks any of the 30 teams, and the day, in the top bar of every page. Views read it as `team` from `useReplay()`, so never write a team name or id in a view. Add `?state=loading`, `slow` or `error` to an address to preview a screen state. The Strategy tab and Trades use the coach priorities. The coach picks a fixed profile or compares the stats in pairs with AHP (analytic hierarchy process). The priorities are choices of the coach, not a decision algorithm.

Follow these rules:

- **Write for a coach who knows no statistics.** Each page answers 1 question in its first line. Use no names of methods, no statistics words and no course names. Only the technical parts of the Trust page (`/models`) name the methods, after a plain sentence.
- **Use plain CSS.** Write all the CSS in `src/styles/app.css`. Add no component library, no CSS framework and no chart library. Draw each chart as a small SVG component.
- **Use the colours of the 2 teams.** The app is dark glass with no green of its own. White marks an action. The colours of tonight's teams (`--us` and `--them`, set by the shell from `src/lib/teams.ts`) mark the data. Set every other colour once, as a CSS variable in `src/styles/app.css`. New code must use these variables.
- **Use the Archivo font.** 1 family for text and numbers, from `@fontsource-variable/archivo`. Size and weight make the order of importance.
- **Send every data call through `src/api`.** A view or component imports only from `src/api` (the index). It never reads an algorithm folder directly.
- **Put each data item in the folder of its algorithm.** Add a one-line comment that names the algorithm and the page. A route that mixes algorithms goes in `src/api/combined.ts`, with a type built from the parts in the algorithm folders. Read the [frontend data map](docs/FRONTEND_DATA_MAP.md).
- **Do not scroll the page.** On windows wider than 1100 pixels, each view fits the window. Split it with a switch or tabs. Only a long list of rows scrolls, inside its panel.
- **Do not scroll a table sideways.** Only the raw, processed and features tables of the Data page do. On a phone, use the `fold` class and `data-label` on the cells.
- **Separate drawing from logic.** Components draw. Hooks hold the logic.
- **Keep TypeScript strict.** Use no `any`.
- **Add a view in 2 steps.** Create `src/views/<Name>.tsx`. Add its `Route` in `src/main.tsx`, and its link and icon in `PAGES` and `ICON` of `src/components/Shell.tsx`.
- **Call the backend in one way.** Each route function is one `getJson(...)` or `postJson(...)` call with a short comment. `src/config.ts` is the only file that reads `VITE_API_URL` (default `http://localhost:8000`). Never hard-code a backend URL elsewhere.
- **Invent no number.** Every number on the screen comes from the backend or from plain arithmetic on its answers.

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
