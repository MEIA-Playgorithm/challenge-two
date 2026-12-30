"""Plan B: the plan of the game again without each key player, and who takes his minutes."""

from dataclasses import dataclass, replace

from ai.decision.plan_score_service import plan_change, plan_win_chance
from ai.decision.plan_service import PlanService
from ai.decision.planning import GamePlan, PlanRequest, PlayerMinutes, joining_players
from ai.decision.request_cache import RequestCache
from ai.parallel import in_parallel
from ai.prediction.game_players_service import GamePlayersService
from ai.prediction.win_chance_service import WinChanceService
from ai.training.model_repository import ModelRepository

# The players of the plan with the most minutes get a plan B, and each one shows the largest gains of minutes.
KEY_PLAYERS = 8
SHOWN_GAINS = 3


@dataclass(frozen=True)
class AbsencePlan:
    """The plan without 1 player. gains holds the players who gain the most minutes, and new_starters who starts now.

    cost is the win chance that the team loses. The 2 numbers are None when the other players have no plan.
    """

    player_id: str
    minutes: int
    win_chance: float | None
    cost: float | None
    gains: tuple[PlayerMinutes, ...]
    new_starters: tuple[str, ...]


@dataclass(frozen=True)
class AbsencePlans:
    """plans goes from the player whom the team misses most to the one whom it misses least."""

    win_chance: float | None
    plans: tuple[AbsencePlan, ...]


def minute_gains(before: GamePlan, after: GamePlan) -> tuple[PlayerMinutes, ...]:
    """Return the players who play more in the second plan, the largest gains first."""
    planned = {item.player_id: item.minutes for item in before.minutes}
    gains = [replace(item, minutes=item.minutes - planned.get(item.player_id, 0)) for item in after.minutes]
    return tuple(sorted((gain for gain in gains if gain.minutes > 0), key=lambda gain: -gain.minutes)[:SHOWN_GAINS])


class AbsenceService:
    def __init__(
        self,
        plan_service: PlanService,
        game_players_service: GamePlayersService,
        win_chance_service: WinChanceService,
        model_repository: ModelRepository,
        cache: RequestCache[AbsencePlans],
    ) -> None:
        self._plans = plan_service
        self._game_players = game_players_service
        self._win_chance = win_chance_service
        self._models = model_repository
        self._cache = cache

    def absences(self, team_id: str, game_id: str, request: PlanRequest) -> AbsencePlans:
        """Plan the game again without each key player of the plan. A request with no plan gives no plan B."""
        # A new model version gives new numbers, so the versions are a part of the key of the cache.
        versions = tuple(sorted((model.name, model.version) for model in self._models.active_models()))
        choices = (str(sorted(request.locks.items())), str(request.profile), str(sorted(request.caps.items())))
        key = (team_id, game_id, versions, *choices, request.max_rotation)
        return self._cache.get(key, lambda: self._plan_absences(team_id, game_id, request))

    def _plan_absences(self, team_id: str, game_id: str, request: PlanRequest) -> AbsencePlans:
        model = self._models.active_model("game_result")
        margin = self._win_chance.win_chance_with(model, team_id, game_id).margin
        game_players = self._game_players.players(team_id, game_id, joining_players(request.locks))
        result = self._plans.plan_with(game_players, request)
        change = plan_change(game_players, result)
        if result.plan is None or change is None:
            return AbsencePlans(None, ())
        base, everybody = result.plan, plan_win_chance(model, margin, change)
        starters = {starter.player_id for starter in base.starters}

        def without(player: PlayerMinutes) -> AbsencePlan:
            out = replace(request, locks={**request.locks, player.player_id: "out"})
            other = self._plans.plan_with(game_players, out)
            # Both changes start from the usual rotation with everybody, so the loss of the player counts.
            other_change = plan_change(game_players, other)
            if other.plan is None or other_change is None:
                return AbsencePlan(player.player_id, player.minutes, None, None, (), ())
            chance = plan_win_chance(model, margin, other_change)
            return AbsencePlan(
                player_id=player.player_id,
                minutes=player.minutes,
                win_chance=chance,
                cost=everybody - chance,
                gains=minute_gains(base, other.plan),
                new_starters=tuple(s.player_id for s in other.plan.starters if s.player_id not in starters),
            )

        key_players = sorted(base.minutes, key=lambda item: -item.minutes)[:KEY_PLAYERS]
        plans = in_parallel(without, key_players)
        # No plan at all is the worst case, so it comes first.
        return AbsencePlans(everybody, tuple(sorted(plans, key=lambda p: (p.cost is not None, -(p.cost or 0.0)))))
