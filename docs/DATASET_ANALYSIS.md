# Dataset analysis: historical NBA data

This guide describes what the historical NBA (National Basketball Association) dataset holds and how good it is. The data sits in `data/csv/kaggle_eoinamoore_historical_nba`. We analysed it read-only on 2026-12-03. We looked at the raw data as it is. The analysis does not depend on the project code.

Season names use the start year. The season "2021-22" is the season that starts in October 2021. In the files, the season is digits 2 and 3 of the `gameId` column (46 to 99 mean 19xx, 00 to 45 mean 20xx). A date rule fails for the 2019-20 bubble games, so use the `gameId`.

## Summary

- **Games and team results:** The data is complete for every game. The files hold 73,507 games from 1946 to 2026-11-10. Each game has 2 team rows.
- **Player rows:** Player rows are complete from 2015, with 3 limits. Season 2021 has no team identifier in 36,339 of 36,363 rows. Player minutes add up to about 235, not 240, per team in 2015-16 to 2022-23. Starter labels exist from 2017.
- **Advanced statistics:** The extended files start in 1996-97 and are fully filled from then on.
- **Absences:** The player statistics file has a row for each player who did not play. The reasons are "Coach's Decision" or "Injury/Illness" in the comment text. Season 2021 has no comments.
- **Play-by-play:** The play-by-play file has 18,864,106 events. It covers every game from 2013-14 on. From 2019-20 you can rebuild lineups and stints from it.
- **Current season:** The data stops on 2026-11-10. The schedule lists 160 games from 2026-11-11 to 2026-12-02 that the data does not hold.
- **Best training range:** Use 2019-20 to 2025-26. All files are complete and consistent in these seasons.

## Files

The folder holds 11 files. We analysed the box score files and the play-by-play file. The `from` column gives the first season with data.

