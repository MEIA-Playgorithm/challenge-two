<p align="center">
  <img src="docs/assets/playgorithm-logo.png" alt="Playgorithm logo" width="200">
</p>

# challenge-two

Playgorithm helps a basketball coach plan the minutes of the players. It uses NBA (National Basketball Association) data to predict the players and the games, and it plans 1 game or the next games together. This is an academic machine learning project.

To find out what each data file contains, read the [data guide](docs/DATA_GUIDE.md).

## What is in this repository

```
frontend/                 the web app
backend/                  the API: data, models, predictions and plans
ml/                       the service that fits and predicts (regression, forests and boosting)
decisions/                the service that decides (genetic algorithm and Markov decision process)
database/                 the PostgreSQL schema
scripts/, reports/        the experiments of the written report, and their results
data/archive/             the data, zipped and split into 95 MB parts
data/unzip.sh, unzip.ps1  scripts that rebuild data/csv/ from data/archive/
data/csv/<source>/        the data as CSV files (created by the unzip scripts, not stored in git)
docs/                     the guides
docs/assets/              images used in the docs, such as the team logo
notebooks/                analysis notebooks
```

The notebook `01_data_overview` shows file sizes, row and column counts, sample rows, missing values and the years each source covers.

## Run the app

1. [Get the data](#get-the-data).
2. Copy the database settings: `cp database/.env.example database/.env`.
3. Run `docker compose up -d --build`.
4. Run `curl -X POST http://localhost:8000/preparation` (in Windows PowerShell, `curl.exe`). It fills the database in about 7 minutes.
5. Run `docker compose exec backend .venv/bin/python src/train.py`. It trains the models. The Decisions tab of the Trust page works at once, because its results are in the repository.
6. Open http://localhost:4173.

**Is your database older than 31 December 2026?** The models have new inputs, so the database needs new columns and 2 new tables. Run these 4 commands from the repository root. They remove nothing, and you can run them twice:

```bash
docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < database/player_features_2026-12-30.sql
docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < database/player_value_2026-12-31.sql
docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < database/play_rows_2026-12-31.sql
docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < database/player_rotation_2026-12-31.sql
```

Then do steps 3 to 5 again: build, prepare the data and train. The [data guide](docs/DATA_GUIDE.md#the-value-of-a-player-and-the-chance-to-play) explains the changes.

**Did you run a much earlier version?** Its database has old tables, so start with an empty one after you pull. Either delete the old database with `docker compose down -v` before step 3, or keep it: run `docker compose down`, then add `-p playgorithm-new` after `docker compose` in every command.

| Guide | What it explains |
|---|---|
| [Architecture](docs/ARCHITECTURE.md) | The services and how they work together |
| [Plan one game](docs/GAME_PLAN.md) | Each metric, the method behind it, and how a plan is made |
| [Plan the next games](docs/NEXT_GAMES.md) | How the app chooses the effort of each game |
| [Judge and find a trade](docs/TRADES.md) | How the app judges a trade for both teams, and the check on real trades |
| [Models](docs/MODELS.md) | The training, the versions and the proof that a model works |
| [Show the app](docs/DEMO.md) | An order for the demo, with the numbers on each screen |
| [Evaluate the decisions](docs/DECISION_EVALUATION.md) | How the plans compare with real games, simple rules and exact solutions |
| [Compare the search methods](docs/SEARCH_METHODS.md) | Why the app plans with a genetic algorithm, and when an exact solver is better |

The next sections describe the experiments in `scripts/`. The app does not use them.

## Prepare datasets for machine learning

Run `python3 scripts/prepare_data.py` after extracting the CSV files.
This creates shared game, team, player, injury and event tables in `data/processed/`.
It also writes a quality report, a data dictionary and records that need review.
The default scope covers regular seasons from 2019–20 through 2025–26.
Read the [preparation guide](docs/DATA_PREPARATION.md) for commands, join keys and limitations.
The [quality report](docs/DATA_QUALITY_REPORT.md) records the latest verified run.

## Predict game results

Element 2 compares logistic regression, Random Forest and gradient boosting with home-win and Elo references.
It builds features from earlier days and evaluates a held-out season.
Read the [prediction guide](docs/RESULT_PREDICTION.md) to train a model or predict a fixture.
The [experiment report](reports/result_prediction/RESULTS.md) contains the measured results and figures.

## Evaluate players and starting lineups

Element 3 predicts player points, rebounds and assists from earlier appearances.
It also evaluates starting-quintet associations with full-game point margins.
Read the [evaluation guide](docs/PERFORMANCE_EVALUATION.md) for scope, commands and limitations.
The [performance report](reports/performance/RESULTS.md) contains held-out results.

## Plan starters and minutes

Element 4 uses constraint programming to turn ML priorities into a feasible 48-minute rotation.
Read the [planning guide](docs/ROTATION_PLANNING.md) to edit availability, positions and minute limits.
The [example plan](reports/rotation/RESULTS.md) includes the starting five and minute allocation.

## Plan substitutions with a Markov decision process

Element 5 adapts the order of quarter rotations using a finite-horizon decision policy.
It preserves the Element 4 minute budgets and compares policies under explicit simulation assumptions.
Read the [substitution guide](docs/SUBSTITUTION_PLANNING.md) and the [experiment report](reports/substitutions/RESULTS.md).

A [genetic algorithm comparison](docs/GENETIC_SUBSTITUTIONS.md) evaluates adaptive substitution policies against the exact MDP under the same constraints.

## Plan goals across several games

Element 6 integrates the earlier modules into a multi-game plan with win probabilities and shared minute budgets.
Read the [solver comparison](docs/DECISION_EVALUATION.md#genetic-algorithm-or-cp-sat) of CP-SAT with the genetic algorithm of the app.

Read the [integration guide](docs/HORIZON_PLANNING.md) and the [example horizon](reports/horizon/RESULTS.md).
Run `.venv/bin/python scripts/plan_horizon.py` after preparing data and training the models.

## Get the data

Run one of these commands from the repository folder after you clone it:

```bash
sh data/unzip.sh
```

```powershell
pwsh data/unzip.ps1
```

The script creates `data/csv/` in about 2 minutes. Git ignores that folder.

We store the data as a zip file because the CSV files take up about 9 GB, and GitHub rejects any file over 100 MB. The zip takes up 1.8 GB, split into 19 parts.

## Set up Python

Install the dependencies in a virtual environment inside the project, not in your global Python:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

On Windows, use `python` for the first command and `.venv/Scripts/python` in place of `.venv/bin/python`.

To open the notebooks:

```bash
.venv/bin/python -m jupyter notebook notebooks/
```

## Data sources

| Folder in `data/csv/` | Source | Access |
|---|---|---|
| `kaggle_wyattowalsh_basketball` | https://www.kaggle.com/datasets/wyattowalsh/basketball (license: CC BY-SA 4.0) | Kaggle account required |
| `kaggle_nathanlauga_nba_games` | https://www.kaggle.com/datasets/nathanlauga/nba-games | Kaggle account required |
| `kaggle_eoinamoore_historical_nba` | https://www.kaggle.com/datasets/eoinamoore/historical-nba-data-and-player-box-scores | Kaggle account required |
| `sportsdataverse_injuries` | https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/nba_stats_injury_report | Public (2019 to 2027) |
| `boxscorelab` | https://www.boxscorelab.com/downloads/ | Public (2022-23 to 2026-27) |

## How we prepared the data

We converted every source to CSV and removed duplicates without losing data:

- **Repeated rows:** We removed rows that appeared more than once in the same file, and kept the first copy.
- **wyattowalsh:** This dataset comes in two copies, a set of CSV files and a SQLite database. We merged each table into one CSV file.
  - The two copies write the same values in different ways: `12106.0` in one and `12106` in the other, and an empty text value in one and a blank field in the other. We treated these as equal.
  - Nine tables, including `game` and `play_by_play`, match in both copies.
  - `draft_history` and `draft_combine_stats`: The SQLite copy has every row of the CSV copy, plus more rows. We kept the SQLite copy.
  - `common_player_info`, `player`, `team`, `team_details` and `team_history`: When a record has the same ID but different values in the two copies, we kept the SQLite value. We also kept the records that exist only in the CSV copy. Each team has several rows in `team_history`, one for each period of its history.
  - The dataset also includes an empty DuckDB database file, which we did not keep.
- **eoinamoore:** We converted `PlayByPlay.parquet` to `PlayByPlay.csv`.
- **sportsdataverse:** We kept only the CSV files. The Parquet files in the same release hold the same rows and columns (we checked each year), and the RDS files hold the same data in the format used by the R language.
- **Overlap between sources:** The three Kaggle datasets cover many of the same games, with different column names. We kept them separate. We will combine them when we build the model features.

## Branches and commits

- **Branches:** `development` is the default branch and holds the latest finished work. `main` holds releases only. Make every change through a pull request: from your work branch into `development`, and from `development` into `main` for a release. Push only to your work branches. Name each work branch `type/task`, for example `docs/catalog-data`, `feature/thing` or `bugfix/thing`. Read the [branch guide](.claude/skills/branch-naming/SKILL.md).
- **Commits:** Write commit messages in English. Follow the NASA cFS (core Flight System) Git Commit Guidelines and the seven rules by Chris Beams, for example `Fix #12, Add data overview notebook`. Make one commit for each topic. Read the [commit guide](.claude/skills/commit/SKILL.md).
- **Documentation:** Write README and guide files in plain language, following the NASA writing standards. Read the [documentation guide](.claude/skills/docs-style/SKILL.md).


## Report-model implementation branch

Allen's prediction work follows [the handoff](docs/handoff/ALLEN.md) on feature/report-models.
Pull requests target feature/evaluate-decisions. Read [ML_SERVICE.md](docs/ML_SERVICE.md) for the generic ML extension.
The separate pending Elo schema patch is documented in [DATA_GUIDE.md](docs/DATA_GUIDE.md).
The margin and minutes models remain available. Report classifiers, player-production comparison and starting-five models have their own tabs in the Trust page. Read docs/MODELS.md for verification scope and historical measurements.
