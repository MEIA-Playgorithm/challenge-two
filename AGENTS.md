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
| `ml/` | The generic ML service (FastAPI, port 8001, managed with uv). It trains and serves scikit-learn models and knows no basketball. Read the [ML README](ml/README.md) and the [contract](docs/ML_SERVICE.md). |
| `decisions/` | The generic decisions service (FastAPI, port 8002, managed with uv, no database). It runs AHP, TOPSIS and a 0/1 linear program with OR-Tools, and knows no basketball. Read the [decisions README](decisions/README.md) and the [contract](docs/DECISIONS_SERVICE.md). |
| `frontend/` | React, Vite and Mantine app. Read the [frontend README](frontend/README.md). |
| `models/` | The stored models. The ML service writes them. `python src/train.py` (run from `backend/`) asks it to train. |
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
| Train and store the default models | `uv run python src/train.py` |
| Start the server with auto-reload | `uv run src/main.py --dev` |
| Run the tests | `uv run pytest` |
| Find lint errors | `uv run ruff check .` |
| Check the formatting | `uv run ruff format --check .` |
| Check the types | `uv run ty check` |

If `uv` is not on the PATH, use `.venv\Scripts\uv.exe` (Windows) from `backend/`.

Start the ML service and the decisions service first. The ranking, minutes, starters and rest routes call the decisions service. Run `python src/train.py` before you start the API. It sends the training to the ML service, which stores the models in `models/`. The predictions call the ML service. A route answers with status 404 when its model is missing.

### ML service

Run these commands from `ml/`. The database must run:

| Task | Command |
|---|---|
| Install dependencies | `uv sync` |
| Start the server with auto-reload | `.venv\Scripts\python.exe src\main.py --dev` |
| Run the tests | `.venv\Scripts\pytest.exe` |
| Find lint errors | `.venv\Scripts\ruff.exe check .` |
| Check the formatting | `.venv\Scripts\ruff.exe format --check .` |
| Check the types | `.venv\Scripts\ty.exe check` |

