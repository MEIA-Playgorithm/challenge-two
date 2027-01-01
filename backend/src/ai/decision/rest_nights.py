"""The nights when the key players rest: the dataclasses, every allowed choice of nights and its score.

A choice gives 1 night to each player who must rest. There are few choices, so the app scores all of them and the best one
is exact. See docs/NEXT_GAMES.md.
"""

from dataclasses import dataclass, field
from datetime import date
from itertools import product
from typing import Annotated

from pydantic import Field

from ai.decision.planning import Lock
from ai.decision.priorities import ProfileName, Weights
from ai.prediction.expected_wins import exact_distribution

# The players of the table: the ones with the most predicted minutes.
KEY_PLAYERS = 6
# The most players who rest on the same night, and the most players who need a night.
MOST_ON_A_NIGHT = 2
MOST_RESTING = 4

# The players who rest on a night.
Resting = frozenset[str]
NOBODY: Resting = frozenset()


@dataclass(frozen=True)
class RestRequest:
    """resting holds the players who need 1 night each. The locks apply to the first game only."""

    games: Annotated[int, Field(ge=1, le=5)]
    target: Annotated[int, Field(ge=1)]
    resting: Annotated[tuple[str, ...], Field(max_length=MOST_RESTING)] = ()
    locks: dict[str, Lock] = field(default_factory=dict)
    profile: ProfileName | Weights = "balanced"
    max_rotation: Annotated[int, Field(ge=5, le=12)] = 10


@dataclass(frozen=True)
class RestGame:
    """win_chance is the win chance when nobody rests."""

    game_id: str
    date: date
    opponent_id: str
    home: bool
    back_to_back: bool
    win_chance: float


@dataclass(frozen=True)
class RestPlayer:
    """costs holds the win chance that the team loses in each game without him, or None when he cannot rest."""

    player_id: str
    name: str
    predicted_minutes: float
    costs: tuple[float | None, ...]
    cheapest: int | None


@dataclass(frozen=True)
class RestChoice:
    """nights holds the ID of the game that each player misses."""

    name: str
    nights: dict[str, str]
    win_chances: tuple[float, ...]
    expected_wins: float
    target_probability: float


@dataclass(frozen=True)
class RestPlan:
    """choices holds the best nights, the usual habit (the second game of a back-to-back) and the worst nights."""

    games: tuple[RestGame, ...]
    players: tuple[RestPlayer, ...]
    target: int
    most_on_a_night: int
    nobody: RestChoice
    choices: tuple[RestChoice, ...]
    # The number of allowed choices that the app compared.
    compared: int


def allowed_nights(players: int, games: int) -> list[tuple[int, ...]]:
    """Return every choice of 1 game for each player with at most MOST_ON_A_NIGHT players in the same game."""
    return [
        nights
        for nights in product(range(games), repeat=players)
        if all(nights.count(game) <= MOST_ON_A_NIGHT for game in nights)
    ]


def resting_on(players: tuple[str, ...], nights: tuple[int, ...], game: int) -> Resting:
    return frozenset(player for player, night in zip(players, nights, strict=True) if night == game)


def rest_choice(
    name: str,
    players: tuple[str, ...],
    nights: tuple[int, ...],
    chances: list[dict[Resting, float | None]],
    game_ids: list[str],
    target: int,
) -> RestChoice | None:
    """Score a choice of nights, or return None when a night has no plan. The games count as independent."""
    wins = []
    for game, by_resting in enumerate(chances):
        chance = by_resting[resting_on(players, nights, game)]
        if chance is None:
            return None
        wins.append(chance)
    return RestChoice(
        name=name,
        nights={player: game_ids[night] for player, night in zip(players, nights, strict=True)},
        win_chances=tuple(wins),
        expected_wins=sum(wins),
        target_probability=min(1.0, sum(exact_distribution(wins)[target:])),
    )
