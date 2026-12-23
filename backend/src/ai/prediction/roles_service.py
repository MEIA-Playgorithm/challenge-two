"""The roles of the players of both teams of a game, placed on a chart."""

import numpy as np

from ai.prediction.game_players_service import GamePlayersService
from ai.prediction.prediction import PlayerRoles, RoleCentre, RolePlayer, RoleSummary
from ai.prediction.roles import ROLES, per_36
from ai.training.model_repository import ModelRepository

# A player with fewer predicted minutes is not on the chart.
CHART_MINUTES = 8


class RolesService:
    def __init__(self, game_players_service: GamePlayersService, model_repository: ModelRepository) -> None:
        self._game_players = game_players_service
        self._models = model_repository

    def roles(self, team_id: str, game_id: str) -> PlayerRoles:
        model = self._models.active_model("player_performance")
        opponent_id = self._game_players.opponent_id(team_id, game_id)
        players = [
            (player, own_team)
            for side, own_team in ((team_id, True), (opponent_id, False))
            for player in self._game_players.players_with(model, side, game_id).players
            if player.role and (player.predicted_minutes or 0) >= CHART_MINUTES
        ]
        if not players:
            return PlayerRoles([], [])
        # One row for each player: points, rebounds and assists for 36 minutes.
        rates = np.array(
            [
                [per_36(value, player.predicted_minutes) for value in (stats.points, stats.rebounds, stats.assists)]
                for player, _ in players
                if (stats := player.prediction) and player.predicted_minutes
            ]
        )
        spread = rates.std(axis=0)
        # A stat with the same rate for every player has a z of 0.
        z = (rates - rates.mean(axis=0)) / np.where(spread, spread, 1.0)
        x = (z[:, 0] + z[:, 2]) / np.sqrt(2)
        y = (z[:, 1] - z[:, 2]) / np.sqrt(2)

        summaries = []
        for role in ROLES:
            members = np.array([player.role == role for player, _ in players])
            if members.any():
                points, rebounds, assists = (round(float(rate), 1) for rate in rates[members].mean(axis=0))
                summaries.append(RoleSummary(role, RoleCentre(points, rebounds, assists)))
        placed = [
            RolePlayer(
                player.player_id, player.name, own_team, player.role or "", round(float(a), 2), round(float(b), 2)
            )
            for (player, own_team), a, b in zip(players, x, y, strict=True)
        ]
        return PlayerRoles(summaries, placed)
