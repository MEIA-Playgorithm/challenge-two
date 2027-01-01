# Architecture

This guide shows how the system is split. Read it before you add or move code. The [AGENTS.md](../AGENTS.md) file holds the coding rules. The [backend README](../backend/README.md) lists the routes.

## Services

| Service | Folder | Port | What it does | Contract |
|---|---|---|---|---|
| Web app | `frontend/` | 4173 (development: 5173) | Shows the pages to the coach. It calls only the backend. | [Data map](FRONTEND_DATA_MAP.md) |
| Backend | `backend/` | 8000 | Knows basketball. It prepares the data, builds the features, trains and versions the models, predicts and decides. | [Plan one game](GAME_PLAN.md), [plan the next games](NEXT_GAMES.md), [models](MODELS.md) |
| ML | `ml/` | 8001 | Fits linear, ridge and logistic regression, random forests and gradient boosting, and predicts. It stores nothing. | [ML service](ML_SERVICE.md) |
| Decisions | `decisions/` | 8002 | Runs a genetic algorithm or a Markov decision process (MDP). It stores nothing. | [Decisions service](DECISIONS_SERVICE.md) |
| Database | `database/` | 5432 | PostgreSQL: the prepared tables, the features and the model versions. Only the backend uses it. | [Data guide](DATA_GUIDE.md) |

The ML and the decisions services know no basketball. Their only settings are the host and the port. The backend turns a basketball question into rows, items or states, sends it and reads the answer.

## From the data to a decision

1. **Prepare:** `POST /preparation` cleans the raw files and writes the tables and the features.
2. **Train:** `python src/train.py` trains the 5 models with the ML service and saves a version of each one.
3. **Predict:** ridge predicts the points, rebounds, assists and minutes of each player. Linear regression predicts the margin of the game, which gives the win chance.
4. **Plan one game:** the genetic algorithm chooses the starters and the minutes. The MDP orders the substitutions.
5. **Plan the next games:** the genetic algorithm plans each game with 3 efforts. The MDP chooses the effort of each game to reach the goal of the coach.

## Rules

1. The features of a game use only what is known before that game. The data is split by season.
2. The backend keeps every model version. The app predicts with the active one.
3. The backend answers on request and stores no predictions and no plans.
