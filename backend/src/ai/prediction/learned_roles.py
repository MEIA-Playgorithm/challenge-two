"""The learned role of a player: the group of players whose profile is the nearest to his. See docs/MODELS.md."""

from dataclasses import dataclass

import pandas as pd

from ai.ml_client import MlClient
from ai.prediction.player_reader import GameRoster
from ai.training.model_repository import ModelRepository
from errors import ModelNotFoundError
from features.player_profile import PROFILE_TOTALS, player_profiles

LEARNED_ROLES = ("Creator", "Outside shooter", "Interior big")
# A player needs these minutes in this season and the last one. With fewer, his profile is mostly luck.
ROLE_MINUTES = 200


@dataclass(frozen=True)
class RolePlace:
    """The role of a player and his place on the map: x is scoring and passing, y is play near the basket."""

    role: str
    x: float
    y: float


def role_names(model: dict) -> list[str]:
    """Name each of the 3 groups from its centre: the most rebounds and blocks, then the most assists, then the last one."""
    centres = pd.DataFrame(model["centres"], columns=model["features"])
    big = (centres["rebounds"] + centres["blocks"]).idxmax()
    creator = centres["assists"].drop(big).idxmax()
    names = {creator: "Creator", big: "Interior big"}
    return [names.get(group, "Outside shooter") for group in centres.index]


def map_axes(model: dict) -> tuple[tuple[int, int], tuple[int, int]]:
    """Return the number and the sign of the axis for x and for y. The sign of a PCA axis has no meaning.

    x is the axis with the biggest weight of the assists, and grows with them. y grows with the rebounds.
    """
    assists, rebounds = (
        [axis[model["features"].index(stat)] for axis in model["axes"]] for stat in ("assists", "rebounds")
    )
    first = 0 if abs(assists[0]) >= abs(assists[1]) else 1
    second = 1 - first
    return (first, 1 if assists[first] >= 0 else -1), (second, 1 if rebounds[second] >= 0 else -1)


class LearnedRoles:
    def __init__(self, ml_client: MlClient, model_repository: ModelRepository) -> None:
        self._ml = ml_client
        self._models = model_repository

    def places(self, roster: GameRoster) -> dict[str, RolePlace] | None:
        """Return the role of each player with enough minutes before the game, or None when no role model is active."""
        try:
            model = self._models.active_model("player_roles").model
        except ModelNotFoundError:
            return None
        if not roster.played:
            return {}
        games = pd.concat(roster.played.values())
        games = games[games["season_start"] >= roster.season_start - 1]
        totals = games.groupby("player_id")[PROFILE_TOTALS].sum()
        totals = totals[totals["minutes"] >= ROLE_MINUTES]
        if totals.empty:
            return {}
        profiles = player_profiles(totals)[model["features"]]
        groups, places = self._ml.predict_clusters(model, profiles.to_numpy().tolist())
        names = role_names(model)
        (first, first_sign), (second, second_sign) = map_axes(model)
        return {
            str(player_id): RolePlace(names[group], first_sign * place[first], second_sign * place[second])
            for player_id, group, place in zip(profiles.index, groups, places, strict=True)
        }
