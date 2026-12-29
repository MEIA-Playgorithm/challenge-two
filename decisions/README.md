# Decisions service

The decisions service runs 2 algorithms: a genetic algorithm and a Markov decision process (MDP). It knows nothing about basketball. The backend sends the whole problem in each request. The contract, with examples, is in [docs/DECISIONS_SERVICE.md](../docs/DECISIONS_SERVICE.md).

| Route | What it does |
|---|---|
| `POST /genetic-algorithm` | Chooses 1 option for each item and respects the resource limits. |
| `POST /mdp` | Finds the best action in each state of a problem that ends. |

The service holds no state and uses no database. It runs 4 processes, so it answers 4 searches at the same time (`WORKERS` in `src/main.py`). The algorithm settings are constants at the top of each algorithm file.

## Run it

Run these commands from `decisions/`. If `uv` is not on the PATH, use `..\backend\.venv\Scripts\uv.exe`.

| Task | Command |
|---|---|
| Install dependencies | `uv sync` |
| Start the server with auto-reload | `uv run python src/main.py --dev` |
| Start the server | `uv run python src/main.py` |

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
| Run the tests | `uv run pytest` |
| Find lint errors | `uv run ruff check .` |
| Check the formatting | `uv run ruff format --check .` |
| Check the types | `uv run ty check` |

## Code map

| File | What it holds |
|---|---|
| `src/main.py` | `create_app()`, the error handlers and the server start. |
| `src/settings.py` | The host and the port, read from environment variables. |
| `src/errors.py` | The error class `BadRequestError` (status 400). |
| `src/genetic_algorithm.py` | The genetic algorithm, its constants and its checks. |
| `src/mdp.py` | The backward induction of the MDP and its checks. |
| `src/routes/` | 1 file for each route. |
| `tests/` | The tests of the 2 routes. |
