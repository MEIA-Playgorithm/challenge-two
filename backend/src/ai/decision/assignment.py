from ai.decision.planning import Assignment, StarterCandidate
from ai.decision.starters import STARTER_SLOTS, choose_starters
from ai.decisions_client import DecisionsClient


class NoStartingFiveError(Exception):
    """The solver found no starting five. The message tells the coach why."""


SLOTS = [position for position, count in STARTER_SLOTS.items() for _ in range(count)]


def slot_fit(position: str, slot: str, off_position_fit: float) -> float:
    """Return 1 for a player in a slot of his own position, and off_position_fit for any other slot."""
    return 1.0 if position == slot else off_position_fit


def can_start(candidate: StarterCandidate, lock: str | None, availability_threshold: float) -> bool:
    """Return True when the player may take a starting slot."""
    if lock == "out":
        return False
    return lock == "starter" or candidate.availability >= availability_threshold


def build_assignment(players: list[StarterCandidate], locks: dict[str, str], off_position_fit: float) -> dict:
    """Return the 0/1 linear program of the starting five. players are the players who may start.

    The variable start_p_s is 1 when player p takes slot s. Each slot takes exactly 1 player and each player takes
    at most 1 slot. A locked starter takes exactly 1 slot. The goal is the sum of closeness * fit.
    """
    names = {(p, s): f"start_{p}_{s}" for p in range(len(players)) for s in range(len(SLOTS))}
    constraints = []
    for s in range(len(SLOTS)):
        constraints.append({"terms": {names[p, s]: 1 for p in range(len(players))}, "lower": 1, "upper": 1})
    for p, player in enumerate(players):
        terms = {names[p, s]: 1 for s in range(len(SLOTS))}
        if locks.get(player.player_id) == "starter":
            constraints.append({"terms": terms, "lower": 1, "upper": 1})
        else:
            constraints.append({"terms": terms, "upper": 1})
    return {
        "variables": list(names.values()),
        "maximize": {
            names[p, s]: player.closeness * slot_fit(player.position, slot, off_position_fit)
            for p, player in enumerate(players)
            for s, slot in enumerate(SLOTS)
        },
        "constraints": constraints,
    }


def read_assignment(players: list[StarterCandidate], values: dict[str, int], off_position_fit: float) -> Assignment:
    """Return the slot of each starter, and the objective, from the values of the variables start_p_s."""
    slots: dict[str, str] = {}
    objective = 0.0
    for name, value in values.items():
        if value > 0.5:
            _, p, s = name.split("_")
            player, slot = players[int(p)], SLOTS[int(s)]
            slots[player.player_id] = slot
            objective += player.closeness * slot_fit(player.position, slot, off_position_fit)
    return Assignment(slots, objective)


def assign_starters(
    decisions: DecisionsClient,
    candidates: list[StarterCandidate],
    locks: dict[str, str],
    off_position_fit: float,
    availability_threshold: float,
) -> Assignment:
    """Pick the starting five as a 0/1 assignment problem. Raise NoStartingFiveError when no five fits.

    A player who is out, or who is below the availability threshold and not locked as a starter, takes no slot.
    """
    players = [c for c in candidates if can_start(c, locks.get(c.player_id), availability_threshold)]
    message = (
        f"No starting five fits. Only {len(players)} players can start. "
        f"A player below availability {availability_threshold} cannot start unless he is locked as a starter."
    )
    # Fewer players than slots have no solution. The service gets no empty problem.
    if len(players) < len(SLOTS):
        raise NoStartingFiveError(message)
    answer = decisions.linear_program(**build_assignment(players, locks, off_position_fit))
    if answer["status"] != "optimal":
        raise NoStartingFiveError(message)
    return read_assignment(players, answer["values"], off_position_fit)


def greedy_objective(starters: set[str], candidates: list[StarterCandidate], off_position_fit: float) -> float:
    """Return the objective of a set of 5 starters, with each starter in his best slot.

    In each position the best players take the slots of that position. The others fill the free slots off position.
    """
    chosen = sorted((c for c in candidates if c.player_id in starters), key=lambda c: c.closeness, reverse=True)
    slots_left = dict(STARTER_SLOTS)
    total = 0.0
    off_position = []
    for candidate in chosen:
        if slots_left.get(candidate.position, 0) > 0:
            slots_left[candidate.position] -= 1
            total += candidate.closeness
        else:
            off_position.append(candidate)
    return total + off_position_fit * sum(c.closeness for c in off_position)


def greedy_starters_objective(
    candidates: list[StarterCandidate],
    locks: dict[str, str],
    off_position_fit: float,
    availability_threshold: float,
) -> float:
    """Return the objective of the greedy fill, as a baseline. It uses the same eligible players as the assignment."""
    eligible = [c for c in candidates if can_start(c, locks.get(c.player_id), availability_threshold)]
    ordered = [(c.player_id, c.position) for c in sorted(eligible, key=lambda c: c.closeness, reverse=True)]
    return greedy_objective(choose_starters(ordered, locks), eligible, off_position_fit)
