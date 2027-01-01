# Data guide

Use this guide to find the right file for your analysis. All data files are CSV files in `data/csv/`, with one folder for each source. No file contains repeated rows.

To see file sizes, row counts, columns and missing values, open the notebook `notebooks/01_data_overview.ipynb`.

## Sources at a glance

| Folder | Contents | Period | Size |
| --- | --- | --- | --- |
| `kaggle_eoinamoore_historical_nba` | Games, team and player statistics for each game, play-by-play, schedules | 1946 to November 2026 | 6.7 GB |
| `kaggle_wyattowalsh_basketball` | Games, play-by-play, draft, players, teams, referees | 1946 to June 2023 | 2.2 GB |
| `kaggle_nathanlauga_nba_games` | Games, player statistics for each game, daily standings | 2003 to December 2022 | 113 MB |
| `sportsdataverse_injuries` | Official NBA injury reports | December 2018 to November 2026 | 238 MB |
| `boxscorelab` | Season summaries for players and teams, game results, standings | 2022-23 to 2026-27 | 2 MB |

"Play-by-play" means one row for each event in a game, such as a shot, a foul or a substitution.

## What the backend reads

The backend reads these files from `DATA_DIR`. `POST /preparation` cleans them and writes the tables to the database. The raw columns and the clean columns are in `backend/config.yaml`.

| File | Table | What the backend keeps |
| --- | --- | --- |
| `eoinamoore/Games.csv` | `games` | The regular season games with a score |
| `eoinamoore/TeamStatistics.csv` | `team_games` | The box score of each team in each game |
| `eoinamoore/PlayerStatistics.csv` | `player_games` | The box score of each player in each game |
| `eoinamoore/Players.csv` | none (read in memory) | Names, birth dates and position flags |
| `sportsdataverse_injuries/injury_report_<year>.csv` | `injury_reports`, `injury_audit` | The files from the first season of the features to the last season of the data view (the year is the year the season ends) |
| `eoinamoore/LeagueSchedule24_25.csv`, `eoinamoore/LeagueSchedule25_26.csv` | `schedule` | The regular season games, with the date and the start time, played or not |
| `eoinamoore/TeamHistories.csv` | `teams` | The current row of each franchise (the largest `seasonActiveTill`), with the abbreviation without spaces |

Game ids are 10 digits in `Games.csv` and the injury reports, and 8 digits in the schedules. The backend pads them to 10 digits. A game id that starts with `002` is a regular season game. The backend drops every other game.

The schedule files give the time of a game as `YYYY-MM-DD HH:MM:SS`. The 2024-25 file adds `+00:00`, but the times are US Eastern wall clock times, like `Games.csv`. The backend ignores the offset.

### Injury report cutoff rule

The NBA publishes several reports a day for each game. The table `injury_reports` keeps the report that a coach could read before the game:

1. The backend reads `report_datetime` as US Eastern local time. It keeps a report only when its time is earlier than `game_date` at 00:00:00. A report at 23:59 the day before counts. A report at 00:00 on the day of the game does not.
2. It drops the rows with no status (for example, `NOT YET SUBMITTED`), and the games that are not regular season games.
3. For each game and team, it picks the last report among the rows that are left, then keeps the rows of that report that have a player id. A player who is in an earlier report and not in the last one has no row, because the last report replaces the earlier ones.
4. It keeps one row for each game, team and player: `game_id`, `game_date`, `team_id`, `person_id`, `player_name`, `status`, `reason` and `report_time`.

In the players route, `report_time` null means that no report was read for the team. A report with `status` null for a player means that the player was not on the last report.

The table `injury_audit` has one row for each file: `season` (start year), `rows` (all rows), `player_rows` (rows with a player name), `matched_ids` (rows with a player id) and `games_with_report` (games that have a row in `injury_reports`). `GET /data/injury-audit` returns it.

## Where to find what