| File | Rows | Grain | From | Notes |
|---|---|---|---|---|
| `Games.csv` | 73,507 | One game | 1946 | 23 columns. Key `gameId` is unique. Last game 2026-11-10. |
| `TeamStatistics.csv` | 147,016 | One team in one game | 1946 | 59 columns. 2 rows per game, except 2 games with a third placeholder row. Column `coachId` is always empty. |
| `TeamStatisticsExtended.csv` | 80,180 | One team in one game | 1996-97 | 104 columns. Advanced team metrics. Exactly 2 rows for each of 40,090 games. |
| `PlayerStatistics.csv` | 1,677,321 | One player in one game | 1946 | 40 columns. Holds rows for players who did not play. 45 rows have no `personId`. |
| `PlayerStatisticsExtended.csv` | 844,433 | One player in one game | 1996-97 | 110 columns. Advanced player metrics. Holds no rows for players who did not play. |
| `Players.csv` | 6,820 | One player | Not applicable | 20 columns. Height, weight, draft data and position flags. |
| `TeamHistories.csv` | 140 | One team name or city period | Not applicable | 7 columns. 97 team identifiers. |
| `LeagueSchedule24_25.csv` | 1,408 | One scheduled game | 2024-25 | 15 columns. |
| `LeagueSchedule25_26.csv` | 1,399 | One scheduled game | 2025-26 | 17 columns. |
| `LeagueSchedule26_27.csv` | 1,274 | One scheduled game | 2026-27 | 17 columns. |
| `PlayByPlay.csv` | 18,864,106 | One game event | 1996-97 | 89 columns. Last event in 2026-11. See [Play-by-play](#play-by-play). |

Column groups:

- **Games:** identifiers and teams, date, result, game type and label, venue, attendance and officials.
- **Team statistics:** identifiers, scores, box score counts, points by quarter and overtime, bench points, fast break points, biggest lead, season wins and losses, and timeouts remaining.
- **Player statistics:** identity, game, team, box score counts, plus-minus, the `comment` column and the `startingPosition` column.
- **Extended files:** the same identifiers as the basic files, plus ratings, pace, possessions, usage, shooting and rebound percentages, and shares of the team total.

The `numMinutes` column of the player statistics holds some minutes as text in the form "29:42". This happens in 2,097 rows (2,096 in the extended file). Convert the text to decimal minutes.

## Seasons and coverage

The game type is the first digit of the `gameId`:

| Digit | Game type | Games |
|---|---|---|
| 1 | Preseason | 1,940 |
| 2 | Regular season or NBA Cup group game | 66,994 |
| 3 | All-Star | 7 |
| 4 | Playoffs | 4,526 |
| 5 | Play-in | 37 |
| 6 | NBA Cup final or knockout | 3 |

The `gameType` labels are not consistent:

- The 66 NBA Cup group games of 2023 carry the label "NBA Emirates Cup". The 2025 final carries "Emirates NBA Cup". The 2023 final carries "NBA Cup".
- The 2024 NBA Cup final (`gameId` 62400001) carries the label "Regular Season".
- Because of this, the 2023 count of "Regular Season" games is 1,164, not 1,230.
- The player statistics hold 3,511 rows labelled "Pre Season" next to the label "Preseason".

Games per season, from `Games.csv`:

| Season | Regular season | Playoffs | Preseason | Play-in | All-Star |
|---|---|---|---|---|---|
| 2015-16 | 1,230 | 86 | 100 | 0 | 0 |
| 2016-17 | 1,230 | 79 | 96 | 0 | 0 |
| 2017-18 | 1,230 | 82 | 70 | 0 | 0 |
| 2018-19 | 1,230 | 82 | 66 | 0 | 0 |
| 2019-20 | 1,059 | 83 | 98 | 1 | 0 |
| 2020-21 | 1,080 | 85 | 49 | 6 | 0 |
| 2021-22 | 1,230 | 87 | 66 | 6 | 0 |
| 2022-23 | 1,230 | 84 | 65 | 6 | 0 |
| 2023-24 | 1,164 | 82 | 64 | 6 | 0 |
| 2024-25 | 1,227 | 84 | 69 | 6 | 0 |
| 2025-26 | 1,230 | 85 | 71 | 6 | 7 |
| 2026-27 | 160 so far | 0 | 67 | 0 | 0 |

Total games per season from 1997 to 2025 range from 791 (1998, lockout) to 1,432.

Teams played 82 regular season games in 2015-16 to 2018-19, 2021-22, 2022-23 and 2025-26. They played 64 to 75 in 2019-20 (bubble) and 72 in 2020-21. They played 76 to 78 in 2023-24 (in that season, the NBA Cup group games carry another label) and 81 to 83 in 2024-25.

Coverage of the files:

- **Team statistics:** No game is missing.
- **Extended team statistics:** They cover 1996-97 onward. One game in 2023 and one game in 2024 are missing in that range. The 33,417 games before 1996 have no extended rows.
- **Player statistics:** They cover 73,699 `gameId` values. 194 of them are not in `Games.csv`: 3,511 "Pre Season" rows and 1,395 rows from the 2025 All-Star game (`gameId` 32400031). Two games have no player rows: 22400627 (2025-03-19) and 22400988 (2025-04-01).
- **Extended player statistics:** 33,447 player statistics `gameId` values have no extended rows. Most are before 1996-97. From 2000, 39 games are missing: 25 in 2005, 12 in 2006, 1 in 2023 and 1 in 2024.

When each statistic starts:

| Statistic | First season | Note |
|---|---|---|
| Team minutes | 1946 | 0 minutes in 8,998 team rows, all from 1946 to 1963. |
| Field goals attempted | 1946 or 1947 | In 34,372 team rows, field goals made exceed field goals attempted. All are from 1946 to 1982. |
| Free throws attempted | 1946 | In 5,099 team rows, free throws made exceed attempts. All are from 1946 to 1963. |
| Offensive and defensive rebounds | 1973 | Same in team and player files. |
| Steals and blocks | 1973 | Same in team and player files. |
| Turnovers | 1977 | Same in team and player files. |
| Three-point attempts | 1979 | 0% of rows in 1979, 1% in 1980, 91% in 1985. |
| Plus-minus | 1996 for players, 1946 for teams | |
| Points by quarter | 1946 | The third quarter is 92% blank in the 1940s. |
| Overtime points | 1948 | A blank value means no overtime. |
| Playoff seed | 1970 | About 94% blank from 1970 to 2010. |
| Starting position | 1996 | See [Positions and starters](#positions-and-starters). |
| Comment | 1996 | See [Absences](#absences). |
| Advanced metrics | 1996 | 0% blank from 1996 in every advanced column we checked. |
| Coach identifier | Never | 100% empty in every decade. |

Share of blank values in the player statistics, by decade:

| Decade | Minutes | Starting position | Comment | Plus-minus |
|---|---|---|---|---|
| 1940 | 0.000 | 1.000 | 1.000 | 0 |
| 1960 | 0.000 | 1.000 | 1.000 | 0 |
| 1990 | 0.066 | 0.682 | 0.934 | 0 |
| 2000 | 0.151 | 0.321 | 0.856 | 0.002 |
| 2010 | 0.172 | 0.415 | 0.846 | 0.006 |
| 2020 | 0.194 | 0.705 | 0.850 | 0 |

In the 2010 decade, 0.5% of rows have blank shooting, rebound, steal, block, turnover and foul counts. Blank minutes mostly mark players who did not play (see [Absences](#absences)).

Share of blank values in the team statistics, by decade:

| Decade | Minutes | Third quarter points | First overtime points | Seed | Plus-minus | Bench points, biggest lead, timeouts | Coach identifier |
|---|---|---|---|---|---|---|---|
| 1940 | 0.000 | 0.917 | 0.973 | 1.000 | 0.000 | 0.000 | 1.000 |
| 1970 | 0.000 | 0.000 | 0.953 | 0.945 | 0.000 | 0.000 | 1.000 |
| 2000 | 0.000 | 0.088 | 0.943 | 0.940 | 0.001 | 0.088 | 1.000 |
| 2010 | 0.000 | 0.066 | 0.943 | 0.939 | 0.001 | 0.066 | 1.000 |
| 2020 | 0.001 | 0.188 | 0.959 | 0.945 | 0.002 | 0.187 | 1.000 |

## Keys and links between files

- **Games:** `gameId` is unique (73,507 values).
- **Team statistics and games:** Both files hold the same 73,507 `gameId` values. Home rows match the home team of the game. Away rows match the away team. The team score equals the game score in all real rows.
- **Placeholder rows:** Games 22500651 (2026-03-18) and 22500652 (2026-03-31) each have a third team row. It has `teamId` 0, blank names, zero scores and the date 2026-01-25. It has `home` set to 1, so each of the 2 games has 2 home rows.
- **Player rows without a player:** 45 player rows have no `personId`. They are team total rows with 240 minutes (for example `gameId` 10700002, from 1951).
- **Player identifiers:** 149 `personId` values (189 rows) are not in `Players.csv`. 569 players in `Players.csv` never appear in the player statistics.
- **Player team side:** Of 1,566,650 rows with a team identifier, 1,566,641 match the home or away side of the game. In 9 rows (1950 to 1982) the home flag disagrees with the identifiers.
- **Blank team identifier:** 109,299 rows have a blank `playerteamId` but still hold a team name and city. 3,513 rows have a blank home flag. All 3,513 also have a blank `playerteamId`.
- **Players per team in a game:** Over all seasons the minimum is 6, the median is 12 and the maximum is 24. From 2015, the median is 13 in every season. The 2026 regular season has a median of 14 and a maximum of 18. The 2026 preseason has a median of 21 and a maximum of 24.
- **Team identifiers:** All 30 NBA team identifiers (1610612737 to 1610612766) appear in the team statistics. Teams keep their identifier when they move or change name. For example, 1610612766 is the Charlotte Bobcats in 879 rows and the Charlotte Hornets in 2,211 rows.
- **Team history file:** It holds the 30 NBA identifiers and 67 other identifiers (9001 to 9067) of other leagues. The identifiers 15016, 15018, 50013, 50014, 50015, 0 (placeholder) and the All-Star identifiers 1610616859 to 1610616865 appear in the team statistics or schedules. None of them is in `TeamHistories.csv`.
- **Schedules and games:** For 2024-25, 1,399 of 1,408 scheduled `gameId` values are in `Games.csv`. For 2025-26, all 1,399 are in the games file with the same date and team identifiers. For 2026-27, 227 of 1,274 are in the games file with the same date and team identifiers.
- **Schedule time stamps:** The 2024-25 file mixes 2 formats: "+00:00" in 1,305 rows and "Z" in 103 rows. For 1,244 of the 1,296 "+00:00" rows that are in `Games.csv`, the clock time equals the games file. The other 52 differ by 0.5 to 1 hour. The 2025-26 and 2026-27 files use time stamps without a zone.

## Data quality

Results and scores:

- 4 games have equal final scores.
- Two games from 2024-25 (22400627 and 22400988) have a final score of 0-0, 240 team minutes and no player rows. They look void or missing. We did not check other sources.
- Player points add up to the team score in 26,142 of 26,144 team games from 2015. Across all seasons, 684 team games differ, mostly before 2005.

Minutes:

- Team minutes should be 240 plus 25 for each overtime. 13 games from 2015 differ: 5 All-Star games (60 or 65 minutes), 4 preseason games from 2019 (200 minutes) and 4 games with 340 minutes (4 overtimes).
- In 2026, 18 team rows have blank minutes. 191 team rows from 2015 have overtime minutes but blank first overtime points.
- Player minutes per team game have a median of 235 in 2015-16 to 2022-23, 238 in 2023-24 and 2024-25, and 240 in 2026-27. In 2015-16 to 2022-23, 98.6% to 99.9% of played rows hold whole minutes. The 5 minute gap fits cut-off of the fraction. We did not confirm the cut-off in the raw data. From 2024-25 the minutes are decimal.
- 12 rows have negative minutes. 3,217 rows have more than 48 minutes. Of the 3,177 of them that have a `personId`, 173 exceed 48 plus 5 for each overtime. The 75 rows with more than 60 minutes are all before 2019.

Shooting and rebounds:

- Field goals made exceed field goals attempted in 48,390 player rows and 34,372 team rows. All are from 1946 to 1982.
- Three-point made exceed attempts in 479 player rows (up to 1985) and 4,481 team rows (up to 1984). Free throws made exceed attempts in 493 player rows and 5,099 team rows (up to 1963).
- No such shooting errors occur from 2000.
- Total rebounds differ from offensive plus defensive rebounds in 202,507 player rows. Most are in 1982 (5,359 rows) and 2018 (1,287 rows in 45 games, all with blank totals).
- Points differ from the shot counts in 1,751 player rows (0.1%).

Gaps in the data:

- **Season 2021-22 team identifiers:** 36,339 of 36,363 player rows (1,390 games) have a blank `playerteamId`. The rows keep the team city and name. These map to one identifier for 105,763 of the 109,299 blank rows. The extended file cannot fill the gap: of 90,798 blank-team rows that have an extended row, none has a team identifier there.
- **Season 2021-22 other columns:** Only 10 rows have a starting position and only 3 rows have a comment. In the team statistics, 99.9% of the third quarter points, bench points, biggest lead and timeouts are blank. The player statistics hold 1,390 games for 2021, while the games file holds 1,389.
- **Other seasons:** The blank `playerteamId` count is 1,812 (2020) to 4,051 (2014) per season. The team statistics are 4% to 8% blank in 2015-16 to 2022-23, mostly in preseason rows. They are 0% to 0.3% blank from 2023-24.
- **Four missing regular season games:** The games file lacks 4 regular season games of 2024-25 that the schedule lists (22400532, 22400537, 22400538 and 22400617). We do not know why.

## Absences

The player statistics file has a row for each player who did not play. The `numMinutes` value is blank. The `comment` column often tells the reason. Comments are filled in 14% to 24% of rows per season from 2014-15 to 2026-27. The exception is season 2021-22, with 0%.

Comments from 2023-24 to 2026-27:

| Comment | Rows |
|---|---|
| "DNP - Coach's Decision" | 17,096 |
| "DND - Injury/Illness" | 2,678 |
| "DNP - Injury/Illness" | 359 |
| "Inactive - Injury/Illness" | 277 |
| "Inactive - Coach's Decision" | 245 |
| "NWT - Not With Team" | 104 |
| "DND - Rest" | 76 |

The extended player statistics have no rows for players who did not play. Their `comment` column has 24 filled values in 844,433 rows (16 from 2023 on).

Join on `gameId` and `personId`, 2023-24 to 2026-27:

| Rows | Count |
|---|---|
| In both files | 97,015 |
| Only in the player statistics | 23,454 |
| Only in the extended player statistics | 0 |

Of the 23,454 rows only in the player statistics, 23,261 have blank minutes. 193 have numeric minutes (140 zero, 53 above zero, maximum 40). We cannot explain these 193 rows.

Players per team game in 2023-24 to 2026-27 (8,384 team games):

- Player statistics rows: minimum 7, median 13, maximum 24 (2026-27 median 16).
- Players who played: median 10, maximum 20 (2026-27 median 12).
- In 7,152 team games, the rows exceed the players who played (mean gap 2.6).
- 18 team games have fewer than 5 players who played. 1,572 have more than 12.

The files hold no injury status from before the game. The comments describe the game after it ended.

## Rosters and trades

- From 2015-16 to 2026-27, 1,001 of 6,116 player-seasons (16.4%) have more than one team. This involves 624 players. The maximum is 4 teams in one season.
- Counts of such players by season: 2015-16 75, 2016-17 78, 2017-18 84, 2018-19 115, 2019-20 87, 2020-21 101, 2022-23 94, 2023-24 105, 2024-25 119, 2025-26 131, 2026-27 12. Season 2021-22 is not in the count because its team identifiers are blank.
- The `playerteamId` value is the team of the game, not the team of the player over the season. Use it to find trades and moves.

## Positions and starters

Position flags in `Players.csv` (6,820 players):

| Flags | Players |
|---|---|
| Guard only | 2,070 |
| Forward only | 1,926 |
| Center only | 724 |
| Guard and forward | 268 |
| Forward and center | 242 |
| Guard and center | 0 |
| No flag set (all 0) | 1,542 |
| Blank flags | 48 |

1,590 players (23%) have no usable position. The `dleagueFlag`, `nbaFlag` and `gamesPlayedFlag` columns are blank in 1,230 rows each.

The `startingPosition` column of the player statistics:

- The values over all seasons are "G" (308,275), "F" (197,657), "C" (69,057) and "PG", "PF", "SG" and "SF" (18 each).
- From 2017-18 to 2026-27, 20,906 team games have exactly 5 starters. The exceptions are 6 team games in 2018-19 with 0 starters (99.8% for that season). 2019-20 to 2026-27 are 100%. In 20,888 team games, the starters are 2 "G", 2 "F" and 1 "C". The 18 team games of 2026-27 with "PG", "PF", "SG" and "SF" labels are the rest.
- From 2014-15 to 2016-17, the column is also filled for bench players. Most team games have 8 to 10 filled values. The field is a position label there, not a starter flag. In 2015-16, 0% of team games have exactly 5 starters.
- In 2021-22, the column is blank in all but 10 rows.
- The extended file follows the same pattern: 43% to 88% filled from 2000 to 2024, and 0% in 2021.
- The starter is known only after the game. The files hold no lineup from before the game.
- The `Players.csv` flags do not define the starting slot. Among starters from 2017 labelled "G", 33,977 have only the guard flag and 2,086 have only the forward flag. Among starters labelled "C", 11,155 have only the center flag, 7,599 have forward and center, and 2,101 have only the forward flag.

## Distributions

Game results:

- The home team won 61.6% of all games (45,240 of 73,507).
- The home win rate from 2015-16 to 2025-26 is 56.5%. By season: 59.4%, 58.1%, 58.2%, 58.8%, 53.7%, 54.4%, 55.3%, 57.4%, 55.0%, 54.8% and 55.4%. The 227 games of 2026-27 give 52.9%.
- Points per team per game: 94.7 in 2000-01, 102.2 in 2015-16, 110.9 in 2018-19, 114.1 in 2022-23, 114.7 in 2025-26 and 113.7 in 2026-27. The mean from 2015-16 to 2026-27 is 110.3 with a standard deviation of 10.9.
- The absolute margin from 2015-16 to 2025-26 has a mean of 12.0, a median of 10, a 75th percentile of 16 and a maximum of 73.
- 3,846 games went to overtime over all seasons. From 2015-16 to 2025-26, 794 of 14,985 games (5.3%) did: 702 with 1 overtime, 83 with 2, and 9 with 3 or 4. The analysis takes overtime from team minutes (240 plus 25 for each overtime).
- 13 team games from 2015 have fewer than 40 points. The highest team score is 186 (an old season).

Player points and minutes, played rows from 2015-16 to 2026-27 (327,898 rows). Outliers are values beyond 1.5 times the interquartile range, per season:

| Measure | Outlier rows | Share |
|---|---|---|
| Points | 7,329 | 2.24% |
| Rebounds | 8,269 | 2.52% |
| Assists | 12,922 | 3.94% |
| Minutes | 28 | 0.01% |

- The top point totals are 83 (`gameId` 22500938, `personId` 1628389, 41.5 minutes), 73 (22300634) and 71 (22200917, `personId` 203081). 4 rows have more than 100 points (maximum 106).
- The top minutes are 64 (`gameId` 41800233) and 60 (21600711).

## The current season 2026-27

The data stops on 2026-11-10. The file dates are 2026-11-11. The analysis ran on 2026-12-03, so the data is about 3 weeks old.

- **Games in the data:** 227 games: 160 regular season and 67 preseason. The first game is 2026-10-03 and the last is 2026-11-10. The regular season has 88 games in October and 72 in November. Each game has 2 team rows and player rows. Teams played 9 to 12 games.
- **Schedule:** The schedule file lists 1,274 rows. 227 are in the games file. 1,047 are not: 160 dated 2026-11-11 to 2026-12-02 (119 with a blank label and 41 "Emirates NBA Cup") and 887 dated 2026-12-03 or later (last date 2027-04-11). The 160 games should already have been played.
- **Placeholders:** 7 NBA Cup knockout rows have `teamId` 0 (`gameId` 62600001, 22601201 to 22601204, 22601229 and 22601230). They are dated 2026-12-04 to 2026-12-11.
- **Games per team:** The schedule holds 80 regular season games per team (1,200 rows with real teams). 2024-25 and 2025-26 hold 82. The 6 knockout rows are not in the 80, so they do not explain the gap. The 30 missing games may not be scheduled yet. The files cannot confirm this.
- **Other labels:** "AWS NBA Rivals Week" (12 rows), "NBA Pioneers Classic", "NBA Manchester Game" and "NBA Paris Game" (1 each, none in the games file). "NBA Mexico City Game" (1 row) is in the games file.
- **Games still to play:** 1,040 schedule rows with known teams are not in the games file (1,047 minus 7 placeholders). 160 of them are dated before 2026-12-03. We cannot know the real number of games still to play, because the data stops on 2026-11-10.

## Play-by-play

The `PlayByPlay.csv` file logs every event of a game: shots, rebounds, fouls, turnovers, timeouts and substitutions. We analysed it separately from the box score files.

### Shape

- **Size:** 18,864,106 rows and 89 columns. Each row is one game event.
- **Key:** `gameId` with `actionNumber` is unique. There are 0 duplicates.
- **Order:** Use `actionNumber` to order events. The `orderNumber` column exists only from 2019-20 and does not increase steadily.
- **Mixed games:** Rows of different games are interleaved in the file.
- **Column groups:** time (date, period type, period, clock, wall-clock time, action and order numbers); action (type, subtype, description, location, possession, team, home score and away score); player (identifier, names, jersey); shot (x, y, area, distance, value, result); links to assists, steals, blocks, fouls drawn, rebounds and turnovers; jump ball; substitution (identifier and name of the incoming player); and meta fields.

### Coverage

- The file covers 1996-97 to 2026-11-10 and holds 39,391 games. 39,280 match the games file. 111 do not.
- From 1996-97, 35,635 of 35,637 regular season games are covered.
- From 2013-14 to 2026-27, 100% of games are covered.
- The current season has 227 games, the same as the games file.
- 34,227 games in the games file have no play-by-play. 33,378 of them are before 1996.

### Event types

The file uses 2 vocabularies of event types. Older seasons use capitalised names. From 2019-20 the names are lowercase. Main counts:

| Event | Rows |
|---|---|
| Rebound | About 4.0 million |
| Missed shot | 2.7 million |
| Made shot | 2.2 million |
| Free throw | 1.9 million |
| Foul | 1.7 million |
| Substitution | 2.24 million in total |
| Turnover | 1.1 million |
| Timeout | 0.5 million |

### Substitution formats

Substitutions come in 3 formats. The format depends on the game:

| Format | Games | Description |
|---|---|---|
| 1 | 29,711 games before 2019-20, plus 348 games of 2019-20 | One row for each substitution. The player identifier is the outgoing player. The incoming player appears only in the text, for example "SUB: Pippen FOR Kukoc". |
| 2 | 221 games from 2019-10-23 to 2020-08-20 | One row with the outgoing and the incoming player identifier. |
| 3 | 685 games of 2019-20 and all 8,414 games from 2020-21 to 2026-27 | Two rows, "out" and "in". Each has the player identifier. |

### Lineup rebuild test

We tested whether the file can rebuild who is on court. We used 50 recent 2025-26 regular season games.

- **Method:** Take the starters from the player statistics (5 per team in 50 of 50 games). Then apply the substitutions by period, clock and team. Apply the outgoing player before the incoming player, and after other events at the same clock.
- **Result:** The final score matches the games file in 50 of 50 games.
- **Minutes:** The minutes of all players are within 0.5 minute in 49 of 50 games.
- **Plus-minus:** The plus-minus of all players is exact in 42 of 50 games. 24 of 1,341 player values differ.
- **Five players:** Each team has 5 players at every event in 47 of 50 games.
- **Tracking:** 36 of 50 games have no tracking errors.
- **Stints:** The 50 games hold 3,235 stints (mean 64.7 for each game). The median stint is 6.53 minutes.

### Derived data

From 2019-20 you can derive these data:

- minutes for each stint and for each player
- lineup plus-minus for each stint
- consecutive minutes on court (a measure of fatigue)
- substitution timing for each team
- scoring runs

The file has no coach field. You can group substitution timing by team, not by coach.

### Clock

- The clock holds ISO 8601 duration text, for example "PT12M00.00S".
- A period lasts 720 seconds. An overtime lasts 300 seconds.
- 2,317 games reach overtime. 6 reach a fourth overtime.
- Wall-clock time exists only from 2019-20.
- Event order does not follow time strictly. One sample game has 4 backward steps. In one of them, a substitution is logged after the end of a period.

### Quality

- Before 2019-20, non-scoring rows can carry a score of 0-0.
- The last row gives a wrong final score in 3,413 games. The highest score of a game matches the games file in 39,241 of 39,280 games.
- 12 games have no substitution rows.
- 329 games (mostly 1996 to 1999) have unequal counts of period starts and period ends.
- The game type column is empty in all rows.

### Cost

- One full read takes about 7.4 minutes (445 seconds) and about 700 megabytes for each chunk.
- A small extract of substitutions and scores from 2019-20 on would be about 100 megabytes. This is an estimate.

## What the data supports

| Use | Verdict | Evidence and limits |
|---|---|---|
| Predict the game result (home win) | Possible | 73,507 games. Use only earlier games to prevent leakage. Do not use the 2021-22 quarter, bench, lead and timeout columns as features (99.9% blank). |
| Predict player points, rebounds and assists | Possible with limits | Player rows with minutes exist for 2015-16 to 2026-27. Limits: blank team identifiers in 2021-22 (36,339 rows), blank rebound totals in 2018-19 (1,287 rows), and minutes that add up to about 235 per team game in 2015-16 to 2022-23. |
| Predict whether a player plays the next game | Possible with limits | Rows for players who did not play exist (23,261 rows with blank minutes from 2023-24 to 2026-27). The data is from after the game. It holds no injury status from before the game. 2021-22 has no comments. |
| Group players into roles | Possible with limits | Advanced metrics are 100% filled from 1996-97. 1,590 players (23%) have no usable position flag. |
| Choose the starting 5 by position | Possible with limits | Starter labels exist from 2017-18 (5 per team game in 100% from 2019-20). Not usable for 2014-15 to 2016-17 or 2021-22. The starters are known only after the game. |
| Plan minutes for each player | Possible with limits | Minutes in 2015-16 to 2022-23 are whole numbers. Correct them by about 0.5 minute for each player, or use 2024-25 and later (decimal). |
| Plan rest over the next games | Possible with limits | The 2026-27 schedule has dates and teams for all rows. It holds 80 games per team, not 82. 7 knockout rows have no teams. Schedule time stamps differ by file. |
| Simulate the current season with the real remaining games | Possible with limits | Start at the 2026-11-10 cutoff over 1,040 schedule rows with known teams. 160 earlier games are missing. A newer data pull is needed for real results. |
| Rebuild lineups and stints | Possible from 2019-20 | Possible with limits before 2019-20. This needs name matching, which we did not test. |
| Value model for each 5-player lineup | Possible with limits | Lineup plus-minus for each stint exists from 2019-20. |
| Learn substitution patterns | Possible with limits | The data has no coach and no reason for an injury or foul trouble. |
| Fatigue from consecutive minutes | Possible with limits | Consecutive minutes on court can be derived from 2019-20. |
| Win chance during a game | Possible with limits | Scores and the clock exist for each event. The quality limits above apply. |

## What this changes in the project

- **Training range:** Train on 2019-20 to 2025-26. All files are complete and consistent in these seasons.
- **Play-by-play:** Use it for stints, fatigue and substitution patterns.
- **Player availability:** Use the rows for players who did not play. The dataset has no injury reasons from before the game.
- **Season calendar:** The real calendar works, but it stays frozen at 2026-11-10 unless we refresh the data.

## Open points

We did not verify these points:

- **Missing 2024-25 games:** The reason that the games file lacks 4 scheduled regular season games (22400532, 22400537, 22400538 and 22400617).
- **80 games per team:** Whether the 30 missing 2026-27 games are not yet scheduled.
- **Minutes gap:** Whether cut-off of the fraction causes the gap of about 5 minutes per team in 2015-16 to 2022-23.
- **Blank team identifiers:** About 3,536 of the 109,299 blank-team rows do not map by city and name. Blank-team rows were not checked against the games file.
- **Rows with minutes and no extended row:** The 193 player rows with numeric minutes and no extended row.
- **Void games:** Whether the two 0-0 games (22400627 and 22400988) are void.
- **Lineup rebuild:** We tested it only on 50 games of 2025-26. We did not test earlier seasons, and we did not test name matching for the text-only substitutions before 2019-20.
- **Extract size:** The size of the small extract (about 100 megabytes) is an estimate.
- **Extended coverage 1996 to 1999:** We did not check by `gameId` which games in this range lack extended rows.
