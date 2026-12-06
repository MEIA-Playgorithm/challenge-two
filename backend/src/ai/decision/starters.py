# Starting five: 2 guards, 2 forwards and 1 center.
STARTER_SLOTS = {"G": 2, "F": 2, "C": 1}


def lock_problem(ordered: list[tuple[str, str]], locks: dict[str, str], min_players: int) -> str | None:
    """Return a message when the locks make a plan impossible, or None.

    "ordered" lists (player ID, position) pairs. A slot with no player at its position takes another position.
    """
    starters = [player_id for player_id, _ in ordered if locks.get(player_id) == "starter"]
    if len(starters) > sum(STARTER_SLOTS.values()):
        return f"Too many starters locked: {len(starters)}. The starting five has {sum(STARTER_SLOTS.values())}."
    available = sum(1 for player_id, _ in ordered if locks.get(player_id) != "out")
    if available < min_players:
        return f"Only {available} players are available. The rotation needs at least {min_players}."
    return None


def choose_starters(ordered: list[tuple[str, str]], locks: dict[str, str]) -> set[str]:
    """Return the IDs of the starters, by a greedy fill.

    "ordered" lists (player ID, position) pairs, best first. The locked starters come first (one at a free slot of another position when his own is full), then the best
    players for the free slots of each position. A slot with no free player at its position takes the best
    remaining player of any position. Players who are out never start.
    """
    slots_left = dict(STARTER_SLOTS)
    starters: set[str] = set()
    locked = [(player_id, position) for player_id, position in ordered if locks.get(player_id) == "starter"]
    for player_id, position in locked:
        if slots_left[position] > 0:
            starters.add(player_id)
            slots_left[position] -= 1
    # A locked starter with no free slot at his position takes a free slot of another position now,
    # before the free players fill the slots.
    for player_id, _ in locked:
        free = next((position for position, count in slots_left.items() if count > 0), None)
        if player_id not in starters and free is not None:
            starters.add(player_id)
            slots_left[free] -= 1
    for player_id, position in ordered:
        if player_id not in starters and locks.get(player_id) != "out" and slots_left[position] > 0:
            starters.add(player_id)
            slots_left[position] -= 1
    remaining = [player_id for player_id, _ in ordered if player_id not in starters and locks.get(player_id) != "out"]
    starters.update(remaining[: sum(slots_left.values())])
    return starters
