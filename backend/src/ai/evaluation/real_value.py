"""What the minutes of a plan are worth with the real production of the players in the game.

It is a what-if: the players keep their real production per minute when their minutes change.
"""

from collections.abc import Mapping

from ai.prediction.prediction import GameBoxScore, GamePlayers
from features.usual_rotation import TEAM_MINUTES

# A few real minutes say little, so the real rate is mixed with this many minutes at the predicted rate.
PRIOR_MINUTES = 10
# The plan was made with the predicted rates, so more of these minutes favour it. These values test how much.
OTHER_PRIORS = (0, 30)


def real_rates(
    players: GamePlayers, box_score: GameBoxScore, weights: dict[str, float], prior_minutes: int = PRIOR_MINUTES
) -> dict[str, float]:
    """Return the production per minute of each player: (real production + 10 x predicted rate) / (minutes + 10).

    prior_minutes changes the 10.

    A player who did not play keeps his predicted rate. A player with no prediction gets the mean predicted rate.
    """
    predicted = {
        player.player_id: player.value_per_minute for player in players.players if player.value_per_minute is not None
    }
    mean = sum(predicted.values()) / len(predicted)
    rates = dict(predicted)
    for line in box_score.players:
        production = (
            weights["points"] * line.points
            + weights["rebounds_total"] * line.rebounds
            + weights["assists"] * line.assists
        )
        prior = prior_minutes * predicted.get(line.player_id, mean)
        if line.minutes + prior_minutes > 0:
            rates[line.player_id] = (production + prior) / (line.minutes + prior_minutes)
    return rates


def scaled(minutes: dict[str, float]) -> dict[str, float]:
    """Scale the minutes to the 240 of a game with no overtime."""
    total = sum(minutes.values())
    return {player_id: value * TEAM_MINUTES / total for player_id, value in minutes.items()} if total else {}


def minutes_value(minutes: Mapping[str, float], rates: dict[str, float]) -> float:
    return sum(value * rates[player_id] for player_id, value in minutes.items())
