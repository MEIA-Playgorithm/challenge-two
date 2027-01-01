"""The SQL queries that more than one place uses, or that are long. Each query is one constant.

The tables are defined in database/init/schema.sql. A %s is a parameter: the comment of each query lists them.
"""

# Parameters: season, team, team.
TEAM_SEASON_GAMES = """
    SELECT * FROM games
    WHERE season_start = %s AND (home_team_id = %s OR away_team_id = %s)
    ORDER BY game_date, game_id
"""

# Parameters: season.
SEASON_GAMES = """
    SELECT * FROM games
    WHERE season_start = %s
    ORDER BY game_date, game_id
"""

# Parameters: season, team, team.
TEAM_SEASON_GAME_IDS = """
    SELECT game_id FROM games
    WHERE season_start = %s AND (home_team_id = %s OR away_team_id = %s)
"""

# Parameters: season, game, team, team.
TEAM_GAME = """
    SELECT * FROM games
    WHERE season_start = %s AND game_id = %s AND (home_team_id = %s OR away_team_id = %s)
"""

# A game of the schedule, played or not. It has no score. Parameters: season, game, team, team.
SCHEDULE_TEAM_GAME = """
    SELECT game_id, game_date, season_start, home_team_id, away_team_id FROM schedule
    WHERE season_start = %s AND game_id = %s AND (home_team_id = %s OR away_team_id = %s)
"""

# Parameters: team ids.
TEAM_ABBRS = """
    SELECT team_id, abbr FROM teams
    WHERE team_id = ANY(%s)
"""

# Parameters: game ids.
SCHEDULE_TIPS = """
    SELECT game_id, tip FROM schedule
    WHERE game_id = ANY(%s)
"""

# The minutes of all the players of the team in each game. Parameters: team, game ids.
TEAM_GAME_MINUTES = """
    SELECT game_id, COALESCE(SUM(minutes), 0) AS minutes FROM player_games
    WHERE team_id = %s AND game_id = ANY(%s)
    GROUP BY game_id
"""

# The last injury report of the team before the game, one row for each player. Parameters: game, team.
GAME_TEAM_INJURIES = """
    SELECT * FROM injury_reports
    WHERE game_id = %s AND team_id = %s
"""

# The chance to play of the players of a team in a game. Parameters: game id, team.
GAME_TEAM_CHANCES = """
    SELECT * FROM play_chances
    WHERE game_id = %s AND team_id = %s
"""

# The latest injury report of the team known on a day, one row for each player. An old report says nothing about today, so
# it must be from the days before. Parameters: team, team, day, day, days.
TEAM_LATEST_INJURIES = """
    SELECT * FROM injury_reports
    WHERE team_id = %s AND game_id = (
        SELECT game_id FROM injury_reports
        WHERE team_id = %s AND game_date <= %s AND game_date >= %s::timestamp - make_interval(days => %s)
        ORDER BY game_date DESC, game_id DESC
        LIMIT 1
    )
"""

# The players whose most recent game before the day was for the team, and that game is one of the last games of the
# team before the day. After the first game of a season, only the games of that season count, so the players who left in
# the summer are not in the list. A player has a row for each game of his box score, with any minutes.
# Parameters: team, team, day, number of team games, day, team.
TEAM_RECENT_PLAYER_IDS = """
    WITH recent_games AS (
        SELECT game_id, season_start FROM games
        WHERE (home_team_id = %s OR away_team_id = %s) AND game_date < %s
        ORDER BY game_date DESC, game_id DESC
        LIMIT %s
    ), team_games AS (
        SELECT game_id FROM recent_games WHERE season_start = (SELECT max(season_start) FROM recent_games)
    )
    SELECT player_id FROM (
        SELECT DISTINCT ON (p.player_id) p.player_id, p.team_id, p.game_id FROM player_games p
        JOIN games g ON g.game_id = p.game_id
        WHERE g.game_date < %s
          AND p.player_id IN (SELECT player_id FROM player_games WHERE game_id IN (SELECT game_id FROM team_games))
        ORDER BY p.player_id, g.game_date DESC, g.game_id DESC
    ) AS last_games
    WHERE team_id = %s AND game_id IN (SELECT game_id FROM team_games)
"""

# The players of each team before its first game of a season: the names on the list of that game and on its injury report.
# features/opening_squads.py is the same rule for the feature tables. Parameters: season.
OPENING_SQUADS = """
    WITH first_games AS (
        SELECT DISTINCT ON (t.team_id) t.team_id, g.season_start, g.game_id
        FROM games g, unnest(ARRAY[g.home_team_id, g.away_team_id]) AS t(team_id)
        WHERE g.season_start = %s
        ORDER BY t.team_id, g.game_date, g.game_id
    ), named AS (
        SELECT f.team_id, f.season_start, f.game_id, p.player_id FROM first_games f
        JOIN player_games p ON p.game_id = f.game_id AND p.team_id = f.team_id
    )
    SELECT team_id, season_start, player_id FROM named
    UNION
    SELECT n.team_id, n.season_start, i.person_id FROM named n
    JOIN injury_reports i ON i.game_id = n.game_id AND i.team_id = n.team_id
    ORDER BY team_id, player_id
"""

# The days of the last games of a team in a season before a day, latest first. Parameters: team, team, season, day, games.
TEAM_RECENT_DAYS = """
    SELECT game_date FROM games
    WHERE (home_team_id = %s OR away_team_id = %s) AND season_start = %s AND game_date < %s
    ORDER BY game_date DESC, game_id DESC
    LIMIT %s
"""

