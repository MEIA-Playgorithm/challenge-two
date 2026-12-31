"""The results of the evaluation of the decisions of the app. src/evaluate.py makes them and GET /evaluation answers them."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Difference:
    """A mean of values or of paired differences, with its 95% interval from a bootstrap of the game days."""

    mean: float
    low: float
    high: float


@dataclass(frozen=True)
class PlanComparison:
    """The value of the plan minus the value of another way to share the minutes, in weighted production for a game.

    name is a rule plan or real_minutes, the minutes that the coach gave, scaled to 240. difference is a what-if with
    the real production per minute. ahead is the share of the games where the plan has more value.
    """

    name: str
    difference: Difference
    ahead: float


@dataclass(frozen=True)
class PlanBacktest:
    """The plans of a sample of real games, with the forecasts of the day before.

    same_players: the plan and the coach choose from the players who played, and a game with a player whom the app
    cannot predict does not count. If not, the plan knows only the injury report of the day before, and a planned player who did not play
    gives nothing. value: the mean value of the plan. minutes_mae: the mean distance between the planned and the real
    minutes of a player. absent_share: the share of the planned minutes that went to players who did not play.
    """

    same_players: bool
    games: int
    value: float
    comparisons: list[PlanComparison]
    minutes_mae: float
    planned_players: float
    real_players: float
    absent_share: float


@dataclass(frozen=True)
class PriorCheck:
    """The plan minus the real minutes, with the same players, for another weight of the predicted rate.

    prior_minutes is the number of minutes at the predicted rate that the real rate is mixed with.
    """

    prior_minutes: int
    difference: Difference


@dataclass(frozen=True)
class SearchQuality:
    """The distance from the plan of the genetic algorithm to the exact best plan, in % of the best score."""

    plans: int
    mean_gap: float
    worst_gap: float
    exact_share: float
    mean_seconds: float


@dataclass(frozen=True)
class OrderComparison:
    """The expected value of the substitution order of the MDP against 2 simple orders with the same minutes.

    The gains are in % of the value of the simple order. choice_share is the share of the states with 2 or more lineups.
    """

    games: int
    fixed_gain: Difference
    greedy_gain: Difference
    choice_share: float


@dataclass(frozen=True)
class PlanSensitivity:
    """What changes in the plan when 1 setting goes from used to value.

    minutes_moved is the mean number of the 240 minutes that go to another player. starters_changed is the mean number
    of the 5 starters that change. difference is the real value of the new plan minus the one of the plan of the app.
    """

    setting: str
    used: float
    value: float
    minutes_moved: float
    starters_changed: float
    difference: Difference


@dataclass(frozen=True)
class OrderSensitivity:
    """The mean gain of the substitution MDP over the 2 simple orders, in %, when 1 setting goes from used to value."""

    setting: str
    used: float
    value: float
    fixed_gain: float
    greedy_gain: float


@dataclass(frozen=True)
class Sensitivity:
    """How much the decisions depend on the settings that people chose by hand."""

    games: int
    plans: list[PlanSensitivity]
    orders: list[OrderSensitivity]


@dataclass(frozen=True)
class RangeCoverage:
    """The share of the real results inside the 80% range of the player model."""

    season: int
    target: str
    rows: int
    coverage: float


@dataclass(frozen=True)
class SeasonSpread:
    """The 90% interval of the final wins of the 30 teams, from a replay date after `share` of the season."""

    season: int
    share: float
    strength_shift: float
    teams: int
    coverage: float
    width: float
    mae: float
    crps: float


@dataclass(frozen=True)
class ShiftScore:
    """The mean CRPS over the replay dates of the season that chose the strength shift."""

    strength_shift: float
    crps: float


@dataclass(frozen=True)
class GoalComparison:
    """The mean chance to reach the goal of the next games, computed with the win chances of the model."""

    plans: int
    games: int
    target: int
    mdp: float
    closest_game: float
    game_by_game: float


@dataclass(frozen=True)
class PolicyScore:
    """A policy of the substitution order: mdp (exact), genetic, fixed or greedy.

    expected and simulated: the mean value of a game, exact and over the simulated paths. The gaps are the distance of
    the expected value to the one of the MDP, in %. exact_share: the share of the games where it equals the MDP.
    simulated_loss: the MDP minus the policy on the same paths. Its 95% interval holds only the error of the simulation.
    """

    name: str
    expected: float
    simulated: float
    mean_gap: float
    worst_gap: float
    exact_share: float
    simulated_loss: float
    simulated_loss_low: float
    simulated_loss_high: float


@dataclass(frozen=True)
class PolicyGrid:
    """The mean distance of each policy to the MDP, in %, with another persistence and fatigue."""

    persistence: float
    fatigue: float
    genetic_gap: float
    fixed_gap: float
    greedy_gap: float


@dataclass(frozen=True)
class PolicyComparison:
    """The 4 policies on the same MDP. mean_run_gap: the mean gap of 1 run of the genetic algorithm, not the best one."""

    games: int
    paths: int
    genetic_runs: int
    mean_run_gap: float
    mean_states: float
    mean_choice_states: float
    policies: list[PolicyScore]
    grid: list[PolicyGrid]


@dataclass(frozen=True)
class MarginGroup:
    """The plan against the real minutes of the coach, in the games that ended within some points.

    ahead: the share of the games where the plan is better. gain_no_forecast uses only the real production per minute.
    stars_plan and stars_coach: the minutes of the 5 players with the most predicted minutes, added together.
    """

    name: str
    games: int
    gain: Difference
    gain_no_forecast: Difference
    ahead: float
    stars_plan: float
    stars_coach: float


@dataclass(frozen=True)
class CloseGames:
    """The groups of src/study_close_games.py: all the games first, then from the closest to the most decided."""

    season: int
    groups: list[MarginGroup]


@dataclass(frozen=True)
class Evaluation:
    created: str
    season: int
    model_versions: dict[str, int]
    plans: list[PlanBacktest]
    prior_checks: list[PriorCheck]
    search: SearchQuality
    orders: OrderComparison
    sensitivity: Sensitivity
    ranges: list[RangeCoverage]
    spreads: list[SeasonSpread]
    shift_scores: list[ShiftScore]
    goals: GoalComparison
    policies: PolicyComparison
