# Handoff: Pedro and Allen work in parallel

Written on 29 December 2026. The feature freeze is on **2 January**, so we have about 4 working days. The final paper is due on 10 January and the demo is on 11 January.

## The goal

1. **Models:** the app does every model and method that the report (`latex/`) defines.
2. **New work:** everything that the app has and the report does not have is documented in the guides (`docs/`). It goes into the report at the end.
3. **Frontend:** the app looks and works better. The team logos are correct.

## The base version

The branch `feature/evaluate-decisions` (Pedro) is the definitive version. We do not merge `feature/finetune-prediction` or `FEATURE/planning-improvements`. We can copy ideas and code from them by hand.

`feature/evaluate-decisions` is the integration branch for this work. It does not go into `development` until the end.

1. Each person makes a branch from `feature/evaluate-decisions`:
   - Allen: `feature/report-models`
   - Pedro: `feature/report-planning`

   ```bash
   git fetch origin
   git checkout -b feature/report-models origin/feature/evaluate-decisions
   ```

2. Each person opens small pull requests into `feature/evaluate-decisions`, 1 for each topic, and does not wait until the end.
3. Each person merges `origin/feature/evaluate-decisions` into their branch every day, to get the other person's merged work.
4. At the end, 1 pull request takes `feature/evaluate-decisions` into `development`.

Nobody pushes straight to `feature/evaluate-decisions`. Every change goes through a pull request.

## Who does what

| Area | Owner | Guide |
|---|---|---|
| Prediction models (AAUTIA): who wins, player production, starting fives, Elo | **Allen** | [ALLEN.md](ALLEN.md) |
| Planning (PLANTIA): rotations, substitutions, next games, comparisons | **Pedro** | [PEDRO.md](PEDRO.md) |
| Frontend, except the Models page | **Pedro** | [PEDRO.md](PEDRO.md) |
| Models page of the frontend | **Allen** | [ALLEN.md](ALLEN.md) |

**Do not change `latex/` yet.** The report is updated at the end, after the code is done. Until then, write each new method and result into the guides in `docs/`, so the report can take its text from them.

## Files that each person owns

Only the owner changes these files. If you must change a file that the other person owns, tell them first.

| Allen | Pedro |
|---|---|
| `ml/**` | `decisions/**` |
| `backend/src/ai/training/**` | `backend/src/ai/decision/**` |
| `backend/src/ai/prediction/**` | `backend/src/ai/evaluation/**` |
| `backend/src/features/**`, `backend/src/preparation/**` | `backend/src/data/**` |
| `frontend/src/views/Model*.tsx`, `frontend/src/components/ModelVersions.tsx` | every other file in `frontend/src/` |
| `frontend/src/api/` folders of the new models | `frontend/src/api/` folders `genetic-algorithm`, `mdp`, `ahp`, `evaluation`, `data` |
| `docs/MODELS.md`, `docs/ML_SERVICE.md`, `docs/RESULT_PREDICTION.md`, `docs/PERFORMANCE_EVALUATION.md`, `docs/DATA_GUIDE.md` | `docs/GAME_PLAN.md`, `docs/NEXT_GAMES.md`, `docs/DECISION_EVALUATION.md`, `docs/DECISIONS_SERVICE.md`, `docs/FRONTEND_DATA_MAP.md`, `docs/DEMO.md` |

### Shared files

Both people change these files. Keep each change small, add lines and do not reorder them, and merge `origin/feature/evaluate-decisions` before you push:

- `backend/src/main.py` and `backend/src/dependencies.py`: add your services and routers at the end of each list.
- `backend/config.yaml`: Allen owns `training:`. Pedro owns `decision:`.
- `database/init/schema.sql`: see "Schema changes" below.
- `frontend/src/api/index.ts` and `frontend/src/main.tsx`: add 1 line for each new folder or route.
- `README.md` and `AGENTS.md`: update them in the same pull request as the change.

### Schema changes

The schema is the riskiest shared file. PostgreSQL runs `database/init/schema.sql` only when it creates an empty volume, and there is no migration tool. A table that does not match the code makes `POST /preparation` fail with status 500 (for example `column "home_margin" of relation "game_features" does not exist`).

- **Only Allen changes `schema.sql`.** If Pedro needs a column or a table, he asks Allen.
- **Add, never change.** Add new columns at the end of a table, or add new tables. Do not rename, drop or reorder columns, and do not change a type. Pedro's code reads the tables too.
- **Keep the schema and the code together.** `write_table` (`backend/src/db.py`) copies the columns of each frame into the table, so each new column must be in `schema.sql` and in the frame that `PreparationService` builds, in the same pull request.
- **1 pull request for each schema change.** Its title starts with "Schema:". Tell the other person before you merge it.
- **After a schema change is merged, both people reset the database:**

  ```bash
  docker compose down -v
  docker compose up -d --build
  curl -X POST http://localhost:8000/preparation
  docker compose exec backend .venv/bin/python src/train.py
  ```

  The reset deletes the saved model versions, so train again. Preparation takes about 7 minutes.
- **On a merge conflict in `schema.sql`,** keep both sides' new lines, then reset the database as above.
- **Pedro's own results do not live in the database.** The decision evaluation writes `backend/evidence/decisions.json`, so a reset never loses it.

## The contract between the 2 parts

Pedro's planner needs 1 new thing from Allen: the **starting-five coefficient** of each player (the report calls it β, in `desempenho.tex`). The report adds it to the objective of the rotation as λ·Σ βᵢ·sᵢ, with λ = 1.

Agree on this shape on day 1, and then each person builds their side:

- Allen gives a function in `backend/src/ai/prediction/`:
  - `LineupService.coefficients(team_id: str, game_id: str) -> dict[str, float]`, with the player id and β.
  - A player with no coefficient is left out. The planner then uses 0 and marks the player.
  - The function reads only seasons before the game, so the future does not leak in.
- Until Allen's version lands, Pedro uses a fake service in the tests that returns `{}`.

Allen also changes the win chance (see ALLEN.md, part 1). If the "before any plan" win chance in the Matchup tab comes from a new model, Allen keeps the current `WinChance` dataclass, so Pedro's views do not change.

## Rules for everybody

- Read `AGENTS.md` first. It holds the code rules, the checks and the test steps.
- Two rules of `AGENTS.md` will change: "ML service fits linear and ridge only" and "Keep the algorithms to a GA and an MDP". The owner of the change updates `AGENTS.md` in the same pull request.
- Run every check of the parts that you changed, and test in the running app (`docker compose up -d --build`).
- Write no em dashes or en dashes. Use a plain hyphen.
- Commit messages follow `.claude/skills/commit/SKILL.md`.
- The code and the guides are in plain English. The report (later) is in Portuguese (Portugal).
- Leakage: build features only from earlier days, and split by season (train 2019-20 to 2023-24, validation 2024-25, test 2025-26).
- Never tune settings on the test season.

## Earlier experiments

`reports/experiments_2026-12-14/` holds the experiments that `docs/SPEC.md` marks as measured on 14 December. Its `win/RESULTS.md` has the exact Elo definition, and `ga/RESULTS.md` compares the GA with the exact optimum. The scripts read paths from a temporary folder, so change the paths before you run them.
