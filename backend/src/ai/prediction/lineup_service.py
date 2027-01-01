"""Historical starting-five coefficients for the planner, without fitting during a request."""

import pandas as pd

from ai.decision.request_cache import RequestCache
from ai.training.model_repository import ModelRepository
from db import connect
from errors import InvalidDataError
from settings import DatabaseSettings


class LineupService:
    """Use a saved version trained strictly before the requested game's season and date."""

    # Without a cache, each call reads the database.
    _cache: RequestCache[dict[str, float]] | None = None

    def __init__(
        self,
        model_repository: ModelRepository,
        database: DatabaseSettings,
        cache: RequestCache[dict[str, float]] | None = None,
    ) -> None:
        self._models = model_repository
        self._database = database
        self._cache = cache

    def coefficients(self, team_id: str, game_id: str) -> dict[str, float]:
        """Return string player IDs to margin-points beta; omit players outside the fitted vocabulary."""
        if self._cache is None:
            return self._read(team_id, game_id)
        # A new version can change the answer, active or not.
        versions = self._models.version_numbers("starting_fives")
        return self._cache.get((team_id, game_id, versions), lambda: self._read(team_id, game_id))

    def _read(self, team_id: str, game_id: str) -> dict[str, float]:
        day, season_start = self._game(team_id, game_id)
        eligible = []
        for model in self._models.versions("starting_fives"):
            if model.validation_season >= season_start:
                continue
            if not model.evidence or "lineups" not in model.evidence[0]:
                continue
            evidence = model.evidence[0]["lineups"]
            if evidence["training_last_season"] >= season_start:
                continue
            if pd.Timestamp(evidence["training_last_day"]) >= day:
                continue
            if "planner_coefficients" not in evidence and any(
                feature.startswith("five:") for feature in model.model["features"]
            ):
                continue
            eligible.append(model)
        if not eligible:
            return {}
        model = max(eligible, key=lambda version: (version.validation_season, version.version))
        evidence = model.evidence[0]["lineups"]
        values = evidence.get("planner_coefficients")
        if values is None:
            values = {
                feature.removeprefix("player:"): value
                for feature, value in zip(model.model["features"], model.model["coefficients"][0], strict=True)
                if feature.startswith("player:")
            }
        roster = self._roster(team_id, day, model.first_season)
        return {player: float(values[player]) for player in roster if player in values}

    def _game(self, team_id: str, game_id: str) -> tuple[pd.Timestamp, int]:
        """Return the day and the season of any prepared game of the team."""
        with connect(self._database) as conn:
            game = conn.execute(
                "SELECT game_date, season_start FROM games WHERE game_id = %s AND (home_team_id = %s OR away_team_id = %s) "
                "UNION ALL SELECT game_date, season_start FROM schedule WHERE game_id = %s AND (home_team_id = %s OR away_team_id = %s) LIMIT 1",
                (game_id, team_id, team_id, game_id, team_id, team_id),
            ).fetchone()
            if game is None:
                raise InvalidDataError(f"No played or scheduled game {game_id} for team {team_id}")
            day = pd.Timestamp(game[0])
            if not isinstance(day, pd.Timestamp):
                raise InvalidDataError("game date is missing")
        return day.normalize(), int(game[1])

    def _roster(self, team_id: str, day: pd.Timestamp, first_season: int) -> list[str]:
        """Return the players whose last game before the day was for the team, without the starters of the game itself.

        Every player with a coefficient started a game since first_season, so older games cannot change the answer. Only
        the players with a game for the team are candidates, so the query does not read the games of the whole league.
        """
        before = day.to_pydatetime()
        with connect(self._database) as conn:
            players = conn.execute(
                "SELECT player_id FROM (SELECT DISTINCT ON (p.player_id) p.player_id, p.team_id "
                "FROM player_games p JOIN games g USING (game_id) "
                "WHERE p.player_id IN (SELECT own.player_id FROM player_games own JOIN games played USING (game_id) "
                "WHERE own.team_id = %s AND (played.home_team_id = %s OR played.away_team_id = %s) "
                "AND played.game_date < %s AND played.season_start >= %s) "
                "AND g.game_date < %s AND g.season_start >= %s AND p.minutes > 0 "
                "ORDER BY p.player_id, g.game_date DESC, g.game_id DESC) latest WHERE team_id = %s ORDER BY player_id",
                (team_id, team_id, team_id, before, first_season, before, first_season, team_id),
            ).fetchall()
        return [str(player[0]) for player in players]
