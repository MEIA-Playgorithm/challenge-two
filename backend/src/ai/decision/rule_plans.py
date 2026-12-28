"""Score 3 simple rules with the starters and the players of a plan, to compare them with the genetic algorithm."""

from collections.abc import Callable

from ai.decision.plan_problem import minutes_value, player_cap, starter_value
from ai.decision.planning import DecisionSettings, MinutesSettings, PlanPlayer, RulePlan, Starter

# A rule ranks the players for the next block of minutes, from the player and the minutes that he has.
Priority = Callable[[PlanPlayer, int], tuple]


def fill_minutes(
    rotation: list[PlanPlayer], caps: dict[str, int], priority: Priority, minutes: MinutesSettings
) -> dict[str, int]:
    """Give the total minutes, one step at a time, to the first player of the priority with room under his cap."""
    given = {player.player_id: 0 for player in rotation}
    for _ in range(minutes.total // minutes.step):
        with_room = [player for player in rotation if given[player.player_id] < player_cap(player, caps, minutes)]
        chosen = max(with_room, key=lambda player: priority(player, given[player.player_id]))
        given[chosen.player_id] += minutes.step
    return given


def rule_minutes(
    players: list[PlanPlayer],
    starters: list[Starter],
    rotation_ids: set[str],
    caps: dict[str, int],
    minutes: MinutesSettings,
) -> dict[str, dict[str, int]]:
    """Return the minutes that each rule gives to the players of a rotation, by the name of the rule."""
    starting = {starter.player_id for starter in starters}
    rotation = [player for player in players if player.player_id in rotation_ids]
    rules: dict[str, Priority] = {
        "Best 5 play most": lambda player, given: (player.player_id in starting, -given, player.value_per_minute),
        "Equal minutes": lambda player, given: (-given, player.value_per_minute),
        "Predicted minutes": lambda player, given: (-given / player.predicted_minutes, player.value_per_minute),
    }
    return {name: fill_minutes(rotation, caps, priority, minutes) for name, priority in rules.items()}


def score_rule_plans(
    players: list[PlanPlayer],
    starters: list[Starter],
    rotation_ids: set[str],
    caps: dict[str, int],
    minutes: MinutesSettings,
    decision: DecisionSettings,
) -> tuple[RulePlan, ...]:
    """Return the plan score of each rule. It is the same score as the one of the genetic algorithm."""
    slots = {starter.player_id: starter.slot for starter in starters}
    plans = []
    for name, given in rule_minutes(players, starters, rotation_ids, caps, minutes).items():
        score = 0.0
        # A player who is out (he cannot start) has no cost, like in the genetic algorithm.
        for player in (player for player in players if player.can_start):
            slot = slots.get(player.player_id)
            played = given.get(player.player_id, 0)
            score += (
                starter_value(player, played, slot, decision)
                if slot
                else minutes_value(player, played, 1.0, decision.minutes_change_cost)
            )
        plans.append(RulePlan(name, round(score, 2)))
    return tuple(plans)
