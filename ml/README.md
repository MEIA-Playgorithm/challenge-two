# ML service

The ML (machine learning) service trains and runs 2 algorithms: linear regression and ridge regression. It knows nothing about basketball. The backend sends the data in each request, and it saves the trained model. The contract, with examples, is in [docs/ML_SERVICE.md](../docs/ML_SERVICE.md).

| Route | What it does |
|---|---|
| `POST /train` | Trains a model on rows of numbers and returns it as plain JSON. |
| `POST /predict` | Predicts rows with a model that the request holds. |

The service holds no state, stores no files and uses no database. The ridge strength is a constant in `src/linear_model.py`.

## Run it

Run these commands from `ml/`. If `uv` is not on the PATH, use `..\backend\.venv\Scripts\uv.exe`.

| Task | Command |
|---|---|
| Install dependencies | `uv sync` |
| Start the server with auto-reload | `.venv\Scripts\python.exe src\main.py --dev` |
| Start the server | `.venv\Scripts\python.exe src\main.py` |

The server listens on port 8001. Open http://localhost:8001/docs for the API. With Docker, run `docker compose up -d --build` from the repository root.

## Settings

The service reads environment variables. [.env.example](.env.example) lists them with their defaults. The service does not load `.env` when you run it on your computer, so set the variables in your shell.

| Variable | Default |
|---|---|
| `APP_HOST` | `127.0.0.1` |
| `APP_PORT` | `8001` |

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
| `src/main.py` | `create_app()`, the error handlers and the server start. |
| `src/settings.py` | The host and the port, read from environment variables. |
| `src/errors.py` | The error class `BadRequestError` (status 400). |
| `src/linear_model.py` | The `LinearModel` dataclass and the train and predict functions. |
| `src/routes/` | 1 file for each route. |
| `tests/` | The tests of the 2 routes. |
