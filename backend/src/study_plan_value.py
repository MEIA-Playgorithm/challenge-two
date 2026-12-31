"""Study how much the value of the players should count in the plan, and save evidence/plan_value.json.

Run it from the backend folder: python src/study_plan_value.py. The ML service, the decisions service and the database
must run, with prepared tables. Each plan uses the players of the day before the game, as in the app. The seasons to
2024-25 chose the weight. 2025-26 is only a check of the chosen one. The study changes no table and no model. See
docs/GAME_PLAN.md.
"""

import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, replace
from datetime import date
from pathlib import Path
from random import Random

import numpy as np

from ai.decision.plan_score_service import plan_change
from ai.decision.plan_service import PlanService
from ai.decision.planning import PlanRequest
from ai.decisions_client import DecisionsClient
from ai.evaluation.decision_backtest import difference
from ai.evaluation.real_value import PRIOR_MINUTES, minutes_value, real_rates, scaled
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
    load_split_seasons,
    load_training_specs,
)
from db import connect
from preparation.raw_data_repository import RawDataRepository
from preparation.raw_data_service import RawDataService
from settings import load_settings

WEIGHTS = (0.0, 1.0, 2.0, 4.0, 8.0, 16.0, 32.0)
SEASONS = (2022, 2023, 2024)
# The first games of a season say little about the players, so the sample starts after them.
FIRST_GAME = 20
GAMES_PER_TEAM = 4
WORKERS = 4
# A plan this far below the usual rotation contradicts the win chance that the coach saw before it.
WORSE = -0.5
RESULTS = Path(__file__).resolve().parents[1] / "evidence" / "plan_value.json"

Game = tuple[str, str]
settings = load_settings()


@dataclass(frozen=True)
class WeightTrial:
    """The plan of 1 game with 1 weight. value is against the usual rotation, in points of lineup value.

    production and plus_minus use the real rates of the players in the game, against the real minutes of the coach.
    """

    day: date
    value: float
    production: float
    plus_minus: float
    minutes_mae: float


def play(
    model: ModelVersion, lineups: dict[str, float], season: int, games: list[Game]
) -> list[dict[float, WeightTrial]]:
    """Plan these games with each weight. It runs in its own process."""
    config = settings.config_file
    schema = load_game_data_schema(config)
    raw_data = RawDataService(schema, RawDataRepository(settings.data_dir))
    reader = PlayerReader(schema, DataViewSettings(last_season=season), settings.database, raw_data)
    rotation = load_rotation_settings(config)
    predictor = PlayerPredictor(schema, MlClient(settings.ml_url))
    players = GamePlayersService(reader, predictor, SeasonModels(model), rotation.weights)
    box_scores = BoxScoreService(reader)
    decision = load_decision_settings(config)
    plans = {
        weight: PlanService(
            rotation,
            replace(decision, margin_weight=weight),
            load_minutes_settings(config),
            players,
            DecisionsClient(settings.decisions_url),
            SeasonLineups(lineups),
        )
        for weight in WEIGHTS
    }
    found = []
    for team, game in games:
        listed = players.players(team, game)
        lines = [line for line in box_scores.box_score(team, game).players if line.played]
        real = {line.player_id: line.minutes for line in lines}
        rates = real_rates(listed, box_scores.box_score(team, game), rotation.weights)
        # A planned player who did not play gives nothing. A few minutes say little about the plus-minus of a player.
        rates = {player: rate if player in real else 0.0 for player, rate in rates.items()}
        impact = {line.player_id: (line.plus_minus or 0) / (line.minutes + PRIOR_MINUTES) for line in lines}
        coach = scaled(real)
        trials = {}
        for weight, service in plans.items():
            result = service.plan_with(listed, PlanRequest())
            change = plan_change(listed, result)
            if result.plan is None or change is None:
                break
            planned = {item.player_id: float(item.minutes) for item in result.plan.minutes}
            trials[weight] = WeightTrial(
                day=listed.date,
                value=change.value,
                production=minutes_value(planned, rates) - minutes_value(coach, rates),
                plus_minus=sum(
                    impact.get(p, 0.0) * (planned.get(p, 0.0) - coach.get(p, 0.0))
                    for p in planned.keys() | coach.keys()
                ),
                minutes_mae=float(
                    np.mean([abs(planned.get(p, 0.0) - coach.get(p, 0.0)) for p in planned.keys() | coach.keys()])
                ),
            )
        if len(trials) == len(plans):
            found.append(trials)
    return found


def season_trials(ml: MlClient, season: int) -> list[dict[float, WeightTrial]]:
    """Plan random games of each team in this season, with player models of the earlier seasons."""
    config = settings.config_file
    schema = load_game_data_schema(config)
    spec = next(spec for spec in load_training_specs(config) if spec.name == "player_performance")
    with connect(settings.database) as conn:
        model = season_player_model(conn, ml, spec, schema, season)
        lineups = season_lineups(conn, ml, schema, season)
        teams = season_games(conn, schema, season)
    random = Random(SEED)
    games = [(team, game) for team in sorted(teams) for game in random.sample(teams[team][FIRST_GAME:], GAMES_PER_TEAM)]
    with ProcessPoolExecutor(WORKERS) as pool:
        jobs = [pool.submit(play, model, lineups, season, games[start::WORKERS]) for start in range(WORKERS)]
        return [game for job in jobs for game in job.result()]


def summary(games: list[dict[float, WeightTrial]]) -> list[dict[str, object]]:
    """Return the means of each weight. Each change is against weight 0."""
    days = [trials[0.0].day for trials in games]
    rows: list[dict[str, object]] = []
    for weight in WEIGHTS:
        used = [trials[weight] for trials in games]
        base = [trials[0.0] for trials in games]
        rows.append(
            {
                "weight": weight,
                "games": len(games),
                "value": float(np.mean([trial.value for trial in used])),
                "share_worse": float(np.mean([trial.value < WORSE for trial in used])),
                "worst": min(trial.value for trial in used),
                "production": asdict(difference([trial.production for trial in used], days)),
                "production_change": asdict(
                    difference([a.production - b.production for a, b in zip(used, base, strict=True)], days)
                ),
                "plus_minus_change": asdict(
                    difference([a.plus_minus - b.plus_minus for a, b in zip(used, base, strict=True)], days)
                ),
                "minutes_mae": float(np.mean([trial.minutes_mae for trial in used])),
            }
        )
    return rows


def main() -> None:
    ml = MlClient(settings.ml_url)
    test_season = load_split_seasons(settings.config_file).test_season
    trials = {season: season_trials(ml, season) for season in (*SEASONS, test_season)}
    earlier = [game for season in SEASONS for game in trials[season]]
    results = {
        "2022-23 to 2024-25": summary(earlier),
        "by season": {str(season): summary(trials[season]) for season in SEASONS},
        "2025-26": summary(trials[test_season]),
    }
    RESULTS.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    for row in summary(earlier):
        print(json.dumps(row))


if __name__ == "__main__":
    main()
