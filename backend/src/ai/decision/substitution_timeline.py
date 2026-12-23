"""Spread the minutes of the plan over the blocks of the game. It gives the blocks of each player in each quarter."""

# The lineup of a block: the indexes of its players.
Lineup = tuple[int, ...]


def build_timeline(
    minutes: list[int], starters: list[bool], blocks: int, block_minutes: int, lineup_size: int, max_run: int
) -> list[Lineup] | None:
    """Return the lineup of each block, or None when no timeline fits.

    Rules: the starters play block 0. Each player gets exactly minutes / block_minutes blocks. Each block takes the
    players with the most blocks left. A soft rule: a player who played max_run blocks in a row rests, unless he must
    play. If the soft rule leaves no valid timeline, the plain rule is used.
    """
    return _greedy_timeline(minutes, starters, blocks, block_minutes, lineup_size, max_run) or _greedy_timeline(
        minutes, starters, blocks, block_minutes, lineup_size, None
    )


def _greedy_timeline(
    minutes: list[int], starters: list[bool], blocks: int, block_minutes: int, lineup_size: int, max_run: int | None
) -> list[Lineup] | None:
    count = len(minutes)
    left = [value // block_minutes for value in minutes]
    run = [0] * count
    last_played = [-1] * count
    timeline = []
    for block in range(blocks):
        blocks_left = blocks - block

        def tired(i: int, blocks_left: int = blocks_left) -> int:
            return int(max_run is not None and run[i] >= max_run and left[i] < blocks_left)

        order = sorted(range(count), key=lambda i: (tired(i), -left[i], last_played[i], i))
        chosen = [i for i in order if starters[i]] if block == 0 else order[:lineup_size]
        if len(chosen) != lineup_size or any(left[i] <= 0 for i in chosen):
            return None
        for i in range(count):
            plays = i in chosen
            run[i] = run[i] + 1 if plays else 0
            if plays:
                left[i] -= 1
                last_played[i] = block
        timeline.append(tuple(sorted(chosen)))
    return timeline if all(value == 0 for value in left) else None
