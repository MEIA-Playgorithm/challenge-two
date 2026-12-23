"""The Markov decision process (MDP): find the best action in each state, when the next state is uncertain.

The problem ends, so the states form no loop. Backward induction solves the last states first.
"""

from dataclasses import dataclass

from pydantic import FiniteFloat

from errors import BadRequestError

# The chances of an action add up to 1, apart from rounding errors.
CHANCE_TOLERANCE = 1e-6


@dataclass(frozen=True)
class Action:
    reward: FiniteFloat
    next: dict[str, FiniteFloat]


@dataclass(frozen=True)
class MdpResult:
    policy: dict[str, str]
    values: dict[str, float]


def check_problem(start: str, states: dict[str, dict[str, Action]]) -> None:
    if start not in states:
        raise BadRequestError(f"unknown start state {start}")
    for state, actions in states.items():
        for name, action in actions.items():
            if not action.next:
                continue
            for next_state, chance in action.next.items():
                if next_state not in states:
                    raise BadRequestError(f"unknown state {next_state} in action {name} of state {state}")
                if chance < 0:
                    raise BadRequestError(f"negative chance in action {name} of state {state}")
            if abs(sum(action.next.values()) - 1) > CHANCE_TOLERANCE:
                raise BadRequestError(f"the chances of action {name} of state {state} do not add up to 1")


def last_states_first(start: str, states: dict[str, dict[str, Action]]) -> list[str]:
    """Return the states that start can reach. Each state comes after all of its next states.

    This is a depth-first search with its own stack, because a long problem would pass the recursion limit of Python.
    """
    order = []
    done = set()
    path = set()  # The states from start to the current one, which wait for their next states.
    stack = [start]
    while stack:
        state = stack[-1]
        if state in done:
            stack.pop()
        elif state in path:
            # The search is back at this state, so all of its next states are done.
            stack.pop()
            path.remove(state)
            done.add(state)
            order.append(state)
        else:
            path.add(state)
            for action in states[state].values():
                for next_state in action.next:
                    if next_state in path:
                        raise BadRequestError(f"the states form a loop through {next_state}")
                    if next_state not in done:
                        stack.append(next_state)
    return order


def solve(start: str, states: dict[str, dict[str, Action]]) -> MdpResult:
    check_problem(start, states)
    policy = {}
    values = {}
    for state in last_states_first(start, states):
        # The Bellman equation: the reward plus the value of each next state times its chance.
        action_values = {
            name: action.reward + sum(chance * values[next_state] for next_state, chance in action.next.items())
            for name, action in states[state].items()
        }
        if not action_values:
            values[state] = 0.0
            continue
        # max keeps the first of 2 equal actions.
        policy[state] = max(action_values, key=lambda name: action_values[name])
        values[state] = action_values[policy[state]]
    return MdpResult(policy, values)
