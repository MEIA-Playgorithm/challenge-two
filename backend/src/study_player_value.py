"""Study the value of a player, the input diff_lineup_value of the win model, and save evidence/player_value.json.

Run it from the backend folder: python src/study_player_value.py. The ML service and the database must run, with the
prepared tables. The study changes no table and no model. Each season is scored by models that saw only earlier seasons.
The seasons to 2024-25 chose the value. 2025-26 is only a check.
"""

import json
from collections import defaultdict, deque
from pathlib import Path
from statistics import NormalDist

import numpy as np
import pandas as pd

from ai.evaluation.rest_study import star_absences
from ai.ml_client import MlClient
from ai.training.evidence import SEED, gap_interval
from ai.training.fitting import fit, predict
from ai.training.training import TrainingSpec
from config import (
    GameDataSchema,
    load_game_data_schema,
    load_rotation_settings,
    load_split_seasons,
    load_training_specs,
)
from db import connect, read_frame
from features.opening_squads import TeamLists, opening_squads
from features.player_value import PlayerTotals, game_scores, usual_value, value_parts
from features.usual_rotation import NOT_PLAYING, RECENT_GAMES, add_plan_differences, difference
from settings import load_settings

NEW = "diff_lineup_value"
OLD = ["diff_plan", "diff_missing", "diff_impact"]
# The other inputs of the win model when this study was made. The app now needs 3 of them (study_win_inputs.py).
CONTEXT = [
    "diff_season_margin",
    "diff_last5_margin",
    "diff_last10_margin",
    "diff_previous_win",
    "diff_previous_margin",
    "diff_opponent_adjusted_margin",
    "home_games_played",
    "away_games_played",
    "home_rest_days",
    "away_rest_days",
    "home_back_to_back",
    "away_back_to_back",
    "diff_elo",
]
PARTS = ("plus_minus", "game_score", "minutes")
# The parts of the value that each candidate adds up.
SUMS = {
    "part_plus_minus": ("plus_minus",),
    "part_game_score": ("game_score",),
    "part_minutes": ("minutes",),
    "no_minutes": ("plus_minus", "game_score"),
    "no_game_score": ("plus_minus", "minutes"),
    "no_plus_minus": ("game_score", "minutes"),
}
# The inputs of each model that take the place of the 3 old ones. free gives each part its own weight on earlier seasons.
MODELS = {
    "before": OLD,
    "value": [NEW],
    "value and missing": [NEW, "diff_missing"],
    "free weights": ["part_plus_minus", "part_game_score", "part_minutes"],
    "only plus-minus": ["part_plus_minus"],
    "only game score": ["part_game_score"],
    "only minutes": ["part_minutes"],
    "no minutes": ["no_minutes"],
    "no game score": ["no_game_score"],
    "no plus-minus": ["no_plus_minus"],
}
FINAL = ("before", "value")
# A season needs 2 earlier ones with injury reports, which start in 2019-20.
FIRST_SCORED = 2021
RESULTS = Path(__file__).resolve().parents[1] / "evidence" / "player_value.json"