If `uv` is not on the PATH, use `..\backend\.venv\Scripts\uv.exe`. The tests create the database `playgorithm_ml_test` on the same server.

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
- **Frontend:** `npm run build`.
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
| Routes | `src/<folder>/routes/<topic>.py` | Each file has `router = APIRouter(tags=[...])` and one decorated function for each route. A route holds no logic. It returns a dataclass directly. The backend has no response schemas and no `to_*` converters. A request body (Pydantic) lives in the route file. |
| Settings and errors | `src/settings.py`, `src/config.py`, `src/errors.py` | `settings.py` reads the environment variables, including `APP_HOST`, `APP_PORT`, `DATA_DIR`, `ML_URL` (the ML service, default `http://localhost:8001`), `DECISIONS_URL` (the decisions service, default `http://localhost:8002`) and `CONFIG_FILE`. They can come from `backend/.env` (copy `backend/.env.example`). `config.py` holds the types and the loaders of `backend/config.yaml`, read once at startup. `errors.py` holds the error classes. |
| Preparation | `src/preparation/` | Only the common fixes of the raw CSV (comma-separated values) files: types, renames, ids, dates, missing ids and scores, duplicates, regular season games and minutes. It builds the `games`, `team_games` and `player_games` tables. |
| Features | `src/features/` | The model inputs and targets: the game, player and availability features and the fixtures. |
| Training | `src/ai/training/`, `src/ai/ml_client.py` | The backend trains nothing itself. `MlClient` (httpx) calls the ML service (`docs/ML_SERVICE.md`): `/train` and `/models`. `TrainingSpec` (name, data, target, model, parameters) and `TrainingService` send `/train` requests with the feature list of the table and the split of `config.yaml`. The default specs sit in the `training:` section of `config.yaml`. `python src/train.py` sends them. Routes: `POST /training`, `GET /training/models` and `GET /training/models/{name}` forward to the ML service. The Models page reads `GET /training/models`. |
| Prediction | `src/ai/prediction/` | Builds the feature rows and sends them to the ML service (`MlClient.predict`) for the models `game_result`, `player_performance` and `availability`. It reads the feature columns, the technique and the validation MAE from `MlClient.get_model`. It gives the win chance, the horizon chances, the players of a game, the prediction errors and the expected wins. Services never import FastAPI. |
| Decision | `src/ai/decision/` | The planners. Services never import FastAPI. A folder may import another folder (for example, decision uses prediction). AHP, TOPSIS and every 0/1 linear program run in the decisions service. The backend calls it through `DecisionsClient` (`src/ai/decisions_client.py`, httpx, `DECISIONS_URL`), and a status 400 from the service becomes an `InvalidDataError` (status 422). The decision folder holds the starter choice (`starters.py`, the greedy fill kept as a baseline), the starting five as an assignment problem (`assignment.py`: `build_assignment` and `read_assignment` build and read the 0/1 program, and the service solves it) and the ranking service (`ranking_service.py`, which sends the AHP and TOPSIS calls), the minutes plan (`minutes_problem.py` for the shared rules, `minutes_linear_programming.py` for the exact 0/1 program, and `minutes_service.py` for the service, which plans with that one method), the substitution order as an exact finite-horizon Markov decision process (`substitution_mdp.py` for the MDP and `substitution_mdp_service.py` for the service, which reads the minutes plan in use and compares the MDP, the fixed timeline and the greedy policy), the rest plan over the next games (`rest_problem.py` for the 0/1 linear program and the baseline, with `build_rest_problem` and `read_rest_plan`, `rest_service.py` for the service, which takes the win chances of the horizon games from `HorizonChanceService` in `prediction/horizon_chance_service.py`), the evaluation of 3 plans (`evaluation.py` for the default and equal plans and the margin, `evaluation_service.py` for the service), `request_cache.py` (a per-process cache of the last 16 requests), next to the planners. The ranking service reads the players from the prediction folder. |
| Caches | in memory | `RequestCache` serves the ranking, minutes, rest, evaluation and expected wins services. `RankingService` also keeps the criteria correlations. `GamePlayersService` keeps the grouped played games. `PreparedDataService`, `RawDataService` and `TableService` keep their tables. `PredictionErrorService` keeps nothing. |
| Models | none | The scikit-learn model classes moved to the ML service. The backend has no scikit-learn. The solver moved to the decisions service. The backend has no OR-Tools. |
| Data | `src/data/` | Reads the tables for the web app: the season (`season_service.py`), the health check (`health.py`) and the tables of the Data page (`table_service.py`, `table_view.py`). |

Follow these rules:

- **Keep the code plain.** Use no metaprogramming: no metaclasses, no `setattr` or `getattr` tricks, no dynamic imports, no monkey patching and no clever decorators.
- **Keep scikit-learn out of the backend.** The ML service (`ml/`) holds every model class and trains and serves the models. The backend sends it feature rows and reads the answers through `MlClient`. Planners (assignment, minutes plan, MDP, rest plan) stay in `src/ai/decision/`. Read [docs/ML_SERVICE.md](docs/ML_SERVICE.md).
- **Keep OR-Tools out of the backend.** The decisions service (`decisions/`) runs AHP, TOPSIS and the solver for every 0/1 linear program. It knows no basketball. The backend builds the program (`build_*` functions), sends it through `DecisionsClient` and reads the values (`read_*` functions). Read [docs/DECISIONS_SERVICE.md](docs/DECISIONS_SERVICE.md).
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

