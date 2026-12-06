"""The substitution order of a game as an exact finite-horizon MDP (Markov decision process).

The minutes plan gives each player a number of blocks. A fixed timeline spreads them over the game. The MDP then
chooses the five players of each block with the game context in mind. The context is balanced, playmaking or rebounding.
"""

from collections.abc import Callable
from itertools import combinations

import numpy as np

CONTEXTS = ("balanced", "playmaking", "rebounding")
# A state is (block, blocks left in the quarter of each player, streak of each player, previous lineup, context).
State = tuple[int, tuple[int, ...], tuple[int, ...], tuple[int, ...], int]
Lineup = tuple[int, ...]


class StateLimitError(Exception):
    """The MDP has more states than the limit."""


def build_timeline(
    minutes: list[int], starters: list[bool], blocks: int, block_minutes: int, lineup_size: int, max_run: int
) -> list[Lineup] | None:
    """Return the lineup (player indexes) of each block, or None when no timeline fits.

    Rules: the starters play block 0. Each player gets exactly minutes / block_minutes blocks. Each block takes the
    players with the most blocks left. A soft rule: a player who played max_run blocks in a row rests, unless he must
    play. If the soft rule leaves no valid timeline, the plain rule is used. It is the same greedy as the web app.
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


# Notes on this model:
# - The fatigue grows with the streak. The streak is capped at max_consecutive_blocks (max_run in the code).
# - The fixed baseline is the timeline of the browser (soft rest rule). In rare cases it can break the strict rest
#   rule, so the mdp is then not guaranteed to be at least as good as the fixed policy.
class SubstitutionMdp:
    """Choose the lineup of each block. The blocks of each quarter are spent exactly (budgets).

    The state keeps the blocks left of each player in the quarter, the streak of each player (capped at max_run), the
    previous lineup and the context. A lineup that keeps a streak below max_run is preferred. When no such lineup has a
    completion, any lineup that spends the budgets is allowed.
    """

    def __init__(
        self,
        budgets: list[list[int]],
        starters: list[bool],
        base: list[float],
        bonus: list[list[float]],
        transition: np.ndarray,
        fatigue: float,
        substitution_cost: float,
        block_share: float,
        max_run: int,
        max_states: int,
    ) -> None:
        self.budgets = budgets
        self.starters = tuple(i for i, starter in enumerate(starters) if starter)
        self.lineup_size = len(self.starters)
        self.count = len(base)
        self.quarter_blocks = sum(budgets[0]) // self.lineup_size
        self.horizon = self.quarter_blocks * len(budgets)
        self.base = base
        self.bonus = bonus
        self.transition = transition
        self.fatigue = fatigue
        self.substitution_cost = substitution_cost
        self.block_share = block_share
        self.max_run = max_run
        self.max_states = max_states
        self.values: dict[State, float] = {}
        self.decisions: dict[State, Lineup] = {}
        self.completions: dict[tuple[int, tuple[int, ...], tuple[int, ...]], bool] = {}

    def initial(self) -> State:
        return (0, tuple(self.budgets[0]), (0,) * self.count, (), 0)

    def _candidates(self, state: State) -> list[Lineup]:
        """Return the lineups that spend the budgets of the quarter.

        A player with as many blocks left as the quarter has blocks left must play.
        """
        t, left, _, _, _ = state
        if t == 0:
            return [self.starters]
        blocks_left = self.quarter_blocks - t % self.quarter_blocks
        must = [i for i in range(self.count) if left[i] == blocks_left]
        if len(must) > self.lineup_size:
            return []
        free = [i for i in range(self.count) if 0 < left[i] < blocks_left]
        return [tuple(sorted(must + list(rest))) for rest in combinations(free, self.lineup_size - len(must))]

    def _next(self, state: State, lineup: Lineup) -> tuple[int, tuple[int, ...], tuple[int, ...], Lineup]:
        t, left, streak, _, _ = state
        new_left = tuple(left[i] - (i in lineup) for i in range(self.count))
        new_streak = tuple(min(streak[i] + 1, self.max_run) if i in lineup else 0 for i in range(self.count))
        if (t + 1) % self.quarter_blocks == 0 and t + 1 < self.horizon:
            new_left = tuple(self.budgets[(t + 1) // self.quarter_blocks])
        return t + 1, new_left, new_streak, lineup

    def _can_finish(self, t: int, left: tuple[int, ...], streak: tuple[int, ...]) -> bool:
        """Return True when the rest of the game can be played with every streak below max_run."""
        if t == self.horizon:
            return True
        key = (t, left, streak)
        if key not in self.completions:
            self._check_limit()
            state = (t, left, streak, (), 0)
            self.completions[key] = any(
                all(streak[i] < self.max_run for i in lineup) and self._can_finish(*self._next(state, lineup)[:3])
                for lineup in self._candidates(state)
            )
        return self.completions[key]

    def moves(self, state: State) -> list[tuple[Lineup, tuple[int, tuple[int, ...], tuple[int, ...], Lineup]]]:
        """Return the lineups that the block can use, each with the next state without the context."""
        moves = [(lineup, self._next(state, lineup)) for lineup in self._candidates(state)]
        strict = [
            (lineup, after)
            for lineup, after in moves
            if all(state[2][i] < self.max_run for i in lineup) and self._can_finish(*after[:3])
        ]
        return strict or moves

    def actions(self, state: State) -> list[Lineup]:
        return [lineup for lineup, _ in self.moves(state)]

    def reward(self, state: State, lineup: Lineup) -> float:
        t, _, streak, previous, context = state
        value = sum((self.base[i] + self.bonus[context][i]) * max(0.0, 1 - self.fatigue * streak[i]) for i in lineup)
        entering = 0 if t == 0 else len(set(lineup) - set(previous))
        return value * self.block_share - self.substitution_cost * entering

    def step(self, state: State, lineup: Lineup, context: int) -> State:
        """Return the state after the block, with the given context."""
        return (*self._next(state, lineup), context)

    def value(self, state: State) -> float:
        """Return the best expected value from the state to the end of the game."""
        if state[0] == self.horizon:
            return 0.0
        if state in self.values:
            return self.values[state]
        self._check_limit()
        best = -float("inf")
        chosen: Lineup = ()
        for lineup, after in self.moves(state):
            reward = self.reward(state, lineup)
            future = sum(self.transition[state[4], c] * self.value((*after, c)) for c in range(3))
            if reward + future > best + 1e-12:
                best, chosen = reward + future, lineup
        self.values[state] = best
        self.decisions[state] = chosen
        return best

    def _check_limit(self) -> None:
        """Stop before more work when the value and completion memos together hold too many states."""
        if len(self.values) + len(self.completions) > self.max_states:
            raise StateLimitError

    def mdp_action(self, state: State) -> Lineup:
        self.value(state)
        return self.decisions[state]

    def greedy_action(self, state: State) -> Lineup:
        """Return the lineup with the best reward now. A tie goes to the first lineup."""
        best_lineup, best_reward = (), -float("inf")
        for lineup in self.actions(state):
            reward = self.reward(state, lineup)
            if reward > best_reward + 1e-12:
                best_lineup, best_reward = lineup, reward
        return best_lineup

    def expected(self, choose: Callable[[State], Lineup]) -> float:
        """Return the exact expected value of a policy. The context changes by the transition matrix."""
        memo: dict[State, float] = {}

        def recurse(state: State) -> float:
            if state[0] == self.horizon:
                return 0.0
            if state not in memo:
                lineup = choose(state)
                future = sum(self.transition[state[4], c] * recurse(self.step(state, lineup, c)) for c in range(3))
                memo[state] = self.reward(state, lineup) + future
            return memo[state]

        return recurse(self.initial())

    def fixed_action(self, timeline: list[Lineup]) -> Callable[[State], Lineup]:
        """Return the policy that plays the timeline and ignores the context."""
        return lambda state: timeline[state[0]]

    def play(self, choose: Callable[[State], Lineup], contexts: list[int]) -> tuple[float, list[Lineup]]:
        """Play one game with the given context of each block. Return the total reward and the lineups."""
        state = self.initial()
        total = 0.0
        lineups = []
        for t in range(self.horizon):
            state = (*state[:4], contexts[t])
            lineup = choose(state)
            total += self.reward(state, lineup)
            lineups.append(lineup)
            state = self.step(state, lineup, contexts[t])
        return total, lineups
