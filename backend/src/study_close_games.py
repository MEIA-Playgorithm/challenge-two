"""Study if the plan beats the real coach only because he rests his stars in decided games.

Run it from the backend folder: python src/study_close_games.py. The database, the ML service and the decisions service
must run, with trained models. The study plans random games of the test season with the players who played, and splits
the gain of the plan by the final margin. It chooses no setting and saves evidence/close_games.json. See
docs/DECISION_EVALUATION.md.
"""

import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path
from random import Random

import numpy as np

from ai.decision.planning import PlanRequest
from ai.evaluation.decision_backtest import as_played, difference
from ai.evaluation.evaluation import Difference
from ai.evaluation.real_value import PRIOR_MINUTES, minutes_value, real_rates, scaled
from ai.training.evidence import SEED
from config import load_rotation_settings
from evaluate import FIRST_GAME, WORKERS, Game, first_team_id
from main import app, settings

# The close games are 1 in 4, and 4 games for each team gave only 24 of them.
GAMES_PER_TEAM = 10
STARS = 5
# The final margin of each group, in points: from, to.
GROUPS = {"all games": (0, 200), "within 5 points": (0, 5), "6 to 14 points": (6, 14), "15 points or more": (15, 200)}
RESULTS = Path(__file__).resolve().parents[1] / "evidence" / "close_games.json"


@dataclass(frozen=True)
class CoachTrial:
    """A game: its final margin, the plan minus the coach, and the minutes of the 5 usual best players.

    gain uses the rates of real_value.py. gain_no_forecast uses only the real production per minute.
    """

    day: date
    margin: int
    gain: float
    gain_no_forecast: float
    stars_plan: float
    stars_coach: float


@dataclass(frozen=True)
class MarginGroup:
    name: str
    games: int
    gain: Difference
    gain_no_forecast: Difference
    ahead: float
    stars_plan: float
    stars_coach: float


def sample_games() -> list[Game]:
    random = Random(SEED)
    season = app.state.season_service
    return [
        (team_id, game.game_id)
        for team_id in sorted(season.team_season(first_team_id()).teams)
        for game in random.sample(season.team_season(team_id).games[FIRST_GAME:], GAMES_PER_TEAM)
    ]


def play(team_id: str, game_id: str) -> CoachTrial | None:
    """Plan a game with the players who played. A game with a player who has no forecast has no fair plan."""
    game = next(item for item in app.state.season_service.team_season(team_id).games if item.game_id == game_id)
    box_score = app.state.box_score_service.box_score(team_id, game_id)
    players = as_played(app.state.game_players_service.players(team_id, game_id), box_score)
    result = app.state.plan_service.plan_with(
        players, PlanRequest(locks={player.player_id: "out" for player in players.players if not player.availability})
    )
    real = scaled({line.player_id: line.minutes for line in box_score.players if line.played})
    if result.plan is None or not real.keys() <= {player.player_id for player in result.players}:
        return None
    planned = {item.player_id: float(item.minutes) for item in result.plan.minutes}
    weights = load_rotation_settings(settings.config_file).weights
    # A planned player with no real second has no rate of his own. He keeps the one with the forecast.
    mixed = real_rates(players, box_score, weights, PRIOR_MINUTES)
    alone = mixed | {k: v for k, v in real_rates(players, box_score, weights, 0).items() if k in real}
    stars = sorted(result.players, key=lambda player: -player.predicted_minutes)[:STARS]
    return CoachTrial(
        day=players.date,
        margin=abs(game.team_score - game.opponent_score),
        gain=minutes_value(planned, mixed) - minutes_value(real, mixed),
        gain_no_forecast=minutes_value(planned, alone) - minutes_value(real, alone),
        stars_plan=sum(planned.get(player.player_id, 0.0) for player in stars),
        stars_coach=sum(real.get(player.player_id, 0.0) for player in stars),
    )


def play_games(games: list[Game]) -> list[CoachTrial | None]:
    return [play(*game) for game in games]


def group(name: str, trials: list[CoachTrial]) -> MarginGroup:
    days = [trial.day for trial in trials]
    return MarginGroup(
        name=name,
        games=len(trials),
        gain=difference([trial.gain for trial in trials], days),
        gain_no_forecast=difference([trial.gain_no_forecast for trial in trials], days),
        ahead=float(np.mean([trial.gain > 0 for trial in trials])),
        stars_plan=float(np.mean([trial.stars_plan for trial in trials])),
        stars_coach=float(np.mean([trial.stars_coach for trial in trials])),
    )


def main() -> None:
    games = sample_games()
    with ProcessPoolExecutor(WORKERS) as pool:
        parts = pool.map(play_games, [games[start::WORKERS] for start in range(WORKERS)])
        trials = [trial for part in parts for trial in part if trial is not None]
    groups = [
        asdict(group(name, [trial for trial in trials if low <= trial.margin <= high]))
        for name, (low, high) in GROUPS.items()
    ]
    RESULTS.write_text(json.dumps({"season": 2025, "groups": groups}, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(groups, indent=1))


if __name__ == "__main__":
    main()
