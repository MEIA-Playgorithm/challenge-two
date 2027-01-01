"""Score the decisions of the app on real games and save the results for the Models page.

Run it from the backend folder: python src/evaluate.py. The ML service, the decisions service and the database must run,
with trained models (python src/train.py). The parts run at the same time and take some minutes.
"""

from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from datetime import UTC, datetime
from random import Random

import numpy as np

from ai.decision.next_games import HorizonRequest
from ai.decisions_client import DecisionsClient
from ai.evaluation.decision_backtest import (
    DecisionBacktest,
    GameTrial,
    check_priors,
    compare_orders,
    compare_plans,
    score_search,
)
from ai.evaluation.evaluation import (
    Evaluation,
    GoalComparison,
    RangeCoverage,
    SeasonSpread,
    ShiftScore,
)
from ai.evaluation.policy_comparison import GamePolicies, PolicyBacktest, summarize_policies
from ai.evaluation.range_coverage import range_coverage
from ai.evaluation.season_backtest import SEASON_SHARES, season_model, team_outlooks
from ai.evaluation.season_spread import score_spread
from ai.evaluation.sensitivity import (
    GameChanges,
    PlannerSettings,
    SensitivityBacktest,
    summarize,
)
from ai.ml_client import MlClient
from ai.training.evidence import SEED
from config import (
    load_data_view_settings,
    load_decision_settings,
    load_expected_wins_settings,
    load_game_data_schema,
    load_minutes_settings,
    load_rotation_settings,
    load_substitution_settings,
    load_training_specs,
)
from db import connect
from main import app, settings

# The first games of a season say little about the players, so the sample starts after them.
FIRST_GAME = 20
GAMES_PER_TEAM = 2
SENSITIVITY_GAMES = 30
GOAL_PLANS = 20
GOAL_GAMES = 5
GOAL_WINS = 3
# The strength shift was chosen on the first season, from SHIFTS (points of margin). The others check it.
SPREAD_SEASONS = (2023, 2024, 2025)
SHIFTS = (0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0)
WORKERS = 4

Game = tuple[str, str]


def sample_games() -> list[Game]:
    """Return random games of each team, with the ID of the team. The same seed gives the same games."""
    random = Random(SEED)
    season = app.state.season_service
    team_ids = sorted(season.team_season(first_team_id()).teams)
    games = []
    for team_id in team_ids:
        # A plan of the next games needs all its games before the end of the season.
        candidates = season.team_season(team_id).games[FIRST_GAME:-GOAL_GAMES]
        games += [(team_id, game.game_id) for game in random.sample(candidates, GAMES_PER_TEAM)]
    random.shuffle(games)
    return games


def first_team_id() -> str:
    # Every NBA team plays every other team, so the season of 1 team names them all.
    return "1610612738"


def play_games(games: list[Game]) -> list[tuple[GameTrial | None, GameTrial | None]]:
    """Return the scores of each game: with the players who played, and with the injury report only."""
    config = settings.config_file
    backtest = DecisionBacktest(
        app.state.game_players_service,
        app.state.box_score_service,
        app.state.plan_service,
        app.state.substitution_mdp_service,
        load_minutes_settings(config),
        load_decision_settings(config),
        load_rotation_settings(config).weights,
        load_substitution_settings(config).persistence,
    )
    return [
        (
            backtest.trial(team_id, game_id, same_players=True),
            backtest.trial(team_id, game_id, same_players=False),
        )
        for team_id, game_id in games
    ]


def planner_settings() -> PlannerSettings:
    config = settings.config_file
    return PlannerSettings(
        load_rotation_settings(config),
        load_decision_settings(config),
        load_minutes_settings(config),
        load_substitution_settings(config),
    )


def try_settings(games: list[Game]) -> list[GameChanges | None]:
    """Return for each game what each other setting changes in the plan and in the substitution order."""
    backtest = SensitivityBacktest(
        planner_settings(),
        app.state.game_players_service,
        app.state.box_score_service,
        DecisionsClient(settings.decisions_url),
        app.state.lineup_service,
    )
    return [backtest.changes(team_id, game_id) for team_id, game_id in games]


def compare_orders_of(games: list[Game]) -> list[GamePolicies | None]:
    """Return the 4 policies of the substitution order in each game."""
    config = settings.config_file
    backtest = PolicyBacktest(
        load_rotation_settings(config),
        load_substitution_settings(config),
        app.state.plan_service,
        app.state.game_players_service,
        DecisionsClient(settings.decisions_url),
    )
    return [backtest.compare(team_id, game_id) for team_id, game_id in games]


