# ML service

The ML (machine learning) service trains and serves scikit-learn models. It knows nothing about basketball. The backend sends the table name, the columns, the target, the split and the technique in each request. The contract is in [docs/ML_SERVICE.md](../docs/ML_SERVICE.md).

The service reads the table that a request names from PostgreSQL. It never writes to the database. It stores the models in the `models/` folder at the repository root.

## Run it

Run these commands from `ml/`. If `uv` is not on the PATH, use `..\backend\.venv\Scripts\uv.exe`.

| Task | Command |
|---|---|
| Install dependencies | `uv sync` |
| Start the server with auto-reload | `.venv\Scripts\python.exe src\main.py --dev` |
| Start the server | `.venv\Scripts\python.exe src\main.py` |

The server listens on port 8001. Open http://localhost:8001/docs for the API. The database must run (`docker compose up -d db` from the repository root).

With Docker, run `docker compose up -d --build` from the repository root. Docker starts the `ml` service next to the backend.

## Settings

The service reads environment variables. [.env.example](.env.example) lists them with their defaults. Docker reads `ml/.env` if it exists. The service does not load `.env` when you run it on your computer, so set the variables in your shell.

| Variable | Default |
|---|---|
| `APP_HOST` | `127.0.0.1` |
| `APP_PORT` | `8001` |
| `MODELS_DIR` | `models/` at the repository root |
| `DATABASE_HOST`, `DATABASE_PORT`, `DATABASE_NAME`, `DATABASE_USER`, `DATABASE_PASSWORD` | `localhost`, `5432`, `playgorithm_challengetwo`, `playgorithm`, `playgorithm` |

## Check the code

| Task | Command |
|---|---|
| Run the tests | `.venv\Scripts\pytest.exe` |
| Find lint errors | `.venv\Scripts\ruff.exe check .` |
| Check the formatting | `.venv\Scripts\ruff.exe format --check .` |
| Check the types | `.venv\Scripts\ty.exe check` |

The tests create the database `playgorithm_ml_test` on the same server, so the database must run.

## Code map

| File | What it holds |
|---|---|
| `src/main.py` | `create_app(settings)`, the error handlers and the server start. |
| `src/routes/` | The routes: `training.py` and `models.py`. |
| `src/ml.py` | The techniques, the split, the metrics, and the train and predict functions. |
| `src/store.py` | Reads and writes `models/<name>/`. |
| `src/db.py` | The PostgreSQL access. |
