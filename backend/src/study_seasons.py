"""Do the results of the test season hold in earlier seasons, and at the start of a season? evidence/seasons.json.

Run it from the backend folder: python src/study_seasons.py. The ML service, the decisions service and the database must
run. Each season is scored by models that learned only from the seasons before it, and the study saves no model.

The seasons 2021-22 to 2024-25 also helped to choose the inputs and the settings, so their scores are a check of the
stability and not a clean test. 2025-26 stays the only test season. The study chooses nothing.
"""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from pathlib import Path
from random import Random

import pandas as pd
import psycopg
from psycopg import sql

import queries
from ai.decision.plan_service import PlanService
from ai.decision.substitution_mdp_service import SubstitutionMdpService
from ai.decisions_client import DecisionsClient
from ai.evaluation.decision_backtest import DecisionBacktest, GameTrial, compare_orders, compare_plans, score_search
from ai.evaluation.season_backtest import season_model
from ai.evaluation.season_study import (
    PHASES,
    early_errors,
    line_rule,
    phase_of,
    score_margins,
    score_player_target,
    shifted_rule,
)
from ai.evaluation.validation_study import (
    SeasonLineups,
    SeasonModels,
    season_games,
    season_lineups,
    season_player_model,
)
from ai.ml_client import MlClient
from ai.prediction.box_score_service import BoxScoreService
from ai.prediction.game_players_service import GamePlayersService
from ai.prediction.player_predictor import PlayerPredictor
from ai.prediction.player_reader import PlayerReader
from ai.training.evidence import SEED
from ai.training.fitting import predict
from ai.training.training import ModelVersion, TrainingSpec
from config import (
    DataViewSettings,
    GameDataSchema,
    load_decision_settings,
    load_game_data_schema,
    load_minutes_settings,
    load_rotation_settings,
    load_split_seasons,
    load_substitution_settings,
    load_training_specs,
)
from db import connect, read_frame
from features.player_features import player_feature_dtypes
from preparation.raw_data_repository import RawDataRepository
from preparation.raw_data_service import RawDataService
from settings import load_settings

# A season needs 2 earlier ones with injury reports, which start in 2019-20.
FIRST_SCORED = 2021
MARGIN = "home_margin"
RATING = "diff_elo"
# The plans of the test season are in evidence/decisions.json, with the same rules and the same backtest.
FIRST_GAME, LAST_GAMES = 20, 5
GAMES_PER_TEAM = 4
# The first games that could correct a team, and the games after them.
EARLY_WINDOWS = ((5, 15), (10, 20), (20, 20))
WORKERS = 4
RESULTS = Path(__file__).resolve().parents[1] / "evidence" / "seasons.json"

Game = tuple[str, str]
settings = load_settings()


def spec_of(name: str) -> TrainingSpec:
    return next(spec for spec in load_training_specs(settings.config_file) if spec.name == name)


def margin_rows(conn: psycopg.Connection, ml: MlClient, schema: GameDataSchema, season: int) -> pd.DataFrame:
    """Return the real margin of each game of a season, the predicted one and the one of 2 simple rules."""
    spec = spec_of("game_result")
    model, sigma = season_model(conn, ml, spec, spec.features, schema, season)
    query = "SELECT * FROM game_features WHERE season_start BETWEEN %s AND %s ORDER BY game_date, game_id"
    games = read_frame(conn, queries.SEASON_GAMES, (season,), schema.games).set_index("game_id")
    rows = read_frame(conn, query, (spec.first_season, season), schema.features).dropna(subset=[MARGIN])
    train, scored = rows[rows["season_start"] < season], rows[rows["season_start"] == season]
    played = scored[["home_games_played", "away_games_played"]].min(axis=1)
    return pd.DataFrame(
        {
            "season": season,
            "home_team_id": games.loc[scored["game_id"], "home_team_id"].to_numpy(),
            "away_team_id": games.loc[scored["game_id"], "away_team_id"].to_numpy(),
            "phase": phase_of(played),
            "game_date": scored["game_date"],
            "actual": scored[MARGIN],
            "predicted": predict(ml, model, scored)[:, 0],
            "season_margin": shifted_rule(train, scored, spec.baselines[MARGIN]["column"], MARGIN),
            "team_rating": line_rule(train, scored, RATING, MARGIN),
            "sigma": sigma,
        }
    )


def player_scores(
    conn: psycopg.Connection, ml: MlClient, schema: GameDataSchema, model: ModelVersion, season: int
) -> dict[str, dict]:
    """Return the score of each player target on a season, against the recent form."""
    spec = spec_of("player_performance")
    rules = {target: rule["column"] for target, rule in spec.baselines.items()}
    columns = dict.fromkeys(["season_start", "game_date", *model.features, *rules.values(), *spec.targets])
    query = sql.SQL("SELECT {} FROM player_features WHERE season_start BETWEEN %s AND %s").format(
        sql.SQL(", ").join(sql.Identifier(column) for column in columns)
    )
    rows = read_frame(conn, query, (spec.first_season, season), player_feature_dtypes(schema)).dropna(
        subset=spec.targets
    )
    train, scored = rows[rows["season_start"] < season], rows[rows["season_start"] == season]
    predicted = predict(ml, model.model, scored)
    return {
        target: asdict(
            score_player_target(
                scored[target].to_numpy(),
                predicted[:, place],
                shifted_rule(train, scored, rules[target], target),
                scored["game_date"],
            )
        )
        for place, target in enumerate(spec.targets)
    }