def listed_players(
    games: pd.DataFrame, player_games: pd.DataFrame, reports: pd.DataFrame, first_season: int
) -> pd.DataFrame:
    """Return 1 row for each player that a team can count on before a game, with his minutes and his value.

    The rules are the ones of add_lineup_value. recent and production are the means of his last 10 games.
    """
    played = player_games.merge(games[["game_id", "game_date", "season_start"]], on="game_id")
    weights = {"points": 1.0, "rebounds_total": 1.2, "assists": 1.5}
    played = played.assign(
        score=game_scores(played),
        plus_minus=played["plus_minus"].fillna(0),
        production=sum(weight * played[stat].fillna(0) for stat, weight in weights.items()),
    ).sort_values(["game_date", "game_id"])
    days = {day: rows.to_dict("records") for day, rows in played.groupby("game_date")}
    totals: dict[tuple[str, int], PlayerTotals] = defaultdict(PlayerTotals)
    recent: dict[str, deque] = defaultdict(lambda: deque(maxlen=RECENT_GAMES))
    lists = TeamLists(opening_squads(games, player_games, reports), reports)
    rows = []
    for day, of_day in games.sort_values("game_date").groupby("game_date"):
        for game in of_day.to_dict("records"):
            season = game["season_start"]
            if season < first_season:
                continue
            for side in ("home", "away"):
                team = game[f"{side}_team_id"]
                for player in sorted(lists.of(game["game_id"], season, team)):
                    known = [item for item in recent[player] if item[0] >= season - 1]
                    if known:
                        parts = value_parts(totals[(player, season)], totals[(player, season - 1)])
                        _, minutes, production = np.mean(known, axis=0)
                        numbers = (parts.plus_minus, parts.game_score, parts.minutes)
                        rows.append((game["game_id"], team, side, player, minutes, production, *numbers))
        # A result of this day cannot change the values of another game on this day.
        lists.add_day(days.get(day, []))
        for row in days.get(day, []):
            if not row["minutes"] > 0:
                continue
            key = (row["player_id"], row["season_start"])
            totals[key] = totals[key].plus(row["minutes"], row["plus_minus"], row["score"])
            recent[row["player_id"]].append((row["season_start"], row["minutes"], row["production"]))
    return pd.DataFrame(rows, columns=["game_id", "team_id", "side", "player_id", "recent", "production", *PARTS])


def value_differences(players: pd.DataFrame, parts: tuple[str, ...]) -> pd.Series:
    """Return the value of the usual rotation of the home team minus the away team, with only these parts."""
    rated = players.assign(value=players[list(parts)].sum(axis=1))
    sides = {
        key: usual_value(list(zip(rows["recent"], rows["value"], strict=True)))
        for key, rows in rated.groupby(["game_id", "side"])
    }
    return pd.Series(
        {game: difference(sides.get((game, "home")), sides.get((game, "away"))) for game in players["game_id"].unique()}
    )


def pair_absences(players: pd.DataFrame, box_scores: pd.DataFrame, out: set[tuple[str, str, str]]) -> pd.DataFrame:
    """Return the games where the 2 players with the most production of a team are both reported and did not play."""
    played = set(
        box_scores.loc[box_scores["minutes"] > 0, ["game_id", "team_id", "player_id"]].itertuples(
            index=False, name=None
        )
    )
    best = players.sort_values("production", ascending=False).groupby(["game_id", "team_id"]).head(2)
    keys = list(zip(best["game_id"], best["team_id"], best["player_id"], strict=True))
    best = best.assign(gone=[key in out and key not in played for key in keys])
    pairs = best.groupby(["game_id", "team_id", "side"])["gone"].sum().reset_index()
    pairs = pairs[pairs["gone"] == 2]
    return pairs.assign(home=pairs["side"] == "home")[["game_id", "team_id", "home"]]


def rolling(ml: MlClient, spec: TrainingSpec, rows: pd.DataFrame, names: list[str], season: int) -> pd.DataFrame:
    """Return the margin and the win chance of each game of the season, from models of the earlier seasons.

    The spread of the win chance is the one of the errors on the season before, from the seasons before it.
    """
    before, last = rows[rows["season_start"] < season - 1], rows[rows["season_start"] == season - 1]
    trial = fit(ml, spec.algorithm, names, spec.targets, before)
    spread = float((last["home_margin"] - predict(ml, trial, last)[:, 0]).std())
    scored = rows[rows["season_start"] == season]
    model = fit(ml, spec.algorithm, names, spec.targets, pd.concat([before, last]))
    margin = predict(ml, model, scored)[:, 0]
    chance = [NormalDist(0, spread).cdf(value) for value in margin]
    weights = dict(zip(names, model["coefficients"][0], strict=True))
    return pd.DataFrame(
        {"margin": margin, "chance": chance, **{f"weight_{k}": v for k, v in weights.items()}}, scored.index
    )


