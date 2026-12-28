"""Plan each of the next games with each effort, with the genetic algorithm."""

from dataclasses import dataclass, replace

from ai.decision.next_games import HorizonRequest, NextGamesSettings
from ai.decision.plan_score_service import production_change
from ai.decision.plan_service import PlanService
from ai.decision.planning import Lock, PlanRequest, PlanResult, PlayerMinutes
from ai.parallel import in_parallel
from ai.prediction.prediction import GamePlayers
from errors import InvalidDataError

# The days since the last game of a player in a later game: 1 in a back-to-back, else he is rested.
RESTED_DAYS = 2


@dataclass(frozen=True)
class EffortPlan:
    """The minutes of the plan and the production that it adds to the usual rotation."""

    minutes: tuple[PlayerMinutes, ...]
    production_change: float


def later_players(game_players: GamePlayers, *, back_to_back: bool) -> GamePlayers:
    """Return the players of the first game as they come to a later game."""
    days = 1 if back_to_back else RESTED_DAYS
    players = [
        replace(player, days_since_last_game=days) if player.days_since_last_game is not None else player
        for player in game_players.players
    ]
    return replace(game_players, players=players)


def effort_plan(players: GamePlayers, result: PlanResult) -> EffortPlan | None:
    change = production_change(players, result)
    return None if result.plan is None or change is None else EffortPlan(result.plan.minutes, change)


def plan_efforts(
    plan_service: PlanService,
    settings: NextGamesSettings,
    game_players: GamePlayers,
    back_to_back: list[bool],
    sitting: list[list[str]],
    request: HorizonRequest,
) -> list[dict[str, EffortPlan]]:
    """Return for each game the plan of each effort that has one.

    The priorities, the locks and the size of the rotation of the coach apply to the first game. The later games use
    balanced priorities and 10 players. sitting holds the players of each game who sit out for load management.
    """
    # The later games with the same rest are the same problem, so each one is planned once.
    problems: dict[tuple[bool, bool, str], tuple[GamePlayers, PlanRequest]] = {}
    for game, tired in enumerate(back_to_back):
        first = game == 0
        players = game_players if first else later_players(game_players, back_to_back=tired)
        out: dict[str, Lock] = dict.fromkeys(sitting[game], "out")
        for effort, most_minutes in settings.efforts.items():
            caps = {player.player_id: most_minutes for player in players.players}
            if first:
                locks = {**request.locks, **out}
                plan_request = PlanRequest(locks, request.profile, request.max_rotation, caps)
            else:
                plan_request = PlanRequest(locks=out, caps=caps)
            problems.setdefault((first, tired, effort), (players, plan_request))
    results = in_parallel(lambda problem: plan_service.plan_with(*problem), problems.values())
    solved = {
        key: effort_plan(players, result) for (key, (players, _)), result in zip(problems.items(), results, strict=True)
    }

    plans = []
    for game, tired in enumerate(back_to_back):
        efforts = {effort: plan for effort in settings.efforts if (plan := solved[(game == 0, tired, effort)])}
        if not efforts:
            errors = [
                result.lock_error
                for (first, rest, _), result in zip(problems, results, strict=True)
                if (first, rest) == (game == 0, tired) and result.lock_error
            ]
            reason = errors[0] if errors else ""
            raise InvalidDataError(f"Game {game + 1} of the next games has no possible plan. {reason}".strip())
        plans.append(efforts)
    return plans
