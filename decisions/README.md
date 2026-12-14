# Decisions service

The decisions service runs 4 generic methods: a genetic algorithm (`POST /genetic-algorithm`), a 0/1 linear program (`POST /linear-program`, OR-Tools with SCIP), AHP (`POST /ahp`) and TOPSIS (`POST /topsis`). It knows nothing about basketball. The backend sends the numbers in each request. The contract is in [docs/DECISIONS_SERVICE.md](../docs/DECISIONS_SERVICE.md).

The service holds no state and uses no database.

## Run it

Run these commands from `decisions/`. If `uv` is not on the PATH, use `..\backend\.venv\Scripts\uv.exe`.

| Task | Command |
|---|---|
| Install dependencies | `uv sync` |
| Start the server with auto-reload | `.venv\Scripts\python.exe src\main.py --dev` |
| Start the server | `.venv\Scripts\python.exe src\main.py` |

The server listens on port 8002. Open http://localhost:8002/docs for the API. With Docker, run `docker compose up -d --build` from the repository root.

## Settings

The service reads environment variables. [.env.example](.env.example) lists them with their defaults. The service does not load `.env` when you run it on your computer, so set the variables in your shell.

| Variable | Default |
|---|---|
| `APP_HOST` | `127.0.0.1` |
| `APP_PORT` | `8002` |

## Check the code

| Task | Command |
|---|---|
| Run the tests | `.venv\Scripts\pytest.exe` |
| Find lint errors | `.venv\Scripts\ruff.exe check .` |
| Check the formatting | `.venv\Scripts\ruff.exe format --check .` |
| Check the types | `.venv\Scripts\ty.exe check` |

## Code map

| File | What it holds |
|---|---|
| `src/main.py` | `create_app()`, the error handler (status 400 for a `BadRequestError`) and the server start. |
| `src/settings.py` | The settings, read from environment variables. |
| `src/errors.py` | The error class `BadRequestError`. |
| `src/routes/` | One route file for each method, with its request body. |
| `src/decisions.py` | The genetic algorithm (plain Python, `random.Random(seed)`), its checks (status 400) and its result dataclass. |
| `src/linear_programming.py` | The 0/1 linear program (OR-Tools, SCIP, exact optimum) and its checks. |
| `src/multicriteria.py` | AHP (weights and consistency ratio) and TOPSIS (closeness). |
| `tests/` | The tests of the algorithm and the route. |