| You need | Start with | Other options |
| --- | --- | --- |
| The result of each game | `eoinamoore/Games.csv` | `wyattowalsh/game.csv`, `nathanlauga/games.csv` |
| Team statistics for each game | `eoinamoore/TeamStatistics.csv` | `wyattowalsh/game.csv` (both teams in one row) |
| Player statistics for each game | `eoinamoore/PlayerStatistics.csv` | `nathanlauga/games_details.csv` |
| Advanced statistics for each game | `eoinamoore/TeamStatisticsExtended.csv`, `eoinamoore/PlayerStatisticsExtended.csv` | None |
| Play-by-play | `eoinamoore/PlayByPlay.csv` (includes the x and y position of each shot) | `wyattowalsh/play_by_play.csv` |
| Points in each quarter | `wyattowalsh/line_score.csv` | None |
| Points in the paint, fast-break points, lead changes | `wyattowalsh/other_stats.csv` | None |
| Injuries and absences | `sportsdataverse_injuries/injury_report_*.csv` | `wyattowalsh/inactive_players.csv` |
| Player height, weight and position | `eoinamoore/Players.csv` | `wyattowalsh/common_player_info.csv`, `wyattowalsh/draft_combine_stats.csv` |
| Draft picks | `wyattowalsh/draft_history.csv` | `eoinamoore/Players.csv` |
| Standings during the season | `nathanlauga/ranking.csv` | `boxscorelab/*-team-standings.csv` (end of season only) |
| Upcoming games | `eoinamoore/LeagueSchedule26_27.csv` (the backend reads the files 24_25 and 25_26) | None |
| Referees for each game | `wyattowalsh/officials.csv` | `eoinamoore/Games.csv` (`officials` column) |
| Attendance and arena | `eoinamoore/Games.csv` | `wyattowalsh/game_info.csv` |

## How to join files from different sources

Most sources use the official NBA IDs for games, players and teams. You can join their files on these IDs. Each source gives the ID column a different name:

| ID | eoinamoore | wyattowalsh | nathanlauga | sportsdataverse |
| --- | --- | --- | --- | --- |
| Game | `gameId` | `game_id` | `GAME_ID` | `game_id` |
| Player | `personId` | `person_id`, `player_id`, `player1_id` and similar | `PLAYER_ID` | `person_id` |
| Team | `teamId`, `hometeamId`, `awayteamId` | `team_id`, `team_id_home`, `team_id_away` | `TEAM_ID`, `HOME_TEAM_ID` | `team_id` |

We have not yet checked that the IDs match across sources. Check them before you join files. The boxscorelab files have no IDs, only team names and abbreviations.

---

## kaggle_eoinamoore_historical_nba

Start with this source. It has the most data and runs up to the current season.
It covers the regular season, playoffs, preseason, play-in tournament, NBA Cup and All-Star games. The `gameType` column tells you which.

| File | One row is | Rows | Period |
| --- | --- | --- | --- |
| `Games.csv` | a game (result, arena, attendance, referees) | 73,507 | 1946 to 2026 |
| `TeamStatistics.csv` | a team in a game (basic statistics) | 147,016 | 1946 to 2026 |
| `TeamStatisticsExtended.csv` | a team in a game (104 columns, including advanced statistics) | 80,180 | 1996 to 2026 |
| `PlayerStatistics.csv` | a player in a game (basic statistics) | 1,677,321 | 1946 to 2026 |
| `PlayerStatisticsExtended.csv` | a player in a game (110 columns, including advanced statistics) | 844,433 | 1996 to 2026 |
| `PlayByPlay.csv` | an event in a game | 18,864,106 | 1996 to April 2026 |
| `Players.csv` | a player (birth date, height, weight, position, draft) | 6,820 | All years |
| `TeamHistories.csv` | a period in the history of a team (city and name) | 140 | All years |
| `LeagueSchedule24_25.csv`, `LeagueSchedule25_26.csv`, `LeagueSchedule26_27.csv` | a scheduled game | About 1,300 to 1,400 each | One season each |

## kaggle_wyattowalsh_basketball

This source is a historical NBA database, with one table in each file. It ends with the 2023 finals.
We merged its CSV and SQLite copies into one set of files. The [README](../README.md) explains how.

| File | One row is | Rows | Period |
| --- | --- | --- | --- |
| `game.csv` | a game, with statistics for both teams | 65,698 | 1946 to 2023 |
| `game_summary.csv` | a game (status, TV broadcaster) | 58,070 | 1946 to 2023 |
| `game_info.csv` | a game (attendance, length) | 58,013 | 1946 to 2023 |
| `line_score.csv` | a game (points in each quarter and overtime) | 58,013 | 1946 to 2023 |
| `other_stats.csv` | a game (points in the paint, second-chance points, leads) | 28,261 | Not stated |
| `play_by_play.csv` | an event in a game | 13,585,539 | 1996 to 2023 |
| `inactive_players.csv` | a player who did not play in a game | 110,184 | Not stated |
| `officials.csv` | a referee in a game | 70,941 | Not stated |
| `common_player_info.csv` | a player (personal and career details) | 4,683 | All years |
| `player.csv` | a player (name, and whether the player is still active) | 4,836 | All years |
| `draft_history.csv` | a draft pick | 8,257 | 1947 to 2023 |
| `draft_combine_stats.csv` | a player at the draft combine, the event where the league measures and tests draft prospects | 1,633 | 2000 to 2023 |
| `team.csv`, `team_details.csv` | a team (city, arena, owner, coach) | 30 | 2023 |
| `team_history.csv` | a period in the history of a team | 60 | All years |
| `team_info_common.csv` | This file is empty. It has column names only. | 0 | None |

