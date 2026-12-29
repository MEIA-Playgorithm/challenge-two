"""Starting-five associations with full-game margin and strictly temporal model selection."""

import numpy as np
import pandas as pd

from ai.ml_client import MlClient
from ai.training.model_repository import ModelRepository
from ai.training.scores import score
from ai.training.training import ModelVersion, SplitSeasons
from errors import InvalidDataError


def starter_rows(games: pd.DataFrame, players: pd.DataFrame) -> tuple[pd.DataFrame, list[dict]]:
    """Require five distinct starters per side, with no player on both sides."""
    starters = players[players.starting_position.fillna("").str.strip().ne("")]
    groups = {
        key: tuple(sorted(group.player_id.astype(str))) for key, group in starters.groupby(["game_id", "team_id"])
    }
    accepted, rejected = [], []
    for game in games.to_dict("records"):
        home = groups.get((game["game_id"], game["home_team_id"]), ())
        away = groups.get((game["game_id"], game["away_team_id"]), ())
        if len(home) != 5 or len(away) != 5 or len(set(home + away)) != 10:
            rejected.append(
                {
                    "game_id": game["game_id"],
                    "season_start": int(game["season_start"]),
                    "home_starters": len(home),
                    "away_starters": len(away),
                }
            )
            continue
        accepted.append(
            {**game, "home": home, "away": away, "home_margin": float(game["home_score"] - game["away_score"])}
        )
    return pd.DataFrame(accepted), rejected


def indicator_rows(rows: pd.DataFrame, *, quintets: bool) -> list[dict[str, float]]:
    """Encode player and optional whole-five indicators using the same +home/-away signs."""
    result = []
    for row in rows.to_dict("records"):
        features = {f"player:{player}": 1.0 for player in row["home"]}
        features.update({f"player:{player}": -1.0 for player in row["away"]})
        if quintets:
            features["five:" + "|".join(row["home"])] = 1.0
            features["five:" + "|".join(row["away"])] = -1.0
        result.append(features)
    return result


def train_lineups(
    ml: MlClient, repository: ModelRepository, rows: pd.DataFrame, rejected: list[dict], seasons: SplitSeasons
) -> ModelVersion:
    """Compare six ridge settings and home mean; refit only after choosing validation RMSE."""
    if rows.empty:
        raise InvalidDataError("no games have valid starting fives")
    train = rows[rows.season_start < seasons.validation_season]
    validation = rows[rows.season_start == seasons.validation_season]
    test = rows[rows.season_start == seasons.test_season]
    if train.empty or validation.empty or test.empty:
        raise InvalidDataError("starting fives require all three temporal splits")
    final = pd.concat([train, validation])
    candidates: list[dict] = [
        {"name": f"{'players_fives' if five else 'players'}_{alpha}", "quintets": five, "alpha": alpha}
        for five in (False, True)
        for alpha in (10, 100, 1000)
    ]
    candidates.append({"name": "home_mean", "quintets": False, "alpha": 0})
    for entry in candidates:
        if entry["name"] == "home_mean":
            predicted = np.full((len(validation), 1), train.home_margin.mean())
        else:
            model = ml.train_sparse(
                indicator_rows(train, quintets=entry["quintets"]), train.home_margin.tolist(), entry["alpha"]
            )
            predicted = np.asarray(ml.predict_sparse(model, indicator_rows(validation, quintets=entry["quintets"])))
        entry["validation"] = score(["home_margin"], validation[["home_margin"]].to_numpy(), predicted)
    selected = min(candidates, key=lambda entry: entry["validation"]["rmse_home_margin"])
    additive = min(
        (entry for entry in candidates if not entry["quintets"]),
        key=lambda entry: entry["validation"]["rmse_home_margin"],
    )
    planner_model: dict | None = None
    saved, selected_prediction = None, None
    for entry in candidates:
        if entry["name"] == "home_mean":
            model: dict = {
                "algorithm": "ridge",
                "features": [],
                "targets": ["value"],
                "feature_means": [],
                "intercepts": [float(final.home_margin.mean())],
                "coefficients": [[]],
            }
            predicted = np.full((len(test), 1), final.home_margin.mean())
        else:
            model = ml.train_sparse(
                indicator_rows(final, quintets=entry["quintets"]), final.home_margin.tolist(), entry["alpha"]
            )
            predicted = np.asarray(ml.predict_sparse(model, indicator_rows(test, quintets=entry["quintets"])))
        entry["test"] = score(["home_margin"], test[["home_margin"]].to_numpy(), predicted)
        if entry["name"] == selected["name"]:
            saved, selected_prediction = model, predicted
        if entry["name"] == additive["name"]:
            planner_model = model
    if saved is None or selected_prediction is None or planner_model is None:
        raise InvalidDataError("starting-five winner was not refitted")
    saved["targets"] = ["home_margin"]
    coverage = [
        {
            "season_start": int(season),
            "accepted": int((rows.season_start == season).sum()),
            "excluded": sum(entry["season_start"] == season for entry in rejected),
        }
        for season in sorted(set(rows.season_start) | {entry["season_start"] for entry in rejected})
    ]
    coefficients = [
        {"feature": feature, "value": value}
        for feature, value in zip(saved["features"], saved["coefficients"][0], strict=True)
    ]
    known_players = {player for side in (final.home, final.away) for lineup in side for player in lineup}
    unknown_slots = sum(
        player not in known_players for side in (test.home, test.away) for lineup in side for player in lineup
    )
    evidence = {
        "selected": selected["name"],
        "planner_selected": additive["name"],
        "planner_coefficients": {
            feature.removeprefix("player:"): value
            for feature, value in zip(planner_model["features"], planner_model["coefficients"][0], strict=True)
            if feature.startswith("player:")
        },
        "unknown_test_player_slots": unknown_slots,
        "selection_metric": "validation_rmse_home_margin",
        "candidates": candidates,
        "coverage": coverage,
        "coefficients": coefficients,
        "training_last_day": str(final.game_date.max()),
        "training_last_season": int(final.season_start.max()),
        "scope": "Full-game margin associations, not causal player effects. Observed starters are retrospective.",
    }
    return repository.save(
        ModelVersion(
            name="starting_fives",
            data="games",
            algorithm="ridge",
            features=saved["features"],
            targets=["home_margin"],
            first_season=int(rows.season_start.min()),
            validation_season=seasons.validation_season,
            test_season=seasons.test_season,
            rows={"train": len(train), "validation": len(validation), "final": len(final), "test": len(test)},
            validation=selected["validation"],
            test=score(["home_margin"], test[["home_margin"]].to_numpy(), selected_prediction),
            residual_std={},
            model=saved,
            evidence=[{"target": "home_margin", "lineups": evidence}],
        )
    )
