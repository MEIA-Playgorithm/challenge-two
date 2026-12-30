"""The 4 policies of the substitution order on the same MDP: exact, genetic algorithm, fixed order and greedy."""

from dataclasses import dataclass, replace
from itertools import product

import numpy as np

from ai.decision.plan_service import PlanService
from ai.decision.planning import PlanRequest, RotationSettings, SubstitutionSettings
from ai.decision.substitution_mdp_service import SubstitutionMdpService
from ai.decisions_client import DecisionsClient
from ai.evaluation.evaluation import PolicyComparison, PolicyGrid, PolicyScore
from ai.evaluation.genetic_policy import evolve_policy
from ai.evaluation.order_value import simple_policies
from ai.evaluation.policy_tables import (
    PolicyTables,
    context_paths,
    expected_values,
    policy_tables,
    simulated_values,
    with_persistence,
)
from ai.prediction.game_players_service import GamePlayersService

GENETIC_SEEDS = range(42, 47)
PATHS = 500
PATH_SEED = 10042
PERSISTENCES = (0.3, 0.6, 0.8)
FATIGUES = (0.0, 0.08, 0.16)
# A policy closer than this to the exact value, in %, is the best one. The rest is rounding.
SAME_VALUE = 1e-6
NORMAL_95 = 1.96


@dataclass(frozen=True)
class PolicyTrial:
    """The policies in 1 game with 1 set of settings. simulated holds the value of each path of contexts.

    genetic_gaps holds the distance of each run of the genetic algorithm to the exact value, in %.
    """

    expected: dict[str, float]
    simulated: dict[str, np.ndarray]
    genetic_gaps: list[float]
    states: int
    choice_states: int


@dataclass(frozen=True)
class GamePolicies:
    """used: the settings of the app. grid: every pair of persistence and fatigue."""

    used: PolicyTrial
    grid: dict[tuple[float, float], PolicyTrial]


class PolicyBacktest:
    """Compare the policies on the minutes plans of real games, made with the injury report of the day before."""

    def __init__(
        self,
        rotation_settings: RotationSettings,
        substitution_settings: SubstitutionSettings,
        plan_service: PlanService,
        game_players_service: GamePlayersService,
        decisions_client: DecisionsClient,
    ) -> None:
        self._rotation = rotation_settings
        self._substitution = substitution_settings
        self._plans = plan_service
        self._game_players = game_players_service
        self._decisions = decisions_client

    def compare(self, team_id: str, game_id: str) -> GamePolicies | None:
        """Return the policies of a game, or None when it has no plan or the plan has no timeline."""
        game_players = self._game_players.players(team_id, game_id)
        result = self._plans.plan_with(game_players, PlanRequest())
        if result.plan is None:
            return None
        used = (self._substitution.persistence, self._substitution.fatigue)
        trials = {}
        for fatigue in sorted({used[1], *FATIGUES}):
            settings = replace(self._substitution, fatigue=fatigue)
            service = SubstitutionMdpService(self._rotation, settings, self._plans, self._game_players, self._decisions)
            problems = service.quarter_problems(game_players, result, result.plan)
            if problems is None:
                return None
            tables = policy_tables(problems, used[0])
            for persistence in sorted({used[0], *PERSISTENCES}):
                trials[(persistence, fatigue)] = compare_policies(with_persistence(tables, persistence), persistence)
        grid = {pair: trials[pair] for pair in product(PERSISTENCES, FATIGUES)}
        return GamePolicies(trials[used], grid)


def compare_policies(tables: PolicyTables, persistence: float) -> PolicyTrial:
    """Score the 4 policies on the same states, actions, chances, rewards and paths of contexts."""
    runs = np.array([evolve_policy(tables, seed) for seed in GENETIC_SEEDS])
    run_values = expected_values(tables, runs)
    policies = {**simple_policies(tables), "genetic": runs[run_values.argmax()]}
    values = expected_values(tables, np.array(list(policies.values())))
    expected = dict(zip(policies, values.tolist(), strict=True))
    # The last block has no row in the tables.
    contexts = context_paths(PATHS, len(tables.starts), len(tables.blocks) + 1, persistence, PATH_SEED)
    return PolicyTrial(
        expected=expected,
        simulated={name: simulated_values(tables, policy, contexts) for name, policy in policies.items()},
        genetic_gaps=[below(value, expected["mdp"]) for value in run_values.tolist()],
        states=len(tables.options) + len(tables.last_rewards),
        choice_states=int((tables.options > 1).sum()),
    )


def below(value: float, best: float) -> float:
    """Return how far a value is below the best one, in % of the best one."""
    return 100 * (1 - value / best)


def score_policy(name: str, trials: list[PolicyTrial]) -> PolicyScore:
    gaps = [below(trial.expected[name], trial.expected["mdp"]) for trial in trials]
    # The paths are the same in every game, so 1 path gives 1 mean difference over the games.
    lost = np.mean([trial.simulated["mdp"] - trial.simulated[name] for trial in trials], axis=0)
    error = NORMAL_95 * float(lost.std(ddof=1)) / len(lost) ** 0.5
    mean = float(lost.mean())
    return PolicyScore(
        name=name,
        expected=float(np.mean([trial.expected[name] for trial in trials])),
        simulated=float(np.mean([trial.simulated[name] for trial in trials])),
        mean_gap=float(np.mean(gaps)),
        worst_gap=max(gaps),
        exact_share=float(np.mean([gap < SAME_VALUE for gap in gaps])),
        simulated_loss=mean,
        simulated_loss_low=mean - error,
        simulated_loss_high=mean + error,
    )


def summarize_policies(games: list[GamePolicies]) -> PolicyComparison:
    used = [game.used for game in games]
    names = list(used[0].expected)
    grid = []
    for persistence, fatigue in games[0].grid:
        trials = [game.grid[(persistence, fatigue)] for game in games]
        gaps = {
            name: float(np.mean([below(trial.expected[name], trial.expected["mdp"]) for trial in trials]))
            for name in names
        }
        grid.append(PolicyGrid(persistence, fatigue, gaps["genetic"], gaps["fixed"], gaps["greedy"]))
    return PolicyComparison(
        games=len(games),
        paths=PATHS,
        genetic_runs=len(GENETIC_SEEDS),
        mean_run_gap=float(np.mean([gap for trial in used for gap in trial.genetic_gaps])),
        mean_states=float(np.mean([trial.states for trial in used])),
        mean_choice_states=float(np.mean([trial.choice_states for trial in used])),
        policies=[score_policy(name, used) for name in names],
        grid=grid,
    )
