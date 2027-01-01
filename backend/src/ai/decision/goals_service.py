"""Choose between plans with the goals of the coach: the AHP weighs the goals and the plans are the alternatives.

See docs/GOALS.md.
"""

from dataclasses import astuple

from ai.decision.goals import GOALS, GoalMeasures, GoalPlan, GoalsRequest, GoalsResult
from ai.decision.plan_score_service import PlanScoreService
from ai.decision.planning import PlanRequest, PlanScore, joining_players
from ai.decision.priorities import MAX_CONSISTENCY_RATIO, pair_weights
from ai.decision.request_cache import RequestCache
from ai.parallel import in_parallel
from ai.prediction.game_players_service import GamePlayersService
from ai.prediction.prediction import GamePlayer
from ai.prediction.win_chance_service import WinChanceService
from ai.training.model_repository import ModelRepository
from errors import InvalidDataError

KEY_PLAYERS = 5
# A young player has at most this age.
YOUNG_AGE = 23
FEWEST_POINTS = 1e-9

# The name of each plan, its most players and the most minutes of its players: all of them, and the ones who are not
# young. None keeps the rule of the plan (36, or 32 for a tired player).
ALTERNATIVES: tuple[tuple[str, int, int | None, int | None], ...] = (
    ("Short rotation", 8, None, None),
    ("Usual plan", 10, None, None),
    ("Deep rotation", 12, None, None),
    ("Short rotation, at most 32", 8, 32, 32),
    ("At most 32 minutes", 10, 32, 32),
    ("At most 28 minutes", 10, 28, 28),
    ("Deep rotation, at most 28", 12, 28, 28),
    ("Young players first", 10, None, 28),
)


def key_players(players: list[GamePlayer], locked_out: set[str]) -> tuple[str, ...]:
    """Return the players with the most predicted minutes, of the ones who can play."""
    able = [p for p in players if p.availability and p.predicted_minutes and p.player_id not in locked_out]
    ranked = sorted(able, key=lambda player: (-(player.predicted_minutes or 0), player.player_id))
    return tuple(player.player_id for player in ranked[:KEY_PLAYERS])


def is_young(player: GamePlayer) -> bool:
    return player.age is not None and int(player.age) <= YOUNG_AGE


def alternative_request(
    players: list[GamePlayer], request: GoalsRequest, most_players: int, most: int | None, most_not_young: int | None
) -> PlanRequest:
    caps = {}
    for player in players:
        cap = most if is_young(player) else most_not_young
        if cap is not None:
            caps[player.player_id] = cap
    return PlanRequest(request.locks, request.profile, most_players, caps)


def measure(score: PlanScore, key: tuple[str, ...], young: tuple[str, ...]) -> GoalMeasures | None:
    """Return what the plan gives in each goal, or None when the plan does not exist."""
    if score.result.plan is None or score.win_probability is None:
        return None
    minutes = {item.player_id: item.minutes for item in score.result.plan.minutes}
    return GoalMeasures(
        win=score.win_probability,
        key_minutes=sum(minutes.get(player_id, 0) for player_id in key),
        young_minutes=sum(minutes.get(player_id, 0) for player_id in young),
    )


def gains(measures: GoalMeasures) -> tuple[float, float, float]:
    """Return 1 value for each goal, where more is better. Fewer minutes of the key players mean more rest."""
    return measures.win, -float(measures.key_minutes), float(measures.young_minutes)


def rank_plans(plans: list[tuple[str, PlanScore, GoalMeasures]], weights: dict[str, float]) -> list[GoalPlan]:
    """Return the plans from the best to the worst: each goal goes from 0 (worst plan) to 1 (best plan)."""
    values = [gains(measures) for _, _, measures in plans]
    low = [min(column) for column in zip(*values, strict=True)]
    span = [max(column) - least for column, least in zip(zip(*values, strict=True), low, strict=True)]
    ranked = []
    for (name, score, measures), value in zip(plans, values, strict=True):
        shares = [
            (item - least) / width if width > FEWEST_POINTS else 0.0
            for item, least, width in zip(value, low, span, strict=True)
        ]
        better = (
            other_name
            for (other_name, _, _), other in zip(plans, values, strict=True)
            if other != value and all(a >= b for a, b in zip(other, value, strict=True))
        )
        points = sum(weights[goal] * share for goal, share in zip(GOALS, shares, strict=True))
        ranked.append(GoalPlan(name, score, measures, round(points, 3), next(better, None)))
    return sorted(ranked, key=lambda plan: -plan.points)


class GoalsService:
    def __init__(
        self,
        plan_score_service: PlanScoreService,
        game_players_service: GamePlayersService,
        win_chance_service: WinChanceService,
        model_repository: ModelRepository,
        cache: RequestCache[list[tuple[str, PlanScore]]],
    ) -> None:
        self._scores = plan_score_service
        self._game_players = game_players_service
        self._win_chance = win_chance_service
        self._models = model_repository
        self._cache = cache

    def goals(self, team_id: str, game_id: str, request: GoalsRequest) -> GoalsResult:
        """Return the plans of the game in the order that the goals of the coach give."""
        weights, ratio = pair_weights(GOALS, [(pair.a, pair.b, pair.value) for pair in request.pairs])
        model = self._models.active_model("game_result")
        game_players = self._game_players.players(team_id, game_id, joining_players(request.locks))
        locked_out = {player_id for player_id, lock in request.locks.items() if lock == "out"}
        key = key_players(game_players.players, locked_out)
        young = tuple(
            player.player_id
            for player in game_players.players
            if is_young(player) and player.availability and player.player_id not in locked_out
        )

        def compute() -> list[tuple[str, PlanScore]]:
            win = self._win_chance.win_chance_with(model, team_id, game_id)
            requests = [alternative_request(game_players.players, request, *item[1:]) for item in ALTERNATIVES]
            scores = in_parallel(lambda item: self._scores.score_with(model, win, game_players, item), requests)
            return [(item[0], score) for item, score in zip(ALTERNATIVES, scores, strict=True)]

        # New weights keep the plans, so a move of a slider needs no new search.
        locks = tuple(sorted(request.locks.items()))
        profile = request.profile if isinstance(request.profile, str) else astuple(request.profile)
        versions = tuple(sorted(game_players.model_versions.items()))
        scores = self._cache.get((team_id, game_id, model.version, versions, locks, profile), compute)

        plans, seen = [], set()
        for name, score in scores:
            measures = measure(score, key, young)
            if measures is None:
                continue
            minutes = score.result.plan.minutes if score.result.plan else ()
            # 2 names can give the same minutes, for example with few players. The first name stays.
            if minutes not in seen:
                seen.add(minutes)
                plans.append((name, score, measures))
        if not plans:
            problem = scores[0][1].result.lock_error
            raise InvalidDataError(problem or "No plan meets every limit.")
        found = [measures for _, _, measures in plans]
        return GoalsResult(
            weights={goal: weights[goal] for goal in GOALS},
            cr=round(ratio, 3),
            consistent=ratio < MAX_CONSISTENCY_RATIO,
            key_players=key,
            young_players=young,
            worst=GoalMeasures(
                min(item.win for item in found),
                max(item.key_minutes for item in found),
                min(item.young_minutes for item in found),
            ),
            best=GoalMeasures(
                max(item.win for item in found),
                min(item.key_minutes for item in found),
                max(item.young_minutes for item in found),
            ),
            plans=tuple(rank_plans(plans, weights)),
        )