## kaggle_nathanlauga_nba_games

This source is smaller and simpler. It covers 2003 to 2022.

| File | One row is | Rows | Period |
| --- | --- | --- | --- |
| `games.csv` | a game (points, shooting percentages, whether the home team won) | 26,651 | 2003 to 2022 |
| `games_details.csv` | a player in a game | 668,628 | 2003 to 2022 |
| `ranking.csv` | a team on a given day (wins, losses, winning percentage) | 210,342 | 2003 to 2022 |
| `players.csv` | a player on a team in a season | 7,228 | 2009 to 2019 |
| `teams.csv` | a team | 30 | Not stated |

## sportsdataverse_injuries

These files hold the official NBA injury reports, with one file for each season. The year in the file name is the year the season ends.
The NBA publishes several reports a day, so one player can appear many times for the same game.

| File | One row is | Rows | Period |
|---|---|---|---|
| `injury_report_2019.csv` to `injury_report_2027.csv` | a player in a report (status and reason) | 1,347,766 in total | December 2018 to November 2026 |

The main columns are `game_date`, `team`, `report_player_name`, `current_status` (for example, Out or Questionable), `reason`, `game_id` and `person_id`.

## boxscorelab

These files hold ready-made season summaries, with three files for each season from 2022-23 to 2026-27. The 2026-27 season is still in progress.

| File | One row is | Rows per season |
| --- | --- | --- |
| `<season>-team-game-results.csv` | a team in a game, with estimated offensive and defensive ratings | 2,460 |
| `<season>-player-season-totals.csv` | a player in a season (totals, averages, true shooting percentage, usage rate) | About 460 to 580 |
| `<season>-team-standings.csv` | a team in a season (wins, net rating, pace, strength of schedule) | 30 |

---

## Things to keep in mind

- **Overlap:** The three Kaggle sources cover many of the same games. Start with eoinamoore, which has the most data and the most recent games.
- **Older games:** Games before 1996 have fewer statistics. They have no play-by-play data, and many fields are empty.
- **Current season:** The 2026-27 files include only the games played before we downloaded the data, in mid-November 2026.
- **License:** The wyattowalsh dataset uses the CC BY-SA 4.0 license. If you use it in the report, cite the source.

## The column diff_missing

