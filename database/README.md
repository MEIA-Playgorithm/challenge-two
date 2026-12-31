# Database

This folder holds the PostgreSQL database of the project. The `db` service of `docker-compose.yaml` builds it from the `Dockerfile`.

## Schema

`init/schema.sql` defines the 12 tables. PostgreSQL runs it once, when it creates an empty data volume. There is no migration tool. To change a table, edit the file and reset the volume:

```
docker compose down -v
docker compose up -d --build db
```

A reset also deletes the saved model versions.

Then fill the tables again with `uv run python src/prepare.py` and train with `uv run python src/train.py`, both from `backend/`.

## Tables

| Table | What it holds | Written by | Read by |
|---|---|---|---|
| `games` | One row for each regular season game. | Backend preparation | Season, prediction and decision services, Data page |
| `team_games` | The box score of one team in one game. | Backend preparation | Prediction (horizon chances), Data page |
| `player_games` | The box score of one player in one game. | Backend preparation | Season, prediction and decision services, Data page |
| `game_features` | The model inputs of each game. | Backend preparation | Training, win chance, Data page |
| `player_features` | The model inputs of each player in each game. | Backend preparation | Training, Data page |
| `schedule` | The regular season games of the league schedule, played or not. | Backend preparation | Season and prediction services, Data page |
| `teams` | The current name of each franchise. | Backend preparation | Season service, Data page |
| `injury_reports` | The last injury report of each team before each game. | Backend preparation | Season, prediction and decision services, Data page |
| `play_chances` | The chance to play of each listed player in each game. | Backend preparation | Prediction and decision services |
| `play_rows` | The inputs of these chances. | Backend preparation | Training of `player_availability` |
| `injury_audit` | The counts of the injury report files. | Backend preparation | Injury audit route |
| `model_versions` | Every trained version of each model, with its scores and evidence. At most 1 version of a model is active. | Backend training | Prediction and decision services, training routes, health check |

The backend preparation is `uv run python src/prepare.py` or `POST /preparation`. It empties each table that it writes and copies the new rows in. It never touches `model_versions`.

A version in `model_versions` is never overwritten or deleted. Only its `active` column changes.

The default password is for local development only. Port 5432 is open on every network interface, so other machines on your network can reach it unless the firewall blocks them.
