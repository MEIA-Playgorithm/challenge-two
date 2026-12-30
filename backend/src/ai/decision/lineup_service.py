"""The stand-in for the starting-five model. It knows no player, so the plan uses 0 for everybody.

When ai/prediction has its LineupService, delete this file and import that one in main.py and plan_service.py.
"""


class LineupService:
    def coefficients(self, team_id: str, game_id: str) -> dict[str, float]:
        """Return the starting-five coefficient of each player, in points of margin. A player with none is left out."""
        del team_id, game_id
        return {}