def gain(before: pd.Series, after: pd.Series, days: pd.Series) -> dict[str, float]:
    gaps = (before - after).to_numpy()
    low, high = gap_interval(gaps, days, np.random.default_rng(SEED))
    return {"mean": float(gaps.mean()), "low": low, "high": high}


def too_high(absences: pd.DataFrame, predicted: pd.Series, rows: pd.DataFrame) -> dict[str, float]:
    """Return how many points too high the model puts a team without its best players."""
    known = absences[absences["game_id"].isin(predicted.index)]
    side = np.where(known["home"], 1, -1)
    games = rows.loc[known["game_id"]]
    gaps = side * (predicted.loc[known["game_id"]].to_numpy() - games["home_margin"].to_numpy())
    low, high = gap_interval(gaps, games["game_date"], np.random.default_rng(SEED))
    return {"games": len(gaps), "mean": float(gaps.mean()), "low": low, "high": high}


def read_tables(schema: GameDataSchema, first: int, last: int) -> tuple[pd.DataFrame, ...]:
    settings = load_settings()
    of_games = "SELECT t.* FROM {} t JOIN games g USING (game_id) WHERE g.season_start BETWEEN %s AND %s"
    with connect(settings.database) as conn:
        seasons = (first, last)
        return (
            read_frame(conn, "SELECT * FROM games WHERE season_start BETWEEN %s AND %s", seasons, schema.games),
            read_frame(conn, of_games.format("player_games"), seasons, schema.player_games),
            read_frame(conn, of_games.format("injury_reports"), seasons, schema.injury_reports),
            read_frame(conn, of_games.format("game_features"), seasons, schema.features),
        )


def losses_without_star(
    parts: dict[str, tuple[int, int]],
    tables: tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame],
    listed: pd.DataFrame,
    stars: pd.DataFrame,
    rows: pd.DataFrame,
    scored: dict[str, pd.DataFrame],
    schema: GameDataSchema,
) -> dict[str, dict]:
    """Return what each model takes away when the best player is out, next to the real loss: the inputs again as if he played."""
    games, box_scores, reports = tables
    weights = load_rotation_settings(load_settings().config_file).weights
    missing = reports[reports["status"].isin(NOT_PLAYING)]
    out = set(zip(missing["game_id"], missing["team_id"], missing["person_id"], strict=True))
    gone = set(zip(stars["game_id"], stars["team_id"], stars["player_id"], strict=True))
    back = [
        key not in out or key in gone
        for key in zip(listed["game_id"], listed["team_id"], listed["player_id"], strict=True)
    ]
    with_star = value_differences(listed[back], PARTS)
    of_star = zip(reports["game_id"], reports["team_id"], reports["person_id"], strict=True)
    fixtures = games[games["game_id"].isin(stars["game_id"])]
    old = add_plan_differences(
        fixtures, box_scores, games, reports[[key not in gone for key in of_star]], weights, schema.player_min_games
    ).set_index("game_id")
    found = {}
    for part, seasons in parts.items():
        known = stars[stars["game_id"].isin(rows.index[rows["season_start"].between(*seasons)])]
        # In the first games of a season, 1 of the inputs can be missing. Both models then lose the same games.
        filled = (
            old.loc[known["game_id"], OLD].notna().all(axis=1).to_numpy()
            & rows.loc[known["game_id"], [*OLD, NEW]].notna().all(axis=1).to_numpy()
            & with_star.loc[known["game_id"]].notna().to_numpy()
        )
        known = known[filled]
        side = np.where(known["home"], 1, -1)
        ids, days = known["game_id"], rows.loc[known["game_id"], "game_date"]
        drops = {}
        for name, columns, then in (("before", OLD, old), ("value", [NEW], with_star.to_frame(NEW))):
            model = scored[name].loc[ids]
            moved = sum(
                (then.loc[ids, column].to_numpy() - rows.loc[ids, column].to_numpy())
                * model[f"weight_{column}"].to_numpy()
                for column in columns
            )
            real = side * (model["margin"].to_numpy() - rows.loc[ids, "home_margin"].to_numpy()) + side * moved
            drops[name] = {
                kind: gain(pd.Series(values), pd.Series(np.zeros(len(values))), days)
                for kind, values in {"predicted": side * moved, "real": real}.items()
            }
        found[part] = {"games": len(known), **drops}
    return found