def play(
    model: ModelVersion, lineups: dict[str, float], season: int, games: list[Game]
) -> list[tuple[GameTrial | None, GameTrial | None]]:
    """Score the plan of each game as evaluate.py does: with the players who played, and with the injury report only."""
    config = settings.config_file
    schema = load_game_data_schema(config)
    raw_data = RawDataService(schema, RawDataRepository(settings.data_dir))
    reader = PlayerReader(schema, DataViewSettings(last_season=season), settings.database, raw_data)
    rotation, minutes = load_rotation_settings(config), load_minutes_settings(config)
    decision, order = load_decision_settings(config), load_substitution_settings(config)
    predictor = PlayerPredictor(schema, MlClient(settings.ml_url))
    players = GamePlayersService(reader, predictor, SeasonModels(model), rotation.weights)
    client = DecisionsClient(settings.decisions_url)
    plans = PlanService(rotation, decision, minutes, players, client, SeasonLineups(lineups))
    backtest = DecisionBacktest(
        players,
        BoxScoreService(reader),
        plans,
        SubstitutionMdpService(rotation, order, plans, players, client),
        minutes,
        decision,
        rotation.weights,
        order.persistence,
    )
    return [
        (
            backtest.trial(team_id, game_id, same_players=True),
            backtest.trial(team_id, game_id, same_players=False),
        )
        for team_id, game_id in games
    ]


def plan_scores(
    conn: psycopg.Connection,
    ml: MlClient,
    schema: GameDataSchema,
    model: ModelVersion,
    season: int,
    per_team: int,
) -> tuple[list[GameTrial], list[GameTrial]]:
    """Return the trials of random games of each team: with the players who played, and with the report only."""
    lineups = season_lineups(conn, ml, schema, season)
    teams = season_games(conn, schema, season)
    random = Random(SEED)
    games = [
        (team, game) for team in sorted(teams) for game in random.sample(teams[team][FIRST_GAME:-LAST_GAMES], per_team)
    ]
    random.shuffle(games)
    with ProcessPoolExecutor(WORKERS) as pool:
        jobs = [pool.submit(play, model, lineups, season, games[start::WORKERS]) for start in range(WORKERS)]
        trials = [trial for job in jobs for trial in job.result()]
    return [fair for fair, _ in trials if fair is not None], [blind for _, blind in trials if blind is not None]


def plan_report(fair: list[GameTrial], blind: list[GameTrial]) -> dict:
    return {
        "same_players": asdict(compare_plans(fair, same_players=True)),
        "report_only": asdict(compare_plans(blind, same_players=False)),
        "search": asdict(score_search([*fair, *blind])),
        "orders": asdict(compare_orders(blind)),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--games-per-team", type=int, default=GAMES_PER_TEAM, help="0 leaves the plans out.")
    parser.add_argument("--output", type=Path, default=RESULTS)
    args = parser.parse_args()
    config = settings.config_file
    schema, split = load_game_data_schema(config), load_split_seasons(config)
    ml = MlClient(settings.ml_url)
    margins: list[pd.DataFrame] = []
    results: dict = {"margin": {}, "players": {}, "plans": {}}
    all_fair, all_blind = [], []
    with connect(settings.database) as conn:
        for season in range(FIRST_SCORED, split.test_season + 1):
            margins.append(margin_rows(conn, ml, schema, season))
            model = season_player_model(conn, ml, spec_of("player_performance"), schema, season)
            results["players"][str(season)] = player_scores(conn, ml, schema, model, season)
            if season < split.test_season and args.games_per_team:
                fair, blind = plan_scores(conn, ml, schema, model, season, args.games_per_team)
                results["plans"][str(season)] = plan_report(fair, blind)
                all_fair += fair
                all_blind += blind
            print(f"season {season} done", flush=True)
    if all_fair:
        results["plans"]["earlier seasons"] = plan_report(all_fair, all_blind)

    rows = pd.concat(margins, ignore_index=True)
    earlier = rows[rows["season"] < split.test_season]
    for name, part in {
        **{str(season): of_season for season, of_season in rows.groupby("season")},
        "earlier seasons": earlier,
    }.items():
        phases = {phase: part[part["phase"] == phase] for phase in PHASES}
        results["margin"][name] = {
            "all games": asdict(score_margins(part)),
            **{phase: asdict(score_margins(of_phase)) for phase, of_phase in phases.items()},
        }
    # Only the earlier seasons, because this test could lead to a change of the model.
    results["early_errors"] = [asdict(early_errors(earlier, first, after)) for first, after in EARLY_WINDOWS]
    text = json.dumps(results, indent=2)
    args.output.write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
