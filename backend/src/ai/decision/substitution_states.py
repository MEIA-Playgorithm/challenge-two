"""The substitution order of one quarter, written as the states of a Markov decision process (MDP).

A state is the block, the blocks left of each player in the quarter, the blocks in a row that each player comes with and
the game context. An action is a lineup that still lets every player spend his blocks. See docs/GAME_PLAN.md and docs/DECISIONS_SERVICE.md.
"""

from itertools import combinations

from ai.decision.substitution_timeline import Lineup

CONTEXTS = ("balanced", "playmaking", "rebounding")
# The first state of each quarter. It leads to the first block in each context, so the answer has all of them.
START = "start"


def lineup_name(lineup: Lineup) -> str:
    return " ".join(str(i) for i in lineup)


def state_name(block: int, left: Lineup, runs: Lineup, context: int) -> str:
    """Name a state. runs holds the blocks in a row of each player, or nothing in the first block of a quarter."""
    return f"block {block} | left {lineup_name(left)} | run {lineup_name(runs)} | {CONTEXTS[context]}"


def legal_lineups(left: Lineup, blocks_left: int, size: int) -> list[Lineup]:
    """Return the lineups that spend the blocks of the quarter. A player with as many blocks as remain must play."""
    must = [i for i, blocks in enumerate(left) if blocks == blocks_left]
    free = [i for i, blocks in enumerate(left) if 0 < blocks < blocks_left]
    return [tuple(sorted([*must, *rest])) for rest in combinations(free, size - len(must))]


def blocks_after(left: Lineup, lineup: Lineup) -> Lineup:
    return tuple(blocks - (i in lineup) for i, blocks in enumerate(left))


def runs_after(runs: Lineup, lineup: Lineup, count: int) -> Lineup:
    """Return the blocks in a row of each of the count players after a lineup. A block on the bench gives 0."""
    before = runs or (0,) * count
    return tuple(before[i] + 1 if i in lineup else 0 for i in range(count))


def quarter_states(
    budget: Lineup,
    quarter_blocks: int,
    starting: Lineup,
    usual: tuple[Lineup, ...],
    values: list[list[float]],
    persistence: float,
    substitution_cost: float,
    fatigue: float,
    order_bonus: float,
) -> dict[str, dict]:
    """Return the states of a quarter for the decisions service.

    budget: the blocks of each player. starting: the lineup of the first block, or empty for a free choice.
    usual: the lineup of each block in the timeline. Each player who keeps his usual block adds order_bonus.
    values: the value of each player in a block, for each context. A player loses the share fatigue of it for each block
    in a row before. The break before a quarter rests everybody, so the first block costs no substitution and no fatigue.
    """
    size = sum(budget) // quarter_blocks
    contexts = range(len(CONTEXTS))
    opening = {state_name(0, budget, (), context): 1 / len(CONTEXTS) for context in contexts}
    states = {START: {START: {"reward": 0.0, "next": opening}}}
    frontier = [(budget, (), context) for context in contexts]
    for block in range(quarter_blocks):
        # A dict keeps the order and drops the repeated states.
        following = {}
        for left, runs, context in frontier:
            lineups = [starting] if block == 0 and starting else legal_lineups(left, quarter_blocks - block, size)
            actions = {}
            for lineup in lineups:
                entering = sum(runs[i] == 0 for i in lineup) if runs else 0
                after_runs = runs_after(runs, lineup, len(budget))
                chances = {}
                if block + 1 < quarter_blocks:
                    after = blocks_after(left, lineup)
                    for new in contexts:
                        chance = persistence if new == context else (1 - persistence) / (len(CONTEXTS) - 1)
                        chances[state_name(block + 1, after, after_runs, new)] = chance
                        following[(after, after_runs, new)] = None
                value = sum(values[context][i] * max(0.0, 1 - fatigue * (runs[i] if runs else 0)) for i in lineup)
                kept = sum(i in usual[block] for i in lineup)
                reward = value - substitution_cost * entering + order_bonus * kept
                actions[lineup_name(lineup)] = {"reward": reward, "next": chances}
            states[state_name(block, left, runs, context)] = actions
        frontier = list(following)
    return states
