"""The value of a trade for 2 teams, and the quick search for swaps that help both. The rules are in docs/TRADES.md."""

from collections.abc import Iterator
from dataclasses import dataclass
from itertools import combinations
from typing import Literal

from ai.decision.planning import PlanResult
from ai.prediction.prediction import GamePlayer
from features.player_value import usual_value

# The finder trades only players with 12 recent minutes, like the real moves of scripts/study_trades.py. The value per
# minute of a player with fewer minutes says little about him in a bigger role.
MIN_MINUTES = 12
# The smallest gain that counts, in points of margin. The plan moves minutes in steps of 4. The 5 players of a team with
# the most minutes are worth 9.8 points in 48 minutes more than the next 5 (2024-25), so 1 step from a bench player to a
# regular is worth 0.16 points. Less can be a rounding of the plan.
MIN_GAIN = 0.15

Verdict = Literal["both_gain", "only_you", "no_gain", "you_lose", "no_plan"]


@dataclass(frozen=True)
class TradeSide:
    """What a trade changes for 1 team in an average game and in the games left.

    margin_change is in points. It compares the plan after the trade with the best that the team can do alone. When
    bench_instead is true, that is to leave the players it sends on the bench. The changes are None without a plan.
    value_change is the plan score after the trade minus the one before.
    """

    team_id: str
    margin_change: float | None
    games_left: int
    wins_left: float
    wins_change: float | None
    bench_instead: bool
    before: PlanResult
    after: PlanResult
    value_change: float | None


@dataclass(frozen=True)
class TradeResult:
    verdict: Verdict
    min_gain: float
    ours: TradeSide
    theirs: TradeSide


@dataclass(frozen=True)
class FoundTrade:
    send: tuple[str, ...]
    receive: tuple[str, ...]
    result: TradeResult


@dataclass(frozen=True)
class TradeSearch:
    """trades holds the swaps that help both teams, the best first.

    promising counts the swaps that pass the quick screen, and checked the ones that the planner then judged.
    """

    trades: tuple[FoundTrade, ...]
    swaps: int
    promising: int
    checked: int
    min_gain: float
    seconds: float


@dataclass(frozen=True)
class Swap:
    """A swap and its quick gains, in points of lineup value."""

    send: tuple[str, ...]
    receive: tuple[str, ...]
    our_gain: float
    their_gain: float

    @property
    def nash_product(self) -> float:
        return self.our_gain * self.their_gain


@dataclass(frozen=True)
class Offer:
    """1 or 2 players that a team can send, the players it keeps, and its best quick value with no trade."""

    group: tuple[GamePlayer, ...]
    kept: tuple[GamePlayer, ...]
    alone: float


def trade_verdict(ours: float | None, theirs: float | None) -> Verdict:
    """Return the verdict from the gains of the 2 teams, in points of margin."""
    if ours is None or theirs is None:
        return "no_plan"
    if ours <= -MIN_GAIN:
        return "you_lose"
    if ours < MIN_GAIN:
        return "no_gain"
    return "both_gain" if theirs >= MIN_GAIN else "only_you"


def can_be_traded(player: GamePlayer) -> bool:
    """Return whether the finder may trade him: a player who plays now, with 12 recent minutes."""
    return bool(player.availability and player.value_per_minute and (player.minutes or 0) >= MIN_MINUTES)


def quick_value(players: tuple[GamePlayer, ...]) -> float | None:
    """Return the value of the usual rotation: the 10 players with the most minutes, scaled to 240 minutes."""
    return usual_value(
        [
            (player.predicted_minutes, player.margin_value)
            for player in players
            if player.availability and player.margin_value is not None and player.predicted_minutes
        ]
    )


def offers(players: tuple[GamePlayer, ...], untouchable: set[str], wanted: set[str]) -> list[Offer]:
    """Return each group of 1 or 2 players that a team can send, with all the wanted ones.

    With no trade, the team plays as now or leaves the group on the bench, whichever gives more. So a trade gets no
    credit for sending away a weak player.
    """
    now = quick_value(players)
    if now is None:
        return []
    found = []
    tradable = [player for player in players if can_be_traded(player) and player.player_id not in untouchable]
    for size in (1, 2):
        for group in combinations(tradable, size):
            if wanted <= {player.player_id for player in group}:
                kept = tuple(player for player in players if player not in group)
                found.append(Offer(group, kept, max(now, now if (left := quick_value(kept)) is None else left)))
    return found


def all_swaps(
    ours: tuple[GamePlayer, ...], theirs: tuple[GamePlayer, ...], untouchable: set[str], wanted: set[str]
) -> Iterator[Swap]:
    """Give every swap with its quick gains. We keep the untouchable players, and we must get the wanted ones."""
    their_offers = offers(theirs, set(), wanted)
    for our_offer in offers(ours, untouchable, set()):
        for their_offer in their_offers:
            our_after = quick_value(our_offer.kept + their_offer.group)
            their_after = quick_value(their_offer.kept + our_offer.group)
            if our_after is not None and their_after is not None:
                yield Swap(
                    tuple(player.player_id for player in our_offer.group),
                    tuple(player.player_id for player in their_offer.group),
                    our_after - our_offer.alone,
                    their_after - their_offer.alone,
                )


def best_swaps(swaps: list[Swap], count: int) -> list[Swap]:
    """Return the swaps with the largest Nash products, at most 1 for each group of players to receive."""
    chosen: dict[tuple[str, ...], Swap] = {}
    for swap in sorted(swaps, key=lambda swap: swap.nash_product, reverse=True):
        chosen.setdefault(swap.receive, swap)
    return list(chosen.values())[:count]