# Parameters: season, game, team, team.
TEAM_GAME_FEATURES = """
    SELECT * FROM game_features
    WHERE season_start = %s AND game_id = %s AND (home_team_id = %s OR away_team_id = %s)
"""

# Parameters: season, game ids, team, team.
TEAM_FIXTURES = """
    SELECT * FROM games
    WHERE season_start = %s AND game_id = ANY(%s) AND (home_team_id = %s OR away_team_id = %s)
    ORDER BY game_date, game_id
"""

# The games of 2 teams from a day to the end of a season. Parameters: season, day, team ids, team ids.
TEAMS_GAMES_FROM_DAY = """
    SELECT * FROM games
    WHERE season_start = %s AND game_date >= %s AND (home_team_id = ANY(%s) OR away_team_id = ANY(%s))
    ORDER BY game_date, game_id
"""

# Parameters: season, day.
GAMES_OF_DAY = """
    SELECT * FROM games
    WHERE season_start = %s AND game_date = %s
    ORDER BY game_id
"""

# Parameters: first season, day.
GAMES_BEFORE_DAY = """
    SELECT * FROM games
    WHERE season_start >= %s AND game_date < %s
"""

# The box scores of the games before a day. Parameters: first season, day.
PLAYER_GAMES_BEFORE_DAY = """
    SELECT p.* FROM player_games p
    JOIN games g ON g.game_id = p.game_id
    WHERE g.season_start >= %s AND g.game_date < %s
"""

# The injury reports of these games that are known on the day. Parameters: game ids, day.
INJURIES_OF_GAMES = """
    SELECT * FROM injury_reports
    WHERE game_id = ANY(%s) AND game_date <= %s
"""

# The chances to play in these games that are known on the day. Parameters: game ids, day.
CHANCES_OF_GAMES = """
    SELECT * FROM play_chances
    WHERE game_id = ANY(%s) AND game_date <= %s
"""

# Parameters: season.
SEASON_SCHEDULE = """
    SELECT game_id, game_date, home_team_id, away_team_id FROM games
    WHERE season_start = %s
"""

# Parameters: first season.
TEAM_GAMES_FROM_SEASON = """
    SELECT t.* FROM team_games t
    JOIN games g ON g.game_id = t.game_id
    WHERE g.season_start >= %s
"""

# Parameters: game, team.
GAME_TEAM_ROWS = """
    SELECT * FROM player_games
    WHERE game_id = %s AND team_id = %s
"""

# The games of the players before a day, oldest first. Parameters: player ids, day.
PLAYERS_EARLIER_GAMES = """
    SELECT p.*, g.game_date, g.season_start FROM player_games p
    JOIN games g ON g.game_id = p.game_id
    WHERE p.player_id = ANY(%s) AND g.game_date < %s
    ORDER BY g.game_date, g.game_id
"""

# The players of teams in the season before a day. Parameters: season, day, team ids.
SEASON_PLAYERS_OF_TEAMS = """
    SELECT DISTINCT p.player_id FROM player_games p
    JOIN games g ON g.game_id = p.game_id
    WHERE g.season_start = %s AND g.game_date < %s AND p.team_id = ANY(%s) AND p.minutes > 0
"""

# The games that they played in the season before a day, of the players who played for the team in that time.
# Parameters: season, day, team, season, day.
TEAM_ROSTER_GAMES = """
    SELECT p.*, g.game_date FROM player_games p
    JOIN games g ON g.game_id = p.game_id
    WHERE g.season_start = %s AND g.game_date < %s AND p.minutes > 0
      AND p.player_id IN (
        SELECT p2.player_id FROM player_games p2
        JOIN games g2 ON g2.game_id = p2.game_id
        WHERE p2.team_id = %s AND g2.season_start = %s AND g2.game_date < %s AND p2.minutes > 0
      )
    ORDER BY g.game_date, g.game_id
"""


# The box score rows of a player in one season before the day, with the game. Parameters: player, season, day.
PLAYER_SEASON_GAMES = """
    SELECT p.game_id, p.team_id, p.minutes, p.points, p.rebounds_total, p.assists, p.starting_position,
           g.game_date, g.home_team_id, g.away_team_id, g.home_score, g.away_score
    FROM player_games p
    JOIN games g ON g.game_id = p.game_id
    WHERE p.player_id = %s AND g.season_start = %s AND g.game_date < %s
    ORDER BY g.game_date, g.game_id
"""

# The regular season games of a player before a season, only the games that he played. A row with no minutes is a
# game that he missed; a row with 0 minutes is a game that he entered for a few seconds. Parameters: player, season.
PLAYER_EARLIER_GAMES = """
    SELECT g.season_start, g.game_date, p.team_id, p.minutes, p.points, p.rebounds_total, p.assists,
           p.field_goals_made, p.field_goals_attempted, p.three_pointers_made, p.three_pointers_attempted, p.plus_minus
    FROM player_games p
    JOIN games g ON g.game_id = p.game_id
    WHERE p.player_id = %s AND g.season_start < %s AND p.minutes IS NOT NULL
    ORDER BY g.game_date, g.game_id
"""

# The injury report lines of a player in a season, with any team, up to the day (the report of the game on the day is
# known before it). Parameters: player, season, day.
PLAYER_REPORTS = """
    SELECT r.game_id, g.game_date, r.status, r.reason
    FROM injury_reports r
    JOIN games g ON g.game_id = r.game_id
    WHERE r.person_id = %s AND g.season_start = %s AND g.game_date <= %s
    ORDER BY g.game_date, r.game_id
"""
