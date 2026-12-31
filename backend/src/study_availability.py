"""Study which players the app should count on, and save evidence/availability.json. See docs/AVAILABILITY.md.

Run it from the backend folder: python src/study_availability.py. The database, the ML service and the decisions
service must run, with prepared tables. The study compares the rule of the app before the classifier (the report, then 2
missed games) with each limit on the chance to play, in 2 places: the win model and the plan of a game. The seasons to
2024-25 chose the limit. 2025-26 is only a check of the chosen one. The study changes no table and no model.
"""

import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from pathlib import Path
from random import Random

import numpy as np
import pandas as pd

from ai.decision.plan_service import PlanService
from ai.decisions_client import DecisionsClient
from ai.evaluation.availability_study import RULE, Choice, ChoiceTrial, by_chance, by_rule, choice_trials, score_choices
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
from ai.training.play_classifier import CHANCE_TYPES, read_play_rows
from ai.training.training import ModelVersion
from config import (
    DataViewSettings,
    load_decision_settings,
    load_game_data_schema,
    load_minutes_settings,
    load_rotation_settings,
    load_split_seasons,
    load_training_specs,
)
from db import connect, read_frame
from features.usual_rotation import ABSENT_GAMES, NOT_PLAYING, PLAY_CHANCE
from preparation.raw_data_repository import RawDataRepository
from preparation.raw_data_service import RawDataService
from settings import load_settings
from study_player_value import NEW, PARTS, gain, listed_players, read_tables, rolling, value_differences

FIRST_SEASON = 2019
MODEL_SEASONS = range(2021, 2025)
PLAN_SEASONS = (2022, 2023, 2024)
LIMITS = (0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9)
FIRST_GAME = 20
GAMES_PER_TEAM = 4
WORKERS = 4
RESULTS = Path(__file__).resolve().parents[1] / "evidence" / "availability.json"

Game = tuple[str, str]
settings = load_settings()


def choices(limits: tuple[float, ...]) -> dict[str, Choice]:
    return {RULE: by_rule, **{f"chance_{limit}": by_chance(limit) for limit in limits}}


def chances_of(rows: pd.DataFrame) -> dict[Game, dict[str, float]]:
    """Return the chance of each player of each game of each team."""
    found: dict[Game, dict[str, float]] = {}
    for team, game, player, chance in zip(
        rows["team_id"], rows["game_id"], rows["player_id"], rows["chance"], strict=True
    ):
        found.setdefault((team, game), {})[player] = chance
    return found


def play(
    model: ModelVersion, lineups: dict[str, float], season: int, games: list[tuple[Game, dict[str, float]]]
) -> list[dict[str, ChoiceTrial] | None]:
    """Plan these games with each limit. It runs in its own process."""
    config = settings.config_file
    schema = load_game_data_schema(config)
    raw_data = RawDataService(schema, RawDataRepository(settings.data_dir))
    reader = PlayerReader(schema, DataViewSettings(last_season=season), settings.database, raw_data)
    rotation = load_rotation_settings(config)
    predictor = PlayerPredictor(schema, MlClient(settings.ml_url))
    players = GamePlayersService(reader, predictor, SeasonModels(model), rotation.weights)
    plans = PlanService(
        rotation,
        load_decision_settings(config),
        load_minutes_settings(config),
        players,
        DecisionsClient(settings.decisions_url),
        SeasonLineups(lineups),
    )
    services = (players, BoxScoreService(reader), plans)
    limits = LIMITS if season in PLAN_SEASONS else (PLAY_CHANCE,)
    return [choice_trials(services, rotation.weights, game, chances, choices(limits)) for game, chances in games]


def season_trials(ml: MlClient, chances: pd.DataFrame, season: int) -> list[dict[str, ChoiceTrial]]:
    """Plan random games of each team in this season, with player models of the earlier seasons."""
    config = settings.config_file
    schema = load_game_data_schema(config)
    spec = next(spec for spec in load_training_specs(config) if spec.name == "player_performance")
    with connect(settings.database) as conn:
        model = season_player_model(conn, ml, spec, schema, season)
        lineups = season_lineups(conn, ml, schema, season)
        teams = season_games(conn, schema, season)
    random = Random(SEED)
    sample = [
        (team, game) for team in sorted(teams) for game in random.sample(teams[team][FIRST_GAME:], GAMES_PER_TEAM)
    ]
    of_game = chances_of(chances[chances["game_id"].isin([game for _, game in sample])])
    work = [(game, of_game[game]) for game in sample]
    with ProcessPoolExecutor(WORKERS) as pool:
        jobs = [pool.submit(play, model, lineups, season, work[start::WORKERS]) for start in range(WORKERS)]
        return [game for job in jobs for game in job.result() if game is not None]