The table `game_features` has a new column, `diff_missing`. It is the recent production of the players who are `Out` or `Doubtful` on the injury report, home team minus away team. Production is points + 1.2 x rebounds + 1.5 x assists. A player counts with his last 10 games, and he needs 5 games in the season. The win model reads it. Read [the missing players](MODELS.md#the-missing-players) for the proof.

**Every member must do these steps once**, after you pull the change:

1. Add the column to your database:

   ```sql
   ALTER TABLE game_features ADD COLUMN diff_missing DOUBLE PRECISION;
   ```

   With Docker, run this command from the repository root:

   ```bash
   docker compose exec db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "ALTER TABLE game_features ADD COLUMN diff_missing DOUBLE PRECISION;"'
   ```

2. Fill the tables and train the models. Run `uv run python src/prepare.py` and then `uv run python src/train.py` from `backend/`, with the database and the ML service on. The scores of the decisions are already in the repository.

A new, empty database already has the column, from `database/init/schema.sql`. Then you only need step 2.

## The column diff_impact

The table `game_features` has a new column after `diff_missing`: `diff_impact`. It is the plus-minus of the usual squad for each game, this season and last season, home team minus away team. The win model reads it. Read [the impact of the squad](MODELS.md#the-impact-of-the-squad) for the rule and the proof.

**Every member must do these steps once**, after you pull the change:

1. Add the column to your database:

   ```bash
   docker compose exec db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "ALTER TABLE game_features ADD COLUMN diff_impact DOUBLE PRECISION;"'
   ```

2. Fill the tables and train the models. Run `uv run python src/prepare.py` and then `uv run python src/train.py` from `backend/`, with the database and the ML service on. The scores of the decisions are already in the repository.

## The value of a player and the chance to play

2 things are new since 31 December 2026:

- **The column `diff_lineup_value` of `game_features`.** It is the value of the usual rotation of the players who can play, in points of margin, home team minus away team. The win model reads it in place of `diff_plan`, `diff_missing` and `diff_impact`. Read [the proof](MODELS.md#the-value-of-a-player).
- **The table `play_chances`.** It has 1 row for each listed player of each game since 2020-21, with his chance to play. The preparation fits a classifier for each season, on the seasons before it only. So the ML service must run when you prepare the data. Read [the chance to play](AVAILABILITY.md).
- **The table `play_rows`.** It holds the 27 inputs of that classifier for each listed player of each game. `database/play_rows_2026-12-31.sql` creates it.
- **11 more columns of `player_features`.** They hold the inputs of [the 2 steps](MODELS.md#the-2-steps) of the player model. `database/player_rotation_2026-12-31.sql` adds them.

**Every member must do these steps once**, after you pull the change:

1. Change your database. Run this command from the repository root:

   ```bash
   docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < database/player_value_2026-12-31.sql
   docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < database/play_rows_2026-12-31.sql
   docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < database/player_rotation_2026-12-31.sql
   ```

2. Fill the tables and train the models. Run `uv run python src/prepare.py` and then `uv run python src/train.py` from `backend/`, with the database and the ML service on. The scores of the decisions are already in the repository.

A new, empty database already has both, from `database/init/schema.sql`. Then you only need step 2.

## The new columns of the player features

The table `player_features` has 27 new columns for the player model. Read [the player model](MODELS.md#the-player-model) for the proof.

| Columns | What they hold |
|---|---|
| `<stat>_decay<games>` | The average of all the earlier games of the player. A game loses half of its weight after 3, 6, 12 or 50 games. The 5 statistics are points, rebounds, assists, shots taken and minutes. |
| `last_minutes` | His minutes in his last game. |
| `minutes_scale` | 240 divided by the usual minutes (`minutes_decay12`) of the players of his team who can play tonight. |
| `<stat>_scaled` | `<stat>_decay12` times `minutes_scale`. |

The columns before 2019-20 have no injury reports, so there `minutes_scale` only uses the missed games. The model trains from 2019-20.

**Every member must do these steps once**, after you pull the change. The backend keeps working with the old model until step 2 ends:

1. Add the columns to your database. Run this command from the repository root:

   ```bash
   docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < database/player_features_2026-12-30.sql
   ```

2. Fill the tables and train the models. Run `uv run python src/prepare.py` and then `uv run python src/train.py` from `backend/`, with the database and the ML service on. The scores of the decisions are already in the repository.

A new, empty database already has the columns, from `database/init/schema.sql`. Then you only need step 2.

## Pending schema change: pregame Elo

Proposed pull request title: Schema: Append pregame Elo features.
Append diff_elo and elo_probability (DOUBLE PRECISION) after diff_plan in game_features.
Every existing column keeps its name, type and order. The PreparationService frame gets both columns from build_features.
The config appends the two names after existing feature groups. No margin-model feature list changes.

Elo starts at 1500, with K = 20 and home advantage 65 rating points.
At a new observed season, retain 75% of each team's deviation from 1500.
Read ratings before every game of a calendar day. Apply all accumulated changes after that day's games.
A fixture without an outcome never updates ratings. The 2019-20 Orlando bubble uses zero home advantage from July 30.
These constants follow reports/experiments_2026-12-14/win/RESULTS.md.
The original train_results script uses 65 in the bubble; this implementation follows the exact later experiment definition.

Future-fixture ratings read all earlier seasons from the configured first season, not only the two rolling-statistics seasons.
Elo depends only on observed results; missing efficiency statistics do not erase rating history.
The 4 Elo tests cover same-day and future leakage, season retention, bubble games, fixture non-updates and missing statistics.
The full backend suite passed against a fresh isolated database with the appended columns.

Keep this schema patch separate from the ML-service pull request. Notify Pedro before merging the schema pull request.
No schema pull request has been opened or merged. No existing database volume has been reset.
After merge, follow the reset, preparation and training sequence in docs/handoff/README.md.

### Report integration and completed-game filtering

Preparation now excludes zero-score placeholders and tied results before feature building. These rows are not completed NBA games. The new report families read the existing player_features, games and player_games tables; they add no further schema columns. Starting-five coverage is computed from valid, distinct starters and saved as model evidence. The lineage contract is described in PERFORMANCE_EVALUATION.md.

The pending Elo schema change must still be reviewed in its own pull request titled Schema: .... Tell Pedro before merging. After merge, both users run the reset, preparation and training sequence above. The cloud fixture verification uses a separate PostgreSQL 18.6 database and does not replace that deployment step on the Docker PostgreSQL 17 volume.
