"""Study the settings of the plan on the validation season (2024-25) and save the results.

Run it from the backend folder: python src/study_plans.py. The ML service, the decisions service and the database must
run. The study fits its own models on earlier seasons and saves none of them. --problems also writes the plans as
problems for scripts/compare_solvers.py and scripts/study_search_methods.py. --season then takes them from another season.
"""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, replace
from pathlib import Path
from random import Random

from dotenv import load_dotenv

from ai.decisions_client import DecisionsClient
from ai.evaluation.validation_study import (
    PlanShape,
    StudyPlan,
    ValidationStudy,
    mean_shape,
    score_settings,
    season_games,
    season_lineups,
    season_player_model,
)
from ai.ml_client import MlClient
from ai.prediction.player_predictor import PlayerPredictor
from ai.prediction.player_reader import PlayerReader
from ai.training.evidence import SEED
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
from db import connect
from preparation.raw_data_repository import RawDataRepository
from preparation.raw_data_service import RawDataService
from settings import load_settings

# The first games of a season say little about the players, so the sample starts after them.
FIRST_GAME = 20
GAMES_PER_TEAM = 4
WORKERS = 4
# The value that the app uses is in each list.
SETTINGS = {
    "lineup_weight": (0.0, 0.5, 1.0, 2.0),
    "minutes_change_cost": (0.0125, 0.025, 0.05, 0.1),
    "starter_bonus": (0.0, 0.05, 0.1),
}
# The most players and the most minutes of a player, for the solver problems. They go from easy to tight.
PROBLEM_LIMITS = ((7, 36), (8, 36), (10, 28), (10, 36), (12, 36))
PROBLEM_GAMES = 60
RESULTS = Path(__file__).resolve().parents[1] / "evidence" / "plan_settings.json"

Game = tuple[str, str]

load_dotenv()
settings = load_settings()


def build_study(model: ModelVersion, lineups: dict[str, float], season: int) -> ValidationStudy:
    config = settings.config_file
    schema = load_game_data_schema(config)
    raw_data = RawDataService(schema, RawDataRepository(settings.data_dir))
    return ValidationStudy(
        PlayerReader(schema, DataViewSettings(last_season=season), settings.database, raw_data),
        PlayerPredictor(schema, MlClient(settings.ml_url)),
        model,
        lineups,
        load_rotation_settings(config),
        load_decision_settings(config),
        load_minutes_settings(config),
        DecisionsClient(settings.decisions_url),
    )


def play(
    model: ModelVersion, lineups: dict[str, float], season: int, games: list[Game]
) -> list[tuple[list[StudyPlan], PlanShape] | None]:
    study = build_study(model, lineups, season)
    return [study.game(team_id, game_id, SETTINGS) for team_id, game_id in games]


def problems(model: ModelVersion, lineups: dict[str, float], season: int, games: list[Game]) -> list[dict]:
    study = build_study(model, lineups, season)
    minutes = load_minutes_settings(settings.config_file)
    found = []
    for team_id, game_id in games:
        for players, most in PROBLEM_LIMITS:
            limits = replace(minutes, max_player=most, max_tired=min(minutes.max_tired, most))
            problem = study.problem(team_id, game_id, limits, players)
            if problem:
                found.append({"team_id": team_id, "game_id": game_id, "players": players, "most": most, **problem})
    return found


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--problems", type=Path, help="Write the solver problems to this JSON file.")
    parser.add_argument("--season", type=int, help="The season of the problems, for example 2023 for 2023-24.")
    args = parser.parse_args()
    if args.season and not args.problems:
        parser.error("--season works only with --problems")
    config = settings.config_file
    schema = load_game_data_schema(config)
    season = args.season or load_split_seasons(config).validation_season
    ml = MlClient(settings.ml_url)
    spec = next(spec for spec in load_training_specs(config) if spec.name == "player_performance")
    with connect(settings.database) as conn:
        model = season_player_model(conn, ml, spec, schema, season)
        lineups = season_lineups(conn, ml, schema, season)
        teams = season_games(conn, schema, season)
    random = Random(SEED)
    games = [(team, game) for team in sorted(teams) for game in random.sample(teams[team][FIRST_GAME:], GAMES_PER_TEAM)]
    random.shuffle(games)

    parts = [games[start::WORKERS] for start in range(WORKERS)]
    with ProcessPoolExecutor(WORKERS) as pool:
        if args.problems:
            sample = [games[:PROBLEM_GAMES][start::WORKERS] for start in range(WORKERS)]
            work = [pool.submit(problems, model, lineups, season, part) for part in sample]
            found = [problem for job in work for problem in job.result()]
            args.problems.write_text(json.dumps(found), encoding="utf-8")
            print(f"{len(found)} problems in {args.problems}")
            return
        jobs = [pool.submit(play, model, lineups, season, part) for part in parts]
        played = [game for job in jobs for game in job.result() if game is not None]

    decision = load_decision_settings(config)
    used = asdict(decision)
    plans = [plans for plans, _ in played]
    chosen = [
        next(p for p in game if p.setting == "lineup_weight" and p.value == decision.lineup_weight) for game in plans
    ]
    results = {
        "season": season,
        "games": len(played),
        "settings": [asdict(entry) for entry in score_settings(plans, lambda name: used[name])],
        "shapes": {
            "plan": mean_shape([plan.shape for plan in chosen]),
            "coach": mean_shape([shape for _, shape in played]),
        },
    }
    RESULTS.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
