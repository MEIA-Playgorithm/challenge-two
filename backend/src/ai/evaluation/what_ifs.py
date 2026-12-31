"""What-ifs on real games: more freedom in the substitutions, harder next games, and how far a plan moves the chance."""

from dataclasses import dataclass, replace

from ai.decision.effort_states import allowed_plans
from ai.decision.next_games import HorizonPlan, HorizonRequest, NextGamesSettings
from ai.decision.next_games_service import NextGamesService
from ai.decision.plan_score_service import PlanChange, plan_change, plan_value, plan_win_chance, production_price
from ai.decision.plan_service import PlanService
from ai.decision.planning import MinutesSettings, PlanRequest, RotationSettings, SubstitutionSettings
from ai.decision.rule_plans import rule_minutes
from ai.decision.substitution_mdp_service import SubstitutionMdpService
from ai.evaluation.order_value import choices, order_values
from ai.evaluation.score_order import ScoreOrder, score_order
from ai.prediction.expected_wins import exact_distribution
from ai.prediction.prediction import GamePlayers
from ai.training.training import ModelVersion
from errors import InvalidDataError
from features.player_value import lineup_value

# The size of the rotation of the substitution what-if. With 10 players, blocks of 2 minutes give too many states.
SHORT_ROTATION = 7
CONTEXT_COUNT = 3
START_MARGINS = (-10, -5, 0, 5, 10)


@dataclass(frozen=True)
class OrderFreedom:
    """The gain of the MDP over the 2 simple orders, in %, and the share of the states with 2 or more lineups."""

    fixed_gain: float
    greedy_gain: float
    states: int
    choice_states: int


def half_block_settings(settings: SubstitutionSettings) -> SubstitutionSettings:
    """Return the settings for blocks of half the length, so that 2 short blocks move like a long one.

    The context keeps the part (n x persistence - 1) / (n - 1) of its memory in a block. 2 short blocks keep the square
    of their part. The fatigue and the order bonus of a long block are split between the 2 short ones.
    """
    memory = (CONTEXT_COUNT * settings.persistence - 1) / (CONTEXT_COUNT - 1)
    persistence = (1 + (CONTEXT_COUNT - 1) * memory**0.5) / CONTEXT_COUNT
    return replace(
        settings, persistence=persistence, fatigue=settings.fatigue / 2, order_bonus=settings.order_bonus / 2
    )


def order_freedom(
    service: SubstitutionMdpService, settings: SubstitutionSettings, players: GamePlayers, plans: PlanService, size: int
) -> OrderFreedom | None:
    """Compare the orders of the plan of a game with this most players, or return None when it has no timeline."""
    result = plans.plan_with(players, PlanRequest(max_rotation=size))
    problems = service.quarter_problems(players, result, result.plan) if result.plan else None
    if not problems:
        return None
    values = order_values(problems, settings.persistence)
    states, choice_states = choices(problems)
    return OrderFreedom(
        fixed_gain=100 * (values["mdp"] / values["fixed"] - 1),
        greedy_gain=100 * (values["mdp"] / values["greedy"] - 1),
        states=states,
        choice_states=choice_states,
    )


def last_quarter(
    service: SubstitutionMdpService, players: GamePlayers, plans: PlanService, model: ModelVersion
) -> ScoreOrder | None:
    """Return the win chances of the last quarter when the order can react to the score."""
    result = plans.plan_with(players, PlanRequest())
    problems = service.quarter_problems(players, result, result.plan) if result.plan else None
    return score_order(problems[-1], production_price(model, result.players), START_MARGINS) if problems else None


def half_blocks(rotation: RotationSettings) -> RotationSettings:
    """Return the rotation settings with blocks of half the length and the same longest time on court."""
    return replace(
        rotation, block_minutes=rotation.block_minutes // 2, max_consecutive_blocks=rotation.max_consecutive_blocks * 2
    )


@dataclass(frozen=True)
class HorizonTrial:
    """The chance of the goal of each strategy, and what the most effort of 1 game changes in its win chance."""

    back_to_back: bool
    chances: dict[str, float]
    effort_change: float


def same_effort(plan: HorizonPlan, settings: NextGamesSettings) -> float | None:
    """Return the chance of the goal with the same effort in every game: the most effort that the rules allow.

    With few available players, a low effort can have no plan, and then no effort fits every game.
    """
    efforts = [[name for name, chance in game.effort_chances.items() if chance is not None] for game in plan.games]
    allowed = allowed_plans(efforts, [game.back_to_back for game in plan.games], settings)
    equal = [choice for choice in allowed if len(set(choice)) == 1]
    if not equal:
        return None
    best = max(equal, key=lambda choice: settings.efforts[choice[0]])
    chances = [game.effort_chances[best[0]] or 0.0 for game in plan.games]
    return sum(exact_distribution(chances)[plan.target :])


def horizon_trial(
    service: NextGamesService, settings: NextGamesSettings, team_id: str, game_id: str, request: HorizonRequest
) -> HorizonTrial | None:
    """Return the scores of the next games, or None when they have no plan or none with the same effort in every game."""
    try:
        plan = service.horizon(team_id, game_id, request)
    except InvalidDataError:
        return None
    equal = same_effort(plan, settings)
    if equal is None:
        return None
    chances = {strategy.name: strategy.target_probability for strategy in plan.strategies}
    changes = []
    for game in plan.games:
        known = [chance for chance in game.effort_chances.values() if chance is not None]
        changes.append(max(known) - min(known))
    return HorizonTrial(
        back_to_back=any(game.back_to_back for game in plan.games[1:]),
        chances={**chances, "same_effort": equal},
        effort_change=max(changes),
    )


@dataclass(frozen=True)
class PlanEffect:
    """The win chance of a game: before any plan, and with each choice of the coach."""

    model: float
    plan: float
    equal_minutes: float
    without_best: float | None


def plan_effect(
    plans: PlanService, minutes: MinutesSettings, model: ModelVersion, margin: float, players: GamePlayers
) -> PlanEffect | None:
    """Return how much the minutes and the absence of the best player move the win chance of a game."""
    result = plans.plan_with(players, PlanRequest())
    change = plan_change(players, result)
    if result.plan is None or change is None:
        return None
    planned = {item.player_id: item.minutes for item in result.plan.minutes}
    values = {player.player_id: player.margin_value for player in result.players}
    rates = {player.player_id: player.value_per_minute for player in result.players}
    equal = rule_minutes(list(result.players), list(result.plan.starters), set(planned), {}, minutes)["Equal minutes"]
    equal_value = lineup_value([(given, values[player]) for player, given in equal.items()])
    equal_change = PlanChange(change.value + equal_value - (plan_value(result) or 0.0))

    best = max(planned, key=lambda player: rates[player] * planned[player])
    other = plans.plan_with(players, PlanRequest(locks={best: "out"}))
    # Both plans are measured from the usual rotation with everybody, so the loss of the player counts.
    without = plan_change(players, other)
    return PlanEffect(
        model=plan_win_chance(model, margin, PlanChange(0.0)),
        plan=plan_win_chance(model, margin, change),
        equal_minutes=plan_win_chance(model, margin, equal_change),
        without_best=None if without is None else plan_win_chance(model, margin, without),
    )
