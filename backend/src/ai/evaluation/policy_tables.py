"""The substitution MDP of a game as arrays, to score many policies at the same time.

A policy is a row of numbers: the index of the action of each state. The context changes by chance and no lineup
changes it, so the expected value of a policy is exact and needs no simulation.
"""

from dataclasses import dataclass, replace

import numpy as np

from ai.decision.substitution_mdp_service import QuarterProblem
from ai.decision.substitution_states import CONTEXTS, lineup_name, state_name


@dataclass(frozen=True)
class PolicyTables:
    """The states that a balanced start of each quarter can reach, without the ones of the last block.

    In the last block every player spends his last blocks, so a state has 1 action and no choice. last_rewards holds
    its reward. The other arrays have a row for each earlier state, and the states of 1 block come together:

    options: the number of actions. contexts: the game context. rewards: by action, or minus infinity for no action.
    following: the next state by action and next context. In the last row block it is an index of last_rewards.
    fixed: the action of the timeline of the plan, or 0 in a state that the timeline never reaches.
    blocks: the rows of each block. starts: the first state of each quarter.
    transition: the chance of each next context, by context.
    """

    options: np.ndarray
    contexts: np.ndarray
    rewards: np.ndarray
    following: np.ndarray
    last_rewards: np.ndarray
    fixed: np.ndarray
    blocks: tuple[slice, ...]
    starts: np.ndarray
    transition: np.ndarray


def transition_matrix(persistence: float) -> np.ndarray:
    """Return the chance of each next context: persistence for the same one, and the others share the rest."""
    others = len(CONTEXTS) - 1
    return np.full((len(CONTEXTS), len(CONTEXTS)), (1 - persistence) / others) + np.eye(len(CONTEXTS)) * (
        persistence - (1 - persistence) / others
    )


def policy_tables(problems: list[QuarterProblem], persistence: float) -> PolicyTables:
    """Return the tables of the quarters of a game. The quarters have the same number of blocks."""
    # The states of each block, each with its quarter. A dict keeps the order and drops the repeated states.
    layers = [
        dict.fromkeys((quarter, state_name(0, problem.budget, (), 0)) for quarter, problem in enumerate(problems))
    ]
    for _ in problems[0].timeline[1:]:
        after = (
            (quarter, name)
            for quarter, state in layers[-1]
            for action in problems[quarter].states[state].values()
            for name in action["next"]
        )
        layers.append(dict.fromkeys(after))
    *decisions, last = layers

    index = {key: row for row, key in enumerate(key for layer in decisions for key in layer)}
    index |= {key: row for row, key in enumerate(last)}
    rows = [problems[quarter].states[state] for layer in decisions for quarter, state in layer]
    options = np.array([len(actions) for actions in rows])
    rewards = np.full((len(rows), options.max()), -np.inf)
    following = np.zeros((*rewards.shape, len(CONTEXTS)), dtype=int)
    contexts, fixed = np.zeros(len(rows), dtype=int), np.zeros(len(rows), dtype=int)
    blocks = []
    row = 0
    for block, layer in enumerate(decisions):
        blocks.append(slice(row, row + len(layer)))
        for quarter, state in layer:
            contexts[row] = CONTEXTS.index(state.rsplit(" ", 1)[1])
            planned = lineup_name(problems[quarter].timeline[block])
            for column, (name, action) in enumerate(problems[quarter].states[state].items()):
                rewards[row, column] = action["reward"]
                following[row, column] = [index[(quarter, after)] for after in action["next"]]
                if name == planned:
                    fixed[row] = column
            row += 1
    last_rewards = np.array(
        [action["reward"] for quarter, state in last for action in problems[quarter].states[state].values()]
    )
    return PolicyTables(
        options=options,
        contexts=contexts,
        rewards=rewards,
        following=following,
        last_rewards=last_rewards,
        fixed=fixed,
        blocks=tuple(blocks),
        starts=np.arange(len(problems)),
        transition=transition_matrix(persistence),
    )


def with_persistence(tables: PolicyTables, persistence: float) -> PolicyTables:
    """Return the same states and rewards with another chance that the context stays."""
    return replace(tables, transition=transition_matrix(persistence))


def future(tables: PolicyTables, values: np.ndarray, block: slice) -> np.ndarray:
    """Return the expected value after each action of the states of a block, for the best values of the next states."""
    source = tables.last_rewards if block == tables.blocks[-1] else values
    return np.einsum("sac,sc->sa", source[tables.following[block]], tables.transition[tables.contexts[block]])


def expected_values(tables: PolicyTables, policies: np.ndarray) -> np.ndarray:
    """Return the expected value of the game for each policy (1 row for each)."""
    values = np.zeros(policies.shape)
    row = np.arange(len(policies))[:, None, None]
    for block in reversed(tables.blocks):
        states, actions = np.arange(block.start, block.stop), policies[:, block]
        following = tables.following[states, actions]
        after = tables.last_rewards[following] if block == tables.blocks[-1] else values[row, following]
        expected = np.einsum("psc,sc->ps", after, tables.transition[tables.contexts[block]])
        values[:, block] = tables.rewards[states, actions] + expected
    return values[:, tables.starts].sum(axis=1)


def best_policy(tables: PolicyTables) -> np.ndarray:
    """Return the policy of the MDP: the best action of each state, from the last block to the first."""
    values = np.zeros(len(tables.options))
    policy = np.zeros(len(tables.options), dtype=int)
    for block in reversed(tables.blocks):
        action_values = tables.rewards[block] + future(tables, values, block)
        policy[block] = action_values.argmax(axis=1)
        values[block] = action_values.max(axis=1)
    return policy


def greedy_policy(tables: PolicyTables) -> np.ndarray:
    """Return the policy that takes the best reward of the block and ignores the next blocks."""
    return tables.rewards.argmax(axis=1)


def simulated_values(tables: PolicyTables, policy: np.ndarray, contexts: np.ndarray) -> np.ndarray:
    """Return the value of the game on each path of contexts. contexts is by path, quarter and block."""
    states = np.tile(tables.starts, (len(contexts), 1))
    total = np.zeros(len(contexts))
    for block in range(len(tables.blocks)):
        actions = policy[states]
        total += tables.rewards[states, actions].sum(axis=1)
        states = tables.following[states, actions, contexts[:, :, block + 1]]
    return total + tables.last_rewards[states].sum(axis=1)


def context_paths(paths: int, quarters: int, blocks: int, persistence: float, seed: int) -> np.ndarray:
    """Return random contexts by path, quarter and block. Each quarter starts balanced, as in the expected value."""
    rng = np.random.default_rng(seed)
    contexts = np.zeros((paths, quarters, blocks), dtype=int)
    for block in range(1, blocks):
        change = rng.random((paths, quarters)) >= persistence
        # A change goes to 1 of the other contexts, each with the same chance.
        step = rng.integers(1, len(CONTEXTS), size=(paths, quarters))
        contexts[:, :, block] = (contexts[:, :, block - 1] + change * step) % len(CONTEXTS)
    return contexts
