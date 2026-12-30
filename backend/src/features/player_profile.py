"""The profile of a player: what he does in 36 minutes and the mix of his shots, from the sums of his games."""

import numpy as np
import pandas as pd

# The columns of player_games to sum. The profile comes from the sums, so a long game counts more than a short one.
PROFILE_TOTALS = [
    "minutes",
    "field_goals_attempted",
    "three_pointers_attempted",
    "free_throws_attempted",
    "rebounds_total",
    "assists",
    "steals",
    "blocks",
    "turnovers",
]


def player_profiles(totals: pd.DataFrame) -> pd.DataFrame:
    """Return 1 profile for each row of sums. The minutes must be above 0. A player with no shot has 0 in the shot mix."""
    known = totals[PROFILE_TOTALS].fillna(0.0)
    per_36 = 36 / known["minutes"]
    shots = known["field_goals_attempted"]
    some_shots = np.maximum(shots, 1)
    return pd.DataFrame(
        {
            "shots": shots * per_36,
            "three_share": known["three_pointers_attempted"] / some_shots,
            "free_throw_rate": known["free_throws_attempted"] / some_shots,
            "rebounds": known["rebounds_total"] * per_36,
            "assists": known["assists"] * per_36,
            "steals": known["steals"] * per_36,
            "blocks": known["blocks"] * per_36,
            "turnovers": known["turnovers"] * per_36,
        }
    )
