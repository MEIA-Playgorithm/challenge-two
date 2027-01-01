"""Spread the minutes of the plan over the blocks of the game, as real coaches do.

The result gives the blocks of each player in each quarter. scripts/study_substitutions.py compares this rule with the real
lineups of a season, and docs/GAME_PLAN.md explains it.
"""

# The lineup of a block: the indexes of its players.
Lineup = tuple[int, ...]

# A player on court stays when another one needs the block only a little more.
STAY_BONUS = 0.1
HALVES = 2


def closing_lineup(blocks_of: list[int], starters: list[bool], size: int) -> Lineup:
    """Return the players with the most blocks. They finish the game. A starter wins a tie."""
    order = sorted(range(len(blocks_of)), key=lambda i: (-blocks_of[i], not starters[i], i))
    return tuple(sorted(order[:size]))


def pattern_of(pattern: tuple[float, ...], blocks: int) -> list[float]:
    """Return the starters on court in each block, for any number of blocks."""
    return [pattern[block * len(pattern) // blocks] for block in range(blocks)]


def keep_a_starter(ranked: list[int], starters: list[bool], can_wait: list[bool], size: int) -> list[int]:
    """Return the first players of the ranking. With no starter in them, the best one replaces the last who can wait."""
    chosen = ranked[:size]
    if any(starters[i] for i in chosen):
        return chosen
    resting = [i for i in ranked[size:] if starters[i]]
    waiting = [i for i in chosen if can_wait[i]]
    if not resting or not waiting:
        return chosen
    return [i for i in chosen if i != waiting[-1]] + resting[:1]


def build_timeline(
    minutes: list[int],
    starters: list[bool],
    block_minutes: int,
    lineup_size: int,
    max_run: int,
    pattern: tuple[float, ...],
) -> list[Lineup] | None:
    """Return the lineup of each block, or None when no timeline fits.

    Each player gets exactly minutes / block_minutes blocks. The starters play the first block, and the players with the
    most minutes play the last one. pattern holds the mean number of starters on court in each part of a real game. A
    block between takes the players who need it most: the share of their blocks left that belongs to this block. After
    max_run blocks in a row a player rests, unless he must play to spend his blocks. Half-time rests everybody. A starter
    stays on court while the starters have blocks left.
    """
    left = [value // block_minutes for value in minutes]
    blocks = sum(left) // lineup_size
    opening = tuple(i for i, starts in enumerate(starters) if starts)
    closing = closing_lineup(left, starters, lineup_size)
    for lineup in (opening, closing):
        for i in lineup:
            left[i] -= 1
    between = blocks - 2
    if len(opening) != lineup_size or min(left) < 0 or max(left) > between:
        return None

    on_court = pattern_of(pattern, blocks)
    usual = {True: on_court, False: [lineup_size - count for count in on_court]}
    timeline = [opening]
    run = [int(starts) for starts in starters]
    for block in range(1, blocks - 1):
        if block == blocks // HALVES:
            run = [0] * len(run)
        blocks_left = blocks - 1 - block

        def order(
            i: int, block: int = block, blocks_left: int = blocks_left, run: list[int] = run
        ) -> tuple[bool, bool, float, int]:
            shares = usual[starters[i]][block : blocks - 1]
            need = left[i] * shares[0] / (sum(shares) or 1.0)
            return left[i] < blocks_left, run[i] >= max_run, -(need + STAY_BONUS * (i in timeline[-1])), i

        ranked = sorted([i for i, blocks_of in enumerate(left) if blocks_of > 0], key=order)
        can_wait = [blocks_of < blocks_left for blocks_of in left]
        chosen = keep_a_starter(ranked, starters, can_wait, lineup_size)
        run = [run[i] + 1 if i in chosen else 0 for i in range(len(left))]
        for i in chosen:
            left[i] -= 1
        timeline.append(tuple(sorted(chosen)))
    return [*timeline, closing]
