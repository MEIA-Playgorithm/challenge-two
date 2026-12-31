"""Study the input diff_missing of the win model, the production of the missing players: evidence/missing_players.json.

Run it from the backend folder: python src/study_missing_players.py. The ML service and the database must run, with the
prepared tables. The study changes no table and no model. Each season is scored by models that saw only earlier seasons.
"""

import json
from collections import defaultdict, deque
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from ai.ml_client import MlClient
from ai.training.evidence import SEED, gap_interval
from ai.training.fitting import fit, predict
from config import load_game_data_schema, load_rotation_settings, load_split_seasons, load_training_specs
from db import connect, read_frame
from features.usual_rotation import NOT_PLAYING, RECENT_GAMES, ROSTER_TEAM_GAMES
from settings import load_settings

NEW = "diff_missing"
# A season needs 2 earlier ones with injury reports, which start in 2019-20.
FIRST_SCORED = 2021
RESULTS = Path(__file__).resolve().parents[1] / "evidence" / "missing_players.json"


@dataclass(frozen=True)
class SeasonScore:
    """The mean absolute error of the margin without diff_missing (now) and with it (new).

    gain is the error saved, with the 95% interval of random draws of game days. star_games are the games where 1 team
    misses its player with the most minutes. The bias is how many points too high the model puts that team.
    """

    games: int
    error_now: float
    error_new: float
    gain: float
    low: float
    high: float
    winners_now: float
    winners_new: float
    star_games: int
    star_bias_now: float
    star_bias_new: float


def missing_differences(
    games: pd.DataFrame, player_games: pd.DataFrame, reports: pd.DataFrame, weights: dict[str, float], min_games: int
) -> pd.DataFrame:
    """Return for each game the recent production of the missing players of the home team minus the away team.

    It follows the rules of the usual rotation: the players whose last game was for the team, the games of earlier days
    and the injury report. star is 1 when only the home team misses its player with the most minutes, and -1 for the away
    team.
    """
    played = player_games[player_games["minutes"] > 0].merge(
        games[["game_id", "game_date", "season_start"]], on="game_id"
    )
    production = sum(weight * played[stat].fillna(0) for stat, weight in weights.items())
    played = played.assign(production=production).sort_values(["game_date", "game_id"])
    out = defaultdict(set)
    absent = reports[reports["status"].isin(NOT_PLAYING)]
    for game_id, team_id, person_id in zip(absent["game_id"], absent["team_id"], absent["person_id"], strict=True):
        out[(game_id, team_id)].add(person_id)
    recent = defaultdict(lambda: deque(maxlen=RECENT_GAMES))
    lineups = defaultdict(lambda: deque(maxlen=ROSTER_TEAM_GAMES))
    last_team = {}

    def missing(game: dict, team_id: str) -> tuple[float, bool]:
        listed = {player for lineup in lineups[team_id] for player in lineup if last_team[player] == team_id}
        means = {
            player: np.mean(recent[(player, game["season_start"])], axis=0)
            for player in listed
            if len(recent[(player, game["season_start"])]) >= min_games
        }
        gone = out[(game["game_id"], team_id)] & means.keys()
        star = max(means, key=lambda player: means[player][0], default=None)
        return float(sum(means[player][1] for player in gone)), star in gone

    rows = []
    box_scores = dict(iter(played.groupby("game_date")))
    for day, of_day in games.sort_values("game_date").groupby("game_date"):
        for game in of_day.to_dict("records"):
            home, home_star = missing(game, game["home_team_id"])
            away, away_star = missing(game, game["away_team_id"])
            rows.append({"game_id": game["game_id"], NEW: home - away, "star": int(home_star) - int(away_star)})
        if day not in box_scores:
            continue
        # A result of this day cannot change the values of another game on this day.
        for row in box_scores[day].itertuples(index=False):
            recent[(row.player_id, row.season_start)].append((row.minutes, row.production))
            last_team[row.player_id] = row.team_id
        for (_, team_id), players in box_scores[day].groupby(["game_id", "team_id"])["player_id"]:
            lineups[team_id].append(set(players))
    return pd.DataFrame(rows)


def score(rows: pd.DataFrame) -> SeasonScore:
    errors = {name: (rows["home_margin"] - rows[name]).to_numpy() for name in ("now", "new")}
    gaps = np.abs(errors["now"]) - np.abs(errors["new"])
    low, high = gap_interval(gaps, rows["game_date"], np.random.default_rng(SEED))
    star = rows["star"].to_numpy()
    hurt = star != 0
    return SeasonScore(
        games=len(rows),
        error_now=float(np.abs(errors["now"]).mean()),
        error_new=float(np.abs(errors["new"]).mean()),
        gain=float(gaps.mean()),
        low=low,
        high=high,
        winners_now=float(((rows["now"] > 0) == (rows["home_margin"] > 0)).mean()),
        winners_new=float(((rows["new"] > 0) == (rows["home_margin"] > 0)).mean()),
        star_games=int(hurt.sum()),
        star_bias_now=float(-(errors["now"] * star)[hurt].mean()),
        star_bias_new=float(-(errors["new"] * star)[hurt].mean()),
    )


def main() -> None:
    settings = load_settings()
    config = settings.config_file
    schema = load_game_data_schema(config)
    split = load_split_seasons(config)
    spec = next(spec for spec in load_training_specs(config) if spec.name == "game_result")
    ml = MlClient(settings.ml_url)
    seasons = (spec.first_season, split.test_season)
    of_games = "SELECT t.* FROM {} t JOIN games g USING (game_id) WHERE g.season_start BETWEEN %s AND %s"
    with connect(settings.database) as conn:
        games = read_frame(conn, "SELECT * FROM games WHERE season_start BETWEEN %s AND %s", seasons, schema.games)
        box_scores = read_frame(conn, of_games.format("player_games"), seasons, schema.player_games)
        reports = read_frame(conn, of_games.format("injury_reports"), seasons, schema.injury_reports)
        stored = read_frame(conn, of_games.format("game_features"), seasons, schema.features)
    weights = load_rotation_settings(config).weights
    values = missing_differences(games, box_scores, reports, weights, schema.player_min_games)
    # The model had this input from version 4 to version 5. Now 1 value for each player holds the 3 inputs of the squad
    # (src/study_player_value.py), so the study puts the usual rotation of that time back.
    before = [feature for feature in spec.features or [] if feature != "diff_lineup_value"] + ["diff_plan"]
    rows = (
        stored.drop(columns=NEW, errors="ignore")
        .merge(values, on="game_id", validate="one_to_one")
        .dropna(subset=spec.targets)
    )

    parts, coefficients = [], {}
    for season in range(FIRST_SCORED, split.test_season + 1):
        train, scored = rows[rows["season_start"] < season], rows[rows["season_start"] == season]
        predictions = {}
        for name, features in {"now": before, "new": [*before, NEW]}.items():
            model = fit(ml, spec.algorithm, features, spec.targets, train)
            predictions[name] = predict(ml, model, scored)[:, 0]
            weight = dict(zip(features, model["coefficients"][0], strict=True))
            coefficients[f"{season} {name}"] = {key: weight[key] for key in ("diff_plan", NEW) if key in weight}
        parts.append(scored.assign(**predictions))
    scored = pd.concat(parts)
    earlier = scored[scored["season_start"] < split.test_season]
    results = {
        "seasons": {str(season): asdict(score(of_season)) for season, of_season in scored.groupby("season_start")},
        "before the test season": asdict(score(earlier)),
        "coefficients": coefficients,
    }
    text = json.dumps(results, indent=2)
    RESULTS.write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