def model_scores(ml: MlClient, chances: pd.DataFrame, statuses: pd.DataFrame, test_season: int) -> dict:
    """Score the win model with the value of the players that each rule counts on, against the report alone."""
    config = settings.config_file
    schema = load_game_data_schema(config)
    spec = next(spec for spec in load_training_specs(config) if spec.name == "game_result")
    games, box_scores, reports, stored = read_tables(schema, FIRST_SEASON - 1, test_season)
    keys = ["game_id", "team_id", "player_id"]
    listed = (
        listed_players(games, box_scores, reports, FIRST_SEASON)
        .merge(statuses[[*keys, "status", "missed_games"]], on=keys, how="left")
        .merge(chances[[*keys, "chance"]], on=keys, how="left")
    )
    reported = listed["status"].isin(NOT_PLAYING)
    by_the_rule = reported | (listed["status"].isna() & (listed["missed_games"] >= ABSENT_GAMES))
    out = {"report": reported, RULE: by_the_rule}
    for limit in LIMITS:
        # A player with no chance (the first season has none) follows the rule.
        below = (listed["chance"] < limit) | listed["status"].eq("Out")
        out[f"chance_{limit}"] = below.where(listed["chance"].notna(), by_the_rule)
    rows = stored[stored["season_start"] >= FIRST_SEASON].dropna(subset=spec.targets).set_index("game_id")
    chosen = f"chance_{PLAY_CHANCE}"
    parts = {"2021-22 to 2024-25": (MODEL_SEASONS, list(out)), "2025-26": ([test_season], ["report", RULE, chosen])}
    results = {}
    for part, (seasons, names) in parts.items():
        scored = {}
        for name in names:
            valued = rows.assign(**{NEW: value_differences(listed[~out[name]], PARTS).reindex(rows.index)})
            scored[name] = pd.concat([rolling(ml, spec, valued, list(spec.features), season) for season in seasons])
        of_part = rows.loc[scored["report"].index]
        won = of_part["home_margin"] > 0
        errors = {name: (of_part["home_margin"] - rows_["margin"]).abs() for name, rows_ in scored.items()}
        losses = {name: -np.log(rows_["chance"].where(won, 1 - rows_["chance"])) for name, rows_ in scored.items()}
        results[part] = {
            name: {
                "games": len(of_part),
                "margin_mae": float(errors[name].mean()),
                "log_loss": float(losses[name].mean()),
                "winners": float(((scored[name]["margin"] > 0) == won).mean()),
                "error_saved": gain(errors["report"], errors[name], of_part["game_date"]),
                "log_loss_saved": gain(losses["report"], losses[name], of_part["game_date"]),
            }
            for name in names
        }
    return results


def main() -> None:
    schema = load_game_data_schema(settings.config_file)
    test_season = load_split_seasons(settings.config_file).test_season
    ml = MlClient(settings.ml_url)
    with connect(settings.database) as conn:
        chances = read_frame(conn, "SELECT * FROM play_chances", None, CHANCE_TYPES)
        statuses = read_play_rows(conn, schema, (FIRST_SEASON, test_season))
    results = {"limit": PLAY_CHANCE, "win_model": model_scores(ml, chances, statuses, test_season), "plans": {}}
    earlier = []
    for season in (*PLAN_SEASONS, test_season):
        trials = season_trials(ml, chances, season)
        results["plans"][str(season)] = [asdict(score) for score in score_choices(trials)]
        if season != test_season:
            earlier += trials
        print(f"{season}: {len(trials)} games", flush=True)
    results["plans"]["2022 to 2024"] = [asdict(score) for score in score_choices(earlier)]
    RESULTS.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