def main() -> None:
    settings = load_settings()
    config = settings.config_file
    schema = load_game_data_schema(config)
    test_season = load_split_seasons(config).test_season
    spec = next(spec for spec in load_training_specs(config) if spec.name == "game_result")
    ml = MlClient(settings.ml_url)
    # The value of a player needs the season before.
    games, box_scores, reports, stored = read_tables(schema, (spec.first_season or 0) - 1, test_season)

    missing = reports[reports["status"].isin(NOT_PLAYING)]
    out = set(zip(missing["game_id"], missing["team_id"], missing["person_id"], strict=True))
    listed = listed_players(games, box_scores, reports, spec.first_season or 0)
    keys = zip(listed["game_id"], listed["team_id"], listed["player_id"], strict=True)
    healthy = listed[[key not in out for key in keys]]
    rows = stored[stored["season_start"] >= spec.first_season].dropna(subset=spec.targets).set_index("game_id")
    # This study counts on every player that the report does not rule out. The table also reads the chance to play
    # (docs/AVAILABILITY.md), so its value is not used here.
    rows[NEW] = value_differences(healthy, PARTS).reindex(rows.index)
    rows = rows.assign(**{name: value_differences(healthy, parts).reindex(rows.index) for name, parts in SUMS.items()})

    scored = {
        name: pd.concat(
            [rolling(ml, spec, rows, [*CONTEXT, *inputs], season) for season in range(FIRST_SCORED, test_season + 1)]
        )
        for name, inputs in MODELS.items()
    }
    weights = load_rotation_settings(config).weights
    stars = star_absences(games, box_scores, reports, weights, schema.player_min_games)
    absences = {"best player": stars, "best 2 players": pair_absences(listed, box_scores, out)}
    results: dict = {}
    parts = {"2021-22 to 2024-25": (FIRST_SCORED, test_season - 1), "2025-26": (test_season, test_season)}
    for part, (first, last) in parts.items():
        of_part = rows[rows["season_start"].between(first, last)]
        won = of_part["home_margin"] > 0
        errors, losses = {}, {}
        results[part] = {"games": len(of_part), "models": {}}
        # The test season scores only the final choice against the model before it.
        shown = scored if last < test_season else {name: scored[name] for name in FINAL}
        for name, predictions in shown.items():
            now = predictions.loc[of_part.index]
            errors[name] = (of_part["home_margin"] - now["margin"]).abs()
            losses[name] = -np.log(now["chance"].where(won, 1 - now["chance"]))
            results[part]["models"][name] = {
                "error": float(errors[name].mean()),
                "error_saved": gain(errors["before"], errors[name], of_part["game_date"]),
                "log_loss": float(losses[name].mean()),
                "log_loss_saved": gain(losses["before"], losses[name], of_part["game_date"]),
                "winners": float(((now["margin"] > 0) == won).mean()),
                "too_high_without": {who: too_high(gone, now["margin"], of_part) for who, gone in absences.items()},
                "error_saved_by_season": {
                    str(season): float(value)
                    for season, value in (errors["before"] - errors[name])
                    .groupby(of_part["season_start"])
                    .mean()
                    .items()
                },
                "weights": {
                    str(season): {column: float(of_season[f"weight_{column}"].iloc[0]) for column in MODELS[name]}
                    for season, of_season in now.groupby(of_part["season_start"])
                },
            }

    losses_of = losses_without_star(parts, (games, box_scores, reports), listed, stars, rows, scored, schema)
    for part, loss in losses_of.items():
        results[part]["loss_without_best_player"] = loss
    text = json.dumps(results, indent=2)
    RESULTS.write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
