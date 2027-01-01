"""Study the rest nights and the plan without a player on real games, and save evidence/rest_nights.json.

Run it from the backend folder: python src/study_rest.py. The ML service, the decisions service and the database must
run, with trained models. The study chooses no setting. It scores the nights and the plan B on 2025-26, and the price of
an absence on each season since 2021-22, with models that saw only earlier seasons.
"""

import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, is_dataclass
from pathlib import Path

import pandas as pd

from ai.evaluation.rest_study import (
    ABSENCE_INPUTS,
    RepairTrial,
    RestTrial,
    absence_differences,
    repair_trials,
    rest_trial,
    score_absences,
    score_factor,
    score_repair,
    score_rest,
)
from ai.evaluation.season_backtest import season_model
from ai.ml_client import MlClient
from ai.training.fitting import predict
from ai.training.play_classifier import CHANCE_TYPES
from config import load_game_data_schema, load_minutes_settings, load_rotation_settings, load_training_specs
from db import connect, read_frame
from evaluate import GOAL_GAMES, GOAL_WINS, Game, sample_games
from main import app, settings

WORKERS = 3
# The best 2 players rest 1 night each. With 3, the habit of the back-to-back would break the limit of 2 on a night.
RESTING = 2
FIRST_REPORTS = 2019
# A season needs 2 earlier ones: 1 to fit the model and 1 for the spread of its errors.
ABSENCE_SEASONS = {"2021-22 to 2024-25": range(2021, 2025), "2025-26": range(2025, 2026)}
RESULTS = Path(__file__).resolve().parents[1] / "evidence" / "rest_nights.json"


def rest(game: Game) -> RestTrial | None:
    return rest_trial(app.state.rest_service, *game, GOAL_GAMES, GOAL_WINS, RESTING)


def repairs(game: Game) -> list[RepairTrial]:
    state = app.state
    config = settings.config_file
    minutes, weights = load_minutes_settings(config), load_rotation_settings(config).weights
    services = (state.game_players_service, state.box_score_service, state.plan_service)
    return repair_trials(*services, minutes, weights, game)


def absence_margins() -> pd.DataFrame:
    """Return the first game of each absence of a best player, with the margins of the model with and without him."""
    config = settings.config_file
    schema = load_game_data_schema(config)
    spec = next(spec for spec in load_training_specs(config) if spec.name == "game_result")
    features = list(spec.features or [])
    ml = MlClient(settings.ml_url)
    seasons = (FIRST_REPORTS, max(ABSENCE_SEASONS["2025-26"]))
    of_games = "SELECT t.* FROM {} t JOIN games g USING (game_id) WHERE g.season_start BETWEEN %s AND %s"
    with connect(settings.database) as conn:
        games = read_frame(conn, "SELECT * FROM games WHERE season_start BETWEEN %s AND %s", seasons, schema.games)
        box_scores = read_frame(conn, of_games.format("player_games"), seasons, schema.player_games)
        reports = read_frame(conn, of_games.format("injury_reports"), seasons, schema.injury_reports)
        chances = read_frame(conn, of_games.format("play_chances"), seasons, CHANCE_TYPES)
        stored = read_frame(conn, of_games.format("game_features"), seasons, schema.features).set_index("game_id")
        weights = load_rotation_settings(config).weights
        rows = absence_differences(games, box_scores, reports, chances, weights, schema).join(stored, on="game_id")
        parts = []
        for season in (season for part in ABSENCE_SEASONS.values() for season in part):
            model, _ = season_model(conn, ml, spec, features, schema, season)
            of_season = rows[rows["season_start"] == season].dropna(subset=spec.targets)
            sign = of_season["home"].map({True: 1, False: -1})
            margins = {}
            for case in ("with", "without"):
                changed = of_season.assign(**{column: of_season[f"{column}_{case}"] for column in ABSENCE_INPUTS})
                margins[f"margin_{case}"] = sign * predict(ml, model, changed)[:, 0]
            parts.append(of_season.assign(margin=sign * of_season["home_margin"], **margins))
    return pd.concat(parts)


def plain(value: object) -> object:
    """Turn a dataclass inside the results into a dict, for the JSON file."""
    if is_dataclass(value) and not isinstance(value, type):
        return asdict(value)
    raise TypeError(value)


def main() -> None:
    games = sample_games()
    with ProcessPoolExecutor(WORKERS) as pool:
        rest_rows = [trial for trial in pool.map(rest, games) if trial]
        repair_rows = [trial for trials in pool.map(repairs, games) for trial in trials]
    absences = absence_margins()
    parts = {name: absences[absences["season_start"].isin(seasons)] for name, seasons in ABSENCE_SEASONS.items()}
    results = {
        "goal": {"games": GOAL_GAMES, "wins": GOAL_WINS},
        "resting": RESTING,
        "rest": score_rest(rest_rows),
        "plan_b": score_repair(repair_rows),
        "best_player_out": {
            name: {"all": score_absences(rows), "no_other_regular_out": score_absences(rows[rows["others_out"] == 0])}
            for name, rows in parts.items()
        },
        "price_factor": score_factor(*parts.values()),
    }
    text = json.dumps(results, indent=2, default=plain)
    RESULTS.write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
