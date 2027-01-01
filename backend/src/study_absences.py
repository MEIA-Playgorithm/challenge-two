"""Study the rule for the players who are absent without an injury report, and save evidence/absences.json.

Run it from the backend folder: python src/study_absences.py. The ML service, the decisions service and the database
must run. The seasons before 2024-25 choose the rule and 2024-25 checks it. The study fits its own models on earlier
seasons and saves none of them.
"""

import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from pathlib import Path
from random import Random

from ai.decision.plan_service import PlanService
from ai.decisions_client import DecisionsClient
from ai.evaluation.absence_study import NO_RULE, RuleTrial, attendance, rule_trials, score_rules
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
from ai.training.training import ModelVersion
from config import (
    DataViewSettings,
    load_decision_settings,
    load_game_data_schema,
    load_minutes_settings,
    load_rotation_settings,
    load_training_specs,
)
from db import connect, read_frame
from preparation.raw_data_repository import RawDataRepository
from preparation.raw_data_service import RawDataService
from settings import load_settings

# The seasons of the attendance: the first ones choose the rule.
SEASONS = {"2020-21 to 2023-24": (2020, 2023), "2024-25": (2024, 2024)}
PLAN_SEASONS = (2023, 2024)
RULES = (NO_RULE, 5, 4, 3, 2, 1)
FIRST_GAME = 20
GAMES_PER_TEAM = 6
WORKERS = 4
RESULTS = Path(__file__).resolve().parents[1] / "evidence" / "absences.json"

settings = load_settings()


def play(
    model: ModelVersion, lineups: dict[str, float], season: int, games: list[tuple[str, str]]
) -> list[list[RuleTrial] | None]:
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
    return [rule_trials(players, BoxScoreService(reader), plans, rotation.weights, game, RULES) for game in games]


def main() -> None:
    config = settings.config_file
    schema = load_game_data_schema(config)
    ml = MlClient(settings.ml_url)
    spec = next(spec for spec in load_training_specs(config) if spec.name == "player_performance")
    results: dict = {"attendance": {}, "plans": {}}
    with connect(settings.database) as conn:
        for name, seasons in SEASONS.items():
            games = read_frame(conn, "SELECT * FROM games WHERE season_start BETWEEN %s AND %s", seasons, schema.games)
            of_games = "SELECT t.* FROM {} t JOIN games g USING (game_id) WHERE g.season_start BETWEEN %s AND %s"
            box_scores = read_frame(conn, of_games.format("player_games"), seasons, schema.player_games)
            reports = read_frame(conn, of_games.format("injury_reports"), seasons, schema.injury_reports)
            results["attendance"][name] = [asdict(row) for row in attendance(games, box_scores, reports)]
        for season in PLAN_SEASONS:
            model = season_player_model(conn, ml, spec, schema, season)
            lineups = season_lineups(conn, ml, schema, season)
            teams = season_games(conn, schema, season)
            random = Random(SEED)
            sample = [
                (team, game)
                for team in sorted(teams)
                for game in random.sample(teams[team][FIRST_GAME:], GAMES_PER_TEAM)
            ]
            with ProcessPoolExecutor(WORKERS) as pool:
                jobs = [pool.submit(play, model, lineups, season, sample[i::WORKERS]) for i in range(WORKERS)]
                trials = [game for job in jobs for game in job.result() if game is not None]
            results["plans"][str(season)] = [asdict(row) for row in score_rules(trials, RULES)]
    RESULTS.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
