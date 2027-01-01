"""Simple rules that compare the 2 teams of a game. Each reason asks for a need with a judgment from 2 to 5.

The judgments become the pairs, and the pairs become the weights of the plan named "matchup".
"""

from ai.decision.game_read import GameReason
from ai.decision.priorities import STATS, Pair, Stat
from ai.prediction.prediction import GamePlayer, StatLine

TEAM_MINUTES = 240
# The stat that the team loses most to injuries is a need when it is this much above the mean loss.
LOSS_GAP = 0.03
UNDERDOG = 0.4


def judgment(value: float, most: int = 5) -> int:
    return round(min(most, max(2, value)))


def team_line(players: list[GamePlayer]) -> StatLine:
    """Return the expected stats of the players who play, scaled to 240 minutes."""
    playing = [(p.prediction, p.predicted_minutes) for p in players if p.availability and p.prediction]
    minutes = sum(predicted or 0.0 for _, predicted in playing)
    scale = TEAM_MINUTES / minutes if minutes else 0.0
    return StatLine(
        points=round(scale * sum(prediction.points for prediction, _ in playing), 1),
        rebounds=round(scale * sum(prediction.rebounds for prediction, _ in playing), 1),
        assists=round(scale * sum(prediction.assists for prediction, _ in playing), 1),
    )


def loss_reason(ours: list[GamePlayer]) -> GameReason | None:
    """Return a need for the stat that the team loses most to injuries."""
    predicted = [(p, p.prediction) for p in ours if p.prediction]
    lost: dict[Stat, float] = {}
    for stat in STATS:
        total = sum(getattr(prediction, stat) for _, prediction in predicted)
        missing = sum(getattr(prediction, stat) for player, prediction in predicted if not player.availability)
        lost[stat] = missing / total if total else 0.0
    worst = max(STATS, key=lambda stat: lost[stat])
    gap = lost[worst] - sum(lost.values()) / len(STATS)
    if gap <= LOSS_GAP:
        return None
    missing_players = sorted(
        ((getattr(prediction, worst), player.name) for player, prediction in predicted if not player.availability),
        reverse=True,
    )
    names = " and ".join(name for _, name in missing_players[:2])
    return GameReason(
        need=worst,
        title=f"We lose {lost[worst]:.0%} of our {worst}",
        detail=f"{names} will not play. The plan looks for {worst} from the others.",
        judgment=judgment(2 + gap * 30),
    )


def matchup_reasons(ours: list[GamePlayer], theirs: list[GamePlayer]) -> list[GameReason]:
    """Return the needs from their rebounds and passing against ours."""
    us = team_line(ours)
    them = team_line(theirs)
    our_centres = sum(1 for p in ours if p.position == "C" and p.availability)
    their_centres = sum(1 for p in theirs if p.position == "C" and p.availability)
    reasons = []
    if us.rebounds and (
        them.rebounds > us.rebounds * 1.03 or (their_centres > our_centres and them.rebounds >= us.rebounds)
    ):
        reasons.append(
            GameReason(
                need="rebounds",
                title="They are stronger on the boards",
                detail=(
                    f"Expect about {them.rebounds:.0f} rebounds for them and {us.rebounds:.0f} for us. Centres who can play: "
                    f"{their_centres} for them, {our_centres} for us."
                ),
                judgment=judgment(2 + (them.rebounds / us.rebounds - 1) * 25),
            )
        )
    if us.assists and them.assists > us.assists * 1.05:
        reasons.append(
            GameReason(
                need="assists",
                title="They pass better",
                detail=f"Expect about {them.assists:.0f} assists for them and {us.assists:.0f} for us.",
                judgment=judgment(2 + (them.assists / us.assists - 1) * 20, most=4),
            )
        )
    return reasons


def star_reason(theirs: list[GamePlayer]) -> GameReason | None:
    """Return a need for points when their player with the most predicted production does not play."""
    rated = [p for p in theirs if p.value_per_minute is not None and p.predicted_minutes]
    if not rated:
        return None
    star = max(rated, key=lambda p: (p.value_per_minute or 0.0) * (p.predicted_minutes or 0.0))
    if star.availability:
        return None
    return GameReason(
        need="points",
        title="Their best player is out",
        detail=f"{star.name} will not play. The plan looks for more scoring.",
        judgment=3,
    )


def underdog_reason(win_probability: float) -> GameReason | None:
    if win_probability >= UNDERDOG:
        return None
    return GameReason(
        need="points",
        title="They are the favourites",
        detail=f"We win a game like this about {10 * win_probability:.0f} times in 10. The plan looks for more scoring.",
        judgment=2,
    )


def game_reasons(ours: list[GamePlayer], theirs: list[GamePlayer], win_probability: float) -> list[GameReason]:
    reasons = [
        loss_reason(ours),
        *matchup_reasons(ours, theirs),
        star_reason(theirs),
        underdog_reason(win_probability),
    ]
    return [reason for reason in reasons if reason]


def reason_pairs(reasons: list[GameReason]) -> list[Pair]:
    """Multiply the judgments of each stat, and compare the stats 2 by 2, inside 1/9 to 9."""
    factors: dict[Stat, float] = dict.fromkeys(STATS, 1.0)
    for reason in reasons:
        factors[reason.need] *= reason.judgment
    comparisons: list[tuple[Stat, Stat]] = [("points", "rebounds"), ("points", "assists"), ("rebounds", "assists")]
    return [Pair(a, b, min(9.0, max(1 / 9, factors[a] / factors[b]))) for a, b in comparisons]
