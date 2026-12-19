"""The starting five and the minutes of a game.

The backend owns the basketball rules. It turns each player into an item with options: bench, play_<m> and
start_<slot>_<m>. The value of an option is the value per minute of the player times his minutes (times his fit in
the slot). The value per minute is production times TOPSIS closeness times availability, divided by his predicted
minutes, so the profile of the coach (the AHP weights) changes the plan.

The same problem goes to 2 methods of the decisions service: the 0/1 linear program gives the exact optimum and is
the plan in use, and the genetic algorithm searches for a good plan. The gap between them shows how close the genetic
algorithm gets. The options, the values and the limits are described in docs/DECISIONS_SERVICE.md.
"""

from dataclasses import asdict

from ai.decision.choice_program import build_choice_program, read_choice_values
from ai.decision.planning import (
    DecisionSettings,
    GamePlan,
    GeneticAlgorithmSettings,
    MinutesLimits,
    MinutesSettings,
    PlanPlayer,
    PlanResult,
    PlanWeights,
    PlayerMinutes,
    RotationSettings,
    Starter,
)
from ai.decision.ranking_service import RankingService
from ai.decisions_client import DecisionsClient
from ai.prediction.game_players_service import GamePlayersService
from ai.prediction.prediction import GamePlayer

# Starting five: 2 guards, 2 forwards and 1 center.
STARTER_SLOTS = {"G": 2, "F": 2, "C": 1}
BENCH = "bench"
OUT = "out"
STARTER = "starter"
LINEAR_PROGRAM = "linear_program"
GENETIC_ALGORITHM = "genetic_algorithm"


def slot_fit(position: str, slot: str, off_position_fit: float) -> float:
    """Return 1 for a player in a slot of his own position, and off_position_fit for any other slot."""
    return 1.0 if position == slot else off_position_fit


def build_player(
    player: GamePlayer,
    lock: str | None,
    rotation: RotationSettings,
    decision: DecisionSettings,
    minutes: MinutesSettings,
    closeness: float,
) -> PlanPlayer | None:
    """Return the planning data of a player, or None for a player with no prediction, no earlier game or no minutes."""
    if player.prediction is None or player.days_since_last_game is None or not player.minutes:
        return None
    weights = rotation.weights
    production = (
        weights["points"] * player.prediction.points
        + weights["rebounds_total"] * player.prediction.rebounds
        + weights["assists"] * player.prediction.assists
    )
    return PlanPlayer(
        player_id=player.player_id,
        name=player.name,
        position=player.position,
        production=round(production, 2),
        availability=player.availability,
        closeness=closeness,
        predicted_minutes=player.minutes,
        value_per_minute=production * closeness * player.availability / player.minutes,
        tired=player.fatigue >= minutes.tired_fatigue or player.days_since_last_game - 1 == 0,
        can_start=lock != OUT and (lock == STARTER or player.availability >= decision.availability_threshold),
    )


def player_options(
    player: PlanPlayer, lock: str | None, minutes: MinutesSettings, off_position_fit: float
) -> list[dict]:
    """Return the options of a player: bench, play_<m> and start_<slot>_<m>.

    A player locked out only has bench. A player locked as a starter only has start options. A player who cannot
    start has no start option. A tired player plays at most max_tired minutes and a starter at least min_starter.
    """
    bench = {"name": BENCH, "value": 0.0, "uses": {}}
    if lock == OUT:
        return [bench]
    cap = minutes.max_tired if player.tired else minutes.max_player
    options = [] if lock == STARTER else [bench]
    if lock != STARTER:
        for played in range(minutes.min_player, cap + 1, minutes.step):
            uses = {"minutes": played, "players": 1}
            options.append({"name": f"play_{played}", "value": player.value_per_minute * played, "uses": uses})
    if player.can_start:
        for played in range(minutes.min_starter, cap + 1, minutes.step):
            for slot in STARTER_SLOTS:
                fit = slot_fit(player.position, slot, off_position_fit)
                uses = {"minutes": played, "players": 1, f"start_{slot}": 1}
                options.append(
                    {"name": f"start_{slot}_{played}", "value": player.value_per_minute * played * fit, "uses": uses}
                )
    return options


def build_limits(minutes: MinutesSettings) -> list[dict]:
    """Return the limits: the total minutes, the size of the rotation and the slots of the starting five."""
    limits = [
        {"resource": "minutes", "lower": minutes.total, "upper": minutes.total},
        {"resource": "players", "lower": minutes.min_rotation, "upper": minutes.max_rotation},
    ]
    limits.extend(
        {"resource": f"start_{slot}", "lower": count, "upper": count} for slot, count in STARTER_SLOTS.items()
    )
    return limits


def read_choices(players: list[PlanPlayer], choices: dict[str, str]) -> tuple[list[Starter], list[PlayerMinutes]]:
    """Return the starters with their slots, and the minutes of every player, from the chosen option of each player."""
    starters = []
    minutes = []
    for player in players:
        parts = choices[player.player_id].split("_")
        if parts[0] == "start":
            starters.append(Starter(player.player_id, parts[1]))
        minutes.append(PlayerMinutes(player.player_id, 0 if parts[0] == BENCH else int(parts[-1])))
    return starters, minutes


def plan_gap(exact: GamePlan | None, genetic: GamePlan) -> float | None:
    """Return (exact - genetic) / exact, or None when a plan breaks a limit or the exact value is not positive."""
    if exact is None or not genetic.feasible or exact.objective <= 0:
        return None
    return max(0.0, (exact.objective - genetic.objective) / exact.objective)


