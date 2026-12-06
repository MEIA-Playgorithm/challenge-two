"""The SQL queries that more than one place uses, or that are long. Each query is one constant.

The tables are defined in database/init/schema.sql. A %s is a parameter: the comment of each query lists them.
"""

# Parameters: season, team, team.
TEAM_SEASON_GAMES = """
    SELECT * FROM games
    WHERE season_start = %s AND (home_team_id = %s OR away_team_id = %s)
    ORDER BY game_date, game_id
"""

# Parameters: season, team, team.
TEAM_SEASON_GAME_IDS = """
    SELECT game_id FROM games
    WHERE season_start = %s AND (home_team_id = %s OR away_team_id = %s)
"""

# Parameters: season.
SEASON_GAME_IDS = """
    SELECT game_id, home_team_id, away_team_id FROM games
    WHERE season_start = %s
    ORDER BY game_date, game_id
"""

# Parameters: season, game, team, team.
TEAM_GAME = """
    SELECT * FROM games
    WHERE season_start = %s AND game_id = %s AND (home_team_id = %s OR away_team_id = %s)
"""

# Parameters: day, team, team.
TEAM_GAMES_ON_DAY = """
    SELECT game_id FROM games
    WHERE game_date = %s AND (home_team_id = %s OR away_team_id = %s)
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

# Parameters: first season, day.
GAMES_BEFORE_DAY = """
    SELECT * FROM games
    WHERE season_start >= %s AND game_date < %s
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

# Parameters: game, team.
GAME_TEAM_PLAYER_IDS = """
    SELECT player_id FROM player_games
    WHERE game_id = %s AND team_id = %s
"""

# The games of the players before a day, oldest first. Parameters: player ids, day.
PLAYERS_EARLIER_GAMES = """
    SELECT p.*, g.game_date, g.season_start FROM player_games p
    JOIN games g ON g.game_id = p.game_id
    WHERE p.player_id = ANY(%s) AND g.game_date < %s
    ORDER BY g.game_date, g.game_id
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
