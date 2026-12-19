# Architecture

Status: the frontend, the backend, the database, the ML service and the decisions service are built.

This guide shows how the system is split. Read it before you add or move code. The [AGENTS.md](../AGENTS.md) file holds the coding rules. The [backend README](../backend/README.md) lists the routes.

## Services

The web app shows data and asks the backend to do things: show tables, predict and decide. Everything goes through REST (Representational State Transfer) calls.

| Service | Folder | Port | What it does |
|---|---|---|---|
| Frontend | `frontend/` | 4173 (development: 5173) | The React app for coaches. It calls only the backend. |
| Backend | `backend/` | 8000 | Prepares the data, builds the features, serves the tables, predicts and decides. It holds all the basketball code. |
| Database | `database/` | 5432 | PostgreSQL. The backend writes the prepared tables. The ML service reads them. |
| ML service | `ml/` | 8001 | Trains and serves scikit-learn models. It knows no basketball. See the [ML service contract](ML_SERVICE.md). |
| Decisions service | `decisions/` | 8002 | Runs 4 generic decision methods: a genetic algorithm (`POST /genetic-algorithm`), a 0/1 linear program (`POST /linear-program`, OR-Tools with SCIP), AHP (`POST /ahp`) and TOPSIS (`POST /topsis`). It has no database, stores nothing and knows no basketball. See the [decisions service contract](DECISIONS_SERVICE.md). |

Only the frontend and the backend hold basketball code. The ML service gets the table name, the columns, the target, the split and the technique in each request. The decisions service gets items, options, values, resource uses and limits, linear programs, pair matrices and criteria matrices.

## How the services talk

- The frontend calls the backend.
- The backend reads and writes PostgreSQL.
- The backend calls the ML service through `MlClient` (`backend/src/ai/ml_client.py`). The setting `ML_URL` holds the address.
- The ML service reads the table that a request names from PostgreSQL. It never writes to it.
- The ML service stores the models in `models/<name>/`.
- The backend calls the decisions service through `DecisionsClient` (`backend/src/ai/decisions_client.py`). The setting `DECISIONS_URL` holds the address. The backend builds the items, options and limits and reads the choices. The decisions service runs the methods.

`python src/train.py` (from `backend/`) sends the default training requests to the ML service. The ML service must run. The prediction routes answer with status 404 when a model is missing.

## Folders (backend/src/)

```
main.py           create_app(settings, ml_client, decisions_client): the wiring, the error handlers and the routers; starts uvicorn
dependencies.py   one provider and one XServiceDep alias for each service
settings.py       settings from environment variables
config.py         the types and loaders of config.yaml
errors.py         the error classes
train.py          python src/train.py: sends the default specs to the ML service
preparation/      raw CSV -> clean tables (games, team_games, player_games)
features/         model inputs and targets
ai/
  ml_client.py    MlClient, the client of the ML service
  decisions_client.py  DecisionsClient, the client of the decisions service
  training/       TrainingSpec, TrainingService
  prediction/     win chance, horizon chances, players, prediction errors, expected wins
  decision/       the ranking (AHP and TOPSIS), the plan of the starting five and the minutes (a linear program and a genetic algorithm on the same problem), the rest plan and the substitution order (an MDP)
data/             tables for the web app: season, health, Data page
```

CSV means comma-separated values. MDP means Markov decision process.

## The 4 paths of the backend

| The web app asks | The backend does |
|---|---|
| Show something | `data/` reads the tables and returns them |
| Train | `ai/training/` sends the spec to the ML service, which fits the model and stores it |
| Predict | `ai/prediction/` builds the feature rows, calls the ML service and returns the chances |
| Decide | `ai/decision/` uses the predictions and the coach's inputs and returns a plan |

`preparation/` and `features/` feed all 4 paths. They apply only common fixes and build the model inputs.

## Types

Use one type for each thing (a dataclass). The code returns it and the route sends it as it is. The backend has no response schemas, no converter functions and no copies of the same type. A request body is a Pydantic class in the route file.

## Rules

1. A route file has one `APIRouter` and one decorated function for each route. A route holds no logic. It calls one service method and returns the result.
2. A service comes from `dependencies.py` by injection. `create_app` builds every service by hand and keeps it on `app.state`.
3. Each error class in `errors.py` has one status code. `create_app` registers one handler for each class.
4. Only `main.py`, `dependencies.py` and the route files import FastAPI.
5. Features use only games on earlier days. The data is split by season.
6. Decisions are computed on request. Several services keep the last results in memory. See the caches list in the [backend README](../backend/README.md#code-organisation).
7. The backend has no scikit-learn. The ML service holds every model class.
8. The backend has no OR-Tools. The decisions service holds the genetic algorithm, the linear program (OR-Tools), AHP and TOPSIS.

## The decisions service

The decisions service is the fifth service of the plan. AHP turns the profile of the coach into weights and TOPSIS ranks the players. The 0/1 linear program gives the exact plan of the starting five and the minutes (the plan in use) and the rest plan over the next games. The genetic algorithm solves the same plan problem, so the app shows how far the metaheuristic is from the optimum. The substitution Markov decision process stays in the backend. Read the [contract](DECISIONS_SERVICE.md) and the [decisions README](../decisions/README.md).