class PlanService:
    """Plan the starting five and the minutes of the players of a game, exactly and with the genetic algorithm."""

    def __init__(
        self,
        rotation_settings: RotationSettings,
        decision_settings: DecisionSettings,
        minutes_settings: MinutesSettings,
        genetic_algorithm_settings: GeneticAlgorithmSettings,
        game_players_service: GamePlayersService,
        ranking_service: RankingService,
        decisions_client: DecisionsClient,
    ) -> None:
        self._rotation = rotation_settings
        self._decision = decision_settings
        self._minutes = minutes_settings
        self._genetic_algorithm = genetic_algorithm_settings
        self._game_players = game_players_service
        self._ranking = ranking_service
        self._decisions = decisions_client

    def plan(
        self, team_id: str, game_id: str, comparisons: list[list[float]] | None, locks: dict[str, str]
    ) -> PlanResult:
        """Return the plan. A lock that makes the plan impossible gives a lock error and no plan.

        comparisons is the AHP pair matrix of the coach; None uses the first preset. A genetic plan that breaks a
        limit is not an error: it comes back with feasible set to False.
        """
        ranking = self._ranking.ranking(team_id, game_id, comparisons or self._ranking.default_comparisons())
        weights = PlanWeights(ranking.weights, ranking.consistency_ratio, ranking.consistent)
        closeness = {player.player_id: player.closeness for player in ranking.players}
        game_players = self._game_players.players(team_id, game_id).players
        built = (
            build_player(
                player,
                locks.get(player.player_id),
                self._rotation,
                self._decision,
                self._minutes,
                closeness.get(player.player_id, 0.0),
            )
            for player in game_players
        )
        players = sorted((player for player in built if player is not None), key=lambda p: -p.value_per_minute)
        problem = self._lock_problem(players, locks)
        if problem:
            return PlanResult(problem, None, tuple(players), None, None, None, weights, self._limits())
        items = [
            {
                "name": player.player_id,
                "options": player_options(
                    player, locks.get(player.player_id), self._minutes, self._decision.off_position_fit
                ),
            }
            for player in players
        ]
        limits = build_limits(self._minutes)
        exact = self._exact_plan(players, items, limits)
        genetic = self._genetic_plan(players, items, limits)
        error = None if exact else "No plan meets the limits: the linear program is infeasible."
        return PlanResult(
            None, error, tuple(players), exact, genetic, plan_gap(exact, genetic), weights, self._limits()
        )

    def _exact_plan(self, players: list[PlanPlayer], items: list[dict], limits: list[dict]) -> GamePlan | None:
        answer = self._decisions.linear_program(**build_choice_program(items, limits))
        if answer["status"] != "optimal":
            return None
        starters, minutes = read_choices(players, read_choice_values(answer["values"]))
        return GamePlan(
            method=LINEAR_PROGRAM,
            starters=tuple(starters),
            minutes=tuple(minutes),
            objective=answer["objective"],
            feasible=True,
            seconds=answer["seconds"],
            history=(),
        )

    def _genetic_plan(self, players: list[PlanPlayer], items: list[dict], limits: list[dict]) -> GamePlan:
        answer = self._decisions.genetic_algorithm(items, limits, asdict(self._genetic_algorithm))
        starters, minutes = read_choices(players, answer["choices"])
        return GamePlan(
            method=GENETIC_ALGORITHM,
            starters=tuple(starters),
            minutes=tuple(minutes),
            objective=answer["objective"],
            feasible=answer["feasible"],
            seconds=answer["seconds"],
            history=tuple(answer["history"]),
        )

    def _lock_problem(self, players: list[PlanPlayer], locks: dict[str, str]) -> str | None:
        """Return a message when the locks or the players make a plan impossible, or None."""
        ids = {player.player_id for player in players}
        for player_id, lock in locks.items():
            if lock == STARTER and player_id not in ids:
                return f"Player {player_id} is locked but has no prediction for this game."
        locked = [player for player in players if locks.get(player.player_id) == STARTER]
        if len(locked) > sum(STARTER_SLOTS.values()):
            return f"Too many starters locked: {len(locked)}. The starting five has {sum(STARTER_SLOTS.values())}."
        available = sum(1 for player in players if locks.get(player.player_id) != OUT)
        if available < self._minutes.min_rotation:
            return f"Only {available} players are available. The rotation needs at least {self._minutes.min_rotation}."
        for player in locked:
            if not player_options(player, STARTER, self._minutes, self._decision.off_position_fit):
                return f"{player.name} is locked as a starter but cannot play {self._minutes.min_starter} minutes."
        can_start = sum(1 for player in players if player.can_start)
        if can_start < sum(STARTER_SLOTS.values()):
            return (
                f"No starting five fits. Only {can_start} players can start. A player below availability "
                f"{self._decision.availability_threshold} cannot start unless he is locked as a starter."
            )
        return None

    def _limits(self) -> MinutesLimits:
        settings = self._minutes
        return MinutesLimits(
            total=settings.total,
            min_player=settings.min_player,
            max_player=settings.max_player,
            min_rotation=settings.min_rotation,
            max_rotation=settings.max_rotation,
            max_tired=settings.max_tired,
            min_starter=settings.min_starter,
            step=settings.step,
        )