The frontend uses React, Vite, [Mantine](https://mantine.dev) (`@mantine/core` and `@mantine/hooks`) and `react-router`. Mantine is open source (MIT licence). The build and runtime setup (Vite and the `/health` plugin) follows the team's challenge-one project.

Code tree under `frontend/src/`:

| Path | What it holds |
|---|---|
| `main.tsx` | Renders `App`. |
| `app/App.tsx` | `MantineProvider` and the router. Maps over `pages` to build the routes. Its `elements` object links each path to a page component. |
| `theme/theme.ts` | The Mantine theme: colours, design tokens and component defaults. |
| `config/env.ts` | Reads `VITE_API_URL`, the backend address. |
| `config/navigation.ts` | The single list of pages. |
| `api/` | Backend calls. `api/routes.ts` lists every backend route. |
| `hooks/` | The logic, for example `useBackendHealth`. |
| `data/` | Data for the Season page: `season.ts` holds the `Player`, `Game` and `Team` types and maps the real games from the backend. The real players come from the backend for each game (`hooks/season/predict.ts`). |
| `components/<Name>/` | One folder for each shared component, for example `BackendStatus`. The `*.module.css` file sits next to it. |
| `components/layout/<Name>/` | One folder for each layout component, for example `AppLayout` (the Mantine `AppShell`) and `Footer`. |
| `pages/<Name>Page/` | One folder for each page: `HomePage`, `SeasonPage`, `ModelsPage`, `DataPage` and `NotFoundPage`. |

`config/navigation.ts` is the single list of pages. The router, the breadcrumbs and the landing cards read it. The header has no navigation links and no mobile menu. Users reach pages from the landing cards.

Pages today: a landing page (`/`), the Season page (`/season`: a replay of the real 2025-26 season of the chosen team: a replay point decides which games show their real result, a next game card plans or plays the next game, and a results calendar and a game review show the played games; a Calendar / Roster / Errors / Wins switch on the calendar card shows the real roster before the replay date, or the running error of the predictions over the games before the replay point (win accuracy, log loss, Brier score, availability accuracy and the MAE of points, rebounds and assists, from `GET /season/{team_id}/prediction-errors`; it loads the first time you open Errors and the first call takes about 3.5 minutes), or the Wins view (the expected final wins of the team, with a 90% range and a histogram of the simulated and exact distributions, from `GET /season/{team_id}/games/{game_id}/expected-wins`; the first call takes about 1.5 to 2 minutes); the game page uses the real players of both teams from `GET /season/{team_id}/games/{game_id}/players`: Predict, Decide, Evaluate, the matchup and the review all read them; the win chance comes from the stored game result model and the player stats from the stored player model, or from the last-10 average when a player has fewer than 5 games this season; a player with no earlier game is listed as "No earlier game" and left out of Decide; the Predict step shows the chance that each player plays (a Plays column, with a "Doubtful" badge under 50%) from the availability model; the Decide step has 5 criteria (production, fatigue, rest, form and youth), the presets Win now, Rest stars and Develop young as AHP pair comparisons (the Custom option shows when you edit them), an "Edit the comparisons" modal with one slider for each pair on the Saaty scale, a consistency ratio badge (consistent under 0.1), weights and a TOPSIS ranking with the starters that all come from the backend (the starting five is a 0/1 assignment problem with the slots G, G, F, F and C: the goal is the closeness times the position fit, a player off position counts 0.8, and a player under 50% to play cannot start unless he is locked as Starter; the step shows a Starting five row with an off-position badge such as "F at C", the value against the greedy fill, and a "Doubtful" badge in the ranking table for a player who cannot start; `GET /planning/criteria` and `POST /season/{team_id}/games/{game_id}/ranking`), a note on criteria that move together from `GET /planning/correlations` (it loads when Decide opens, in the background), a Lock control for each player and the minutes plan from the backend (`POST /season/{team_id}/games/{game_id}/minutes`: an exact 0/1 linear program, solved by the decisions service; the Minutes card shows the one plan in use with its value, the solve time, the player count and an "All limits met" badge, with the tabs Timeline, Minutes and Next games, and no method table, Run again button, convergence view or comparison tooltip; the Timeline tab shows the substitution order from `POST /season/{team_id}/games/{game_id}/substitutions`: a switch between the MDP and the Fixed timeline, a context control (Balanced, Playmaking, Rebounding), a light cell where a player enters, the expected values of the MDP, the fixed timeline and the greedy policy, the simulated gain of the MDP over the fixed timeline ("No measurable gain" when the 95% interval includes 0) and a line "MDP solve: N states, X ms"; when the MDP gives no plan, an alert "No MDP plan" shows the message and the browser fixed timeline stays as a placeholder; the Next games tab shows the rest plan over the next 5 games from `POST /season/{team_id}/games/{game_id}/rest`: a 0/1 linear program with a grid of Play and Rest cells, a "Load" badge for a load-managed player, a "B2B" badge, the win chance of each game, the gain over the baseline, the count of back-to-back rests and the solve time, with the note "Advice for the next games. To rest a player in the next game, lock him Out."); the Evaluate step scores 3 plans on 2 scores with `POST /season/{team_id}/games/{game_id}/evaluation`: the chosen plan (the minutes plan in use, with the ranking's starters), the default plan (top 5 by predicted points start, top 10 by predicted production play, minutes follow the production share) and equal minutes (the same players, 24 minutes each); the default and equal plans honour only "out" locks, and a plan that breaks a limit shows a "Breaks a limit" badge and is not repaired; the scores are the plan value (the minutes objective) and the predicted margin (a fixed formula in `ai/decision/evaluation.py`: (win chance - 0.5) x 20, plus the sum of each player's plus-minus per 48 minutes / 5 x minutes / 48); the scores can choose different plans, and the page shows a "Compare the plans" card and a "Minutes, player by player" card; the game review of past games still uses the browser `defaultMinutes` and `planMargin`; the review compares the predictions with the real box score and shows an availability accuracy tile with the share of an "always plays" guess), the Models page (`/models`: the tabs Game result, Player stats and Availability; each tab shows one card for the trained model from `GET /training/models`: the technique, the target, the train, validation and test rows with their season labels, a collapsible feature list, and the validation and test metrics; a tab shows a note to run `python src/train.py` when its model is missing) and the Data page (`/data`: the Catalogue tab shows the CSV files; the Raw, Processed and Features tabs show the raw, prepared and feature tables with one shared view, `TableView.tsx`). Pages have no title row. The breadcrumbs show the page name, and `PageLayout` draws only the optional actions above the cards.

Follow these rules:

- **Use Mantine first.** Use Mantine components, the theme and style props as much as possible.
- **Follow the styling rules.**
  1. Keep colours and design tokens only in `src/theme/theme.ts`. The theme exposes them as CSS variables through `cssVariablesResolver`.
  2. Set component defaults in the theme with `X.extend(...)`.
  3. Put other custom CSS for one component in a CSS module next to that component. Use Mantine or theme CSS variables in it.
  4. Write no `style={{}}`, no `styles={{}}` and no raw colour values in JSX. Mantine spacing and layout props such as `p`, `mt`, `gap` and `c="dimmed"` are fine.
- **Follow the team blog colours and an Apple-inspired feel.** The colours come from the team blog (playgorithm.blogspot.com) in a dark scheme: page background `#061713`, cards `#0f1e1b` with a thin mint border, mint accent `#2ef2b3`, white text and dimmed text `#8fb3a9`. The Apple inspiration covers the layout and feel only: a calm layout, whitespace, a large radius and the system font stack. Set the colours in `src/theme/theme.ts`. Use a card layout.
- **Fill the window.** Use the full window width (a fluid container). On wide screens each page fits the window with no page scroll. Show long content inside cards (`PanelCard` with a scroll area, tabs or pagination). Narrow screens may scroll the page.
- **Keep the header simple.** The sticky header is translucent and blurred. It shows the breadcrumbs ("Playgorithm › Page") on the left. On the right it shows the "Your team" selector (`useMyTeam`, saved in the browser, default Boston Celtics) and the backend status. The Season page follows the chosen team. The first crumb links home. An inner page may add one more crumb with `useExtraCrumb` (for example the game page on `/season?game=<id>`). Its page crumb then links back to the page. Add no header links, no mobile menu and no separate breadcrumbs row.
- **Add a page in 3 steps.** Create `src/pages/<Name>Page/<Name>Page.tsx`. Add one entry to `src/config/navigation.ts`. Add its path and element to the `elements` object in `src/app/App.tsx`. TypeScript reports an error if a page has no element. Do not add a `Route`, because `App.tsx` builds the routes from `pages`. The landing page then shows a card for the new page.
- **Separate drawing from logic.** Components draw. Hooks hold the logic. Put every hook in `src/hooks/`, for example `useBackendHealth.ts`.
- **Send every HTTP call through `src/api/`.** Write every route in `src/api/routes.ts`.
- **Read the backend address from `config/env.ts` (`VITE_API_URL`).** Never hard-code a URL. Copy `frontend/.env.example` to `frontend/.env` to change it. Vite reads it at build time.
- **Keep TypeScript strict.** Use no `any`.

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
