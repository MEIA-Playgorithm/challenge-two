from dataclasses import replace

from ai.decision.request_cache import RequestCache
from ai.prediction.learned_roles import LearnedRoles, RolePlace
from ai.prediction.player_description import describe_player
from ai.prediction.player_predictor import PlayerPredictor
from ai.prediction.player_reader import GameRoster, PlayerReader
from ai.prediction.prediction import GamePlayers, StatLine
from ai.prediction.roles import enough_minutes
from ai.training.model_repository import ModelRepository
from ai.training.training import ModelVersion


class GamePlayersService:
    """Describe the players of one game of the last season: their form before the game and a prediction.

    Every value uses only games on earlier days. With a cache, the players of a game are read and predicted once for each
    model version. Every page of a game asks for them. Nobody may change the list of players in an answer.
    Without learned_roles (the studies), the roles come from the fixed rules.
    """

    def __init__(
        self,
        player_reader: PlayerReader,
        player_predictor: PlayerPredictor,
        model_repository: ModelRepository,
        weights: dict[str, float],
        cache: RequestCache[GamePlayers] | None = None,
        learned_roles: LearnedRoles | None = None,
    ) -> None:
        self._reader = player_reader
        self._predictor = player_predictor
        self._models = model_repository
        self._weights = weights
        self._cache = cache
        self._learned_roles = learned_roles

    def players(self, team_id: str, game_id: str, joining: tuple[str, ...] = ()) -> GamePlayers:
        """Describe the players of the team, with the ones that the coach adds after a trade."""
        return self.players_with(self._models.active_model("player_performance"), team_id, game_id, joining)

    def players_with(
        self, model: ModelVersion, team_id: str, game_id: str, joining: tuple[str, ...] = ()
    ) -> GamePlayers:
        """Describe the players with the player performance model that the caller has read."""

        def describe() -> GamePlayers:
            return self._describe(model, self._reader.roster(team_id, game_id, joining))

        if self._cache is None:
            return describe()
        # The role of a player comes from another model, so a new version of it also needs a new answer.
        roles = self._models.active_version("player_roles") if self._learned_roles else None
        return self._cache.get((model.name, model.version, roles, team_id, game_id, joining), describe)

    def trade_players(self, model: ModelVersion, team_id: str, our_team_id: str, game_id: str) -> GamePlayers:
        """Describe the players of any team on the day of a game of our team. The game_id of the answer is that game."""
        return self._describe(model, self._reader.roster_on_day_of(team_id, our_team_id, game_id))

    def role_places(self, team_id: str, game_id: str) -> dict[str, RolePlace] | None:
        """Return the learned role of each player and his place on the map, or None when no role model is active."""
        if self._learned_roles is None:
            return None
        return self._learned_roles.places(self._reader.roster(team_id, game_id))

    def _describe(self, model: ModelVersion, roster: GameRoster) -> GamePlayers:
        forecasts = self._predictor.predict(model, roster)
        errors = StatLine(
            points=model.validation["mae_points"],
            rebounds=model.validation["mae_rebounds_total"],
            assists=model.validation["mae_assists"],
        )
        players = [
            describe_player(player_id, roster, forecasts.get(player_id), errors, self._weights)
            for player_id in roster.player_ids
        ]
        places = self._learned_roles.places(roster) if self._learned_roles else None
        if places is not None:
            players = [
                replace(
                    player,
                    role=places[player.player_id].role
                    if player.player_id in places and enough_minutes(player.predicted_minutes)
                    else None,
                )
                for player in players
            ]
        players.sort(key=lambda player: (player.minutes is None, -(player.minutes or 0.0), player.name))
        versions = {model.name: model.version}
        return GamePlayers(
            roster.game_id,
            roster.team_id,
            roster.day.date(),
            model.algorithm,
            versions,
            roster.report_time,
            players,
        )

    def opponent_id(self, team_id: str, game_id: str) -> str:
        return self._reader.opponent_id(team_id, game_id)