def goal_chances(games: list[Game]) -> list[dict[str, float]]:
    """Return the chance of the goal under each strategy, for the next games from each game."""
    request = HorizonRequest(games=GOAL_GAMES, target=GOAL_WINS)
    plans = (app.state.next_games_service.horizon(team_id, game_id, request) for team_id, game_id in games)
    return [{strategy.name: strategy.target_probability for strategy in plan.strategies} for plan in plans]


def spreads(season: int) -> tuple[list[SeasonSpread], list[ShiftScore]]:
    """Score the final wins of a season with independent games, and with the strength shift of the app.

    Also return the mean score of each shift of SHIFTS over the replay dates.
    """
    config = settings.config_file
    schema = load_game_data_schema(config)
    spec = next(spec for spec in load_training_specs(config) if spec.name == "game_result")
    weights = load_rotation_settings(config).weights
    shifts = (0.0, load_expected_wins_settings(config).strength_shift)
    ml = MlClient(settings.ml_url)
    scores = []
    crps: dict[float, list[float]] = {shift: [] for shift in SHIFTS}
    with connect(settings.database) as conn:
        model, sigma = season_model(conn, ml, spec, spec.features, schema, season)
        for share in SEASON_SHARES:
            outlooks = team_outlooks(conn, ml, model, schema, weights, season, share)
            scores += [
                SeasonSpread(season, share, shift, **asdict(score_spread(outlooks, sigma, shift))) for shift in shifts
            ]
            for shift in SHIFTS:
                crps[shift].append(score_spread(outlooks, sigma, shift).crps)
    return scores, [ShiftScore(shift, float(np.mean(values))) for shift, values in crps.items()]


def ranges() -> list[RangeCoverage]:
    """Score the player ranges on the test season and on the season after it."""
    config = settings.config_file
    model = app.state.model_repository.active_model("player_performance")
    ml = MlClient(settings.ml_url)
    with connect(settings.database) as conn:
        return [
            coverage
            for season in (model.test_season, model.test_season + 1)
            for coverage in range_coverage(conn, ml, model, load_game_data_schema(config), season)
        ]


def in_parts[Row](pool: ProcessPoolExecutor, work: Callable[[list[Game]], list[Row]], games: list[Game]) -> list[Row]:
    """Split the games between the workers. The rows come in the order of the games, for any number of workers."""
    parts = list(pool.map(work, [games[start::WORKERS] for start in range(WORKERS)]))
    return [parts[index % WORKERS][index // WORKERS] for index in range(len(games))]


def main() -> None:
    games = sample_games()
    with ProcessPoolExecutor(WORKERS) as pool:
        range_part = pool.submit(ranges)
        spread_parts = pool.map(spreads, SPREAD_SEASONS)
        trials = in_parts(pool, play_games, games)
        tried = in_parts(pool, try_settings, games[:SENSITIVITY_GAMES])
        policies = in_parts(pool, compare_orders_of, games)
        goals = in_parts(pool, goal_chances, games[:GOAL_PLANS])
        season_scores = list(spread_parts)
        range_rows = range_part.result()

    fair = [trial for trial, _ in trials if trial is not None]
    blind = [trial for _, trial in trials if trial is not None]
    evaluation = Evaluation(
        created=datetime.now(UTC).date().isoformat(),
        season=load_data_view_settings(settings.config_file).last_season,
        model_versions={model.name: model.version for model in app.state.model_repository.active_models()},
        plans=[compare_plans(fair, same_players=True), compare_plans(blind, same_players=False)],
        prior_checks=check_priors(fair),
        search=score_search([*fair, *blind]),
        orders=compare_orders(blind),
        sensitivity=summarize(planner_settings(), [changes for changes in tried if changes is not None]),
        ranges=range_rows,
        spreads=[spread for part, _ in season_scores for spread in part],
        shift_scores=season_scores[0][1],
        goals=GoalComparison(
            plans=len(goals),
            games=GOAL_GAMES,
            target=GOAL_WINS,
            mdp=float(np.mean([goal["mdp"] for goal in goals])),
            closest_game=float(np.mean([goal["closest_game"] for goal in goals])),
            game_by_game=float(np.mean([goal["game_by_game"] for goal in goals])),
        ),
        policies=summarize_policies([game for game in policies if game is not None]),
    )
    app.state.evaluation_service.save(evaluation)
    print(evaluation)


if __name__ == "__main__":
    main()
