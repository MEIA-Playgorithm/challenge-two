"""Learn the roles of the players with k-means, from 1 profile for each player and season. See docs/MODELS.md."""

import pandas as pd

from ai.ml_client import MlClient
from ai.training.model_repository import ModelRepository
from ai.training.training import ModelVersion, SplitSeasons, TrainingSpec
from errors import InvalidDataError
from features.player_profile import player_profiles

# The number of roles comes from scripts/study_player_roles.py: the best silhouette of the stable groupings from 3 up.
ROLE_COUNT = 3
# A season counts for the training when the player played these minutes in it.
PROFILE_MINUTES = 500

# The sums of each player in each season. Parameters: the first and the last season.
SEASON_TOTALS = """
    SELECT p.player_id, g.season_start, SUM(p.minutes) AS minutes,
        SUM(p.field_goals_attempted) AS field_goals_attempted,
        SUM(p.three_pointers_attempted) AS three_pointers_attempted,
        SUM(p.free_throws_attempted) AS free_throws_attempted, SUM(p.rebounds_total) AS rebounds_total,
        SUM(p.assists) AS assists, SUM(p.steals) AS steals, SUM(p.blocks) AS blocks, SUM(p.turnovers) AS turnovers
    FROM player_games p JOIN games g USING (game_id)
    WHERE g.season_start BETWEEN %s AND %s AND p.minutes > 0
    GROUP BY p.player_id, g.season_start
    ORDER BY g.season_start, p.player_id
"""


def kept_roles(ml: MlClient, model: dict, before: pd.DataFrame, after: pd.DataFrame) -> dict[str, float]:
    """Return the share of the players with the same role in 2 seasons, and the share that chance alone would give."""
    groups = [
        pd.Series(ml.predict_clusters(model, rows[model["features"]].to_numpy().tolist())[0], rows["player_id"])
        for rows in (before, after)
    ]
    pairs = pd.concat(groups, axis=1, join="inner", keys=["before", "after"])
    if pairs.empty:
        raise InvalidDataError("no player has a profile in 2 seasons in a row")
    shares = [pairs[side].value_counts(normalize=True) for side in ("before", "after")]
    return {
        "kept_role": float((pairs["before"] == pairs["after"]).mean()),
        "kept_role_by_chance": float(shares[0].mul(shares[1], fill_value=0).sum()),
    }


def train_roles(
    ml: MlClient, repository: ModelRepository, spec: TrainingSpec, totals: pd.DataFrame, seasons: SplitSeasons
) -> ModelVersion:
    """Learn the roles. A score has no right answer to compare with: it is the share of players who keep their role."""
    totals = totals[totals["minutes"] >= PROFILE_MINUTES].reset_index(drop=True)
    rows = totals[["player_id", "season_start"]].join(player_profiles(totals))
    season = rows["season_start"]
    train = rows[season < seasons.validation_season]
    validation = rows[season == seasons.validation_season]
    test = rows[season == seasons.test_season]
    if train.empty or validation.empty or test.empty:
        raise InvalidDataError(f"{spec.data} has no train, validation or test rows for {spec.name}")
    final = pd.concat([train, validation])
    trial_model = ml.train_clusters(spec.features, train[spec.features].to_numpy().tolist(), ROLE_COUNT)
    model = ml.train_clusters(spec.features, final[spec.features].to_numpy().tolist(), ROLE_COUNT)
    last_train = train[train["season_start"] == seasons.validation_season - 1]
    return repository.save(
        ModelVersion(
            name=spec.name,
            data=spec.data,
            algorithm=spec.algorithm,
            features=spec.features,
            targets=[],
            first_season=spec.first_season,
            validation_season=seasons.validation_season,
            test_season=seasons.test_season,
            rows={"train": len(train), "validation": len(validation), "final": len(final), "test": len(test)},
            validation=kept_roles(ml, trial_model, last_train, validation),
            test=kept_roles(ml, model, validation, test),
            residual_std={},
            model=model,
        )
    )
