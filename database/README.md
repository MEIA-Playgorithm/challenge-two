# Database

This folder holds the PostgreSQL database of the project. The `db` service of `docker-compose.yaml` builds it from the `Dockerfile`.

## Schema

`init/schema.sql` defines the 6 tables. PostgreSQL runs it once, when it creates an empty data volume. There is no migration tool. To change a table, edit the file and reset the volume:

```
docker compose down -v
docker compose up -d --build db
```

Then fill the tables again with `python src/prepare.py` from `backend/`.

## Tables

| Table | What it holds | Written by | Read by |
|---|---|---|---|
| `games` | One row for each regular season game. | Backend preparation | Season, prediction and decision services, Data page |
| `team_games` | The box score of one team in one game. | Backend preparation | Prediction (horizon chances), Data page |
| `player_games` | The box score of one player in one game. | Backend preparation | Season, prediction and decision services, Data page |
| `game_features` | The model inputs of each game. | Backend preparation | Training, win chance, Data page |
| `player_features` | The model inputs of each player in each game. | Backend preparation | Training, Data page |
| `availability_features` | The model inputs for the chance that a listed player plays. | Backend preparation | Training, Data page |

The backend preparation is `python src/prepare.py` or `POST /preparation`. It empties each table and copies the new rows in.

The default password is for local development only. Port 5432 is open on every network interface, so other machines on your network can reach it unless the firewall blocks them.
