from pathlib import Path

import pandas as pd
import pytest

from ai.prediction.learned_roles import map_axes, role_names
from ai.training.model_repository import ModelRepository
from ai.training.player_roles import kept_roles, train_roles
from ai.training.training import SplitSeasons, TrainingSpec
from config import load_training_specs
from conftest import CONFIG_FILE, TEST_DATABASE, FakeMlClient
from errors import InvalidDataError
from features.player_profile import PROFILE_TOTALS, player_profiles
from test_plan import LAST_GAME, TEAM, make_client

SEASONS = SplitSeasons(validation_season=2024, test_season=2025)
FEATURES = ["shots", "three_share", "free_throw_rate", "rebounds", "assists", "steals", "blocks", "turnovers"]


def role_spec() -> TrainingSpec:
    return next(spec for spec in load_training_specs(CONFIG_FILE) if spec.name == "player_roles")


def season_totals(seasons: range = range(2020, 2026), minutes: float = 1000.0) -> pd.DataFrame:
    """Return the sums of a creator, an outside shooter and a big in each season."""
    lines = {
        "creator": [500.0, 150.0, 120.0, 130.0, 220.0, 40.0, 10.0, 90.0],
        "shooter": [330.0, 230.0, 40.0, 130.0, 50.0, 30.0, 10.0, 30.0],
        "big": [300.0, 10.0, 130.0, 340.0, 50.0, 20.0, 60.0, 50.0],
    }
    rows = [[player, season, minutes, *line] for season in seasons for player, line in lines.items()]
    return pd.DataFrame(rows, columns=["player_id", "season_start", *PROFILE_TOTALS])


def test_a_profile_is_for_36_minutes_and_a_player_with_no_shot_has_no_mix() -> None:
    totals = pd.DataFrame(
        [[72.0, 20.0, 5.0, 10.0, 8.0, 6.0, 2.0, 1.0, 4.0], [36.0, *[0.0] * 8]], columns=PROFILE_TOTALS
    )

    profiles = player_profiles(totals)

    assert profiles.iloc[0].tolist() == [10.0, 0.25, 0.5, 4.0, 3.0, 1.0, 0.5, 2.0]
    assert profiles.iloc[1].tolist() == [0.0] * 8


def test_the_names_come_from_the_centres_and_not_from_their_order() -> None:
    model = FakeMlClient().train_clusters(FEATURES, player_profiles(season_totals())[FEATURES].to_numpy().tolist(), 3)

    assert role_names(model) == ["Interior big", "Creator", "Outside shooter"]
    assert role_names({**model, "centres": model["centres"][::-1]}) == ["Outside shooter", "Creator", "Interior big"]


def test_the_map_always_grows_with_assists_and_rebounds() -> None:
    # The fake puts minus the rebounds first, then minus the assists.
    model = FakeMlClient().train_clusters(FEATURES, player_profiles(season_totals())[FEATURES].to_numpy().tolist(), 3)

    assert map_axes(model) == ((1, -1), (0, -1))


def test_training_saves_a_version_that_never_sees_the_test_season() -> None:
    ml = FakeMlClient()
    totals = season_totals()
    # Few minutes: this row must not count.
    totals.loc[len(totals)] = ["bench", 2023, 100.0, *[50.0] * 8]

    version = train_roles(ml, ModelRepository(TEST_DATABASE), role_spec(), totals, SEASONS)

    assert version.rows == {"train": 12, "validation": 3, "final": 15, "test": 3}
    assert version.algorithm == "k_means"
    assert version.validation == {"kept_role": 1.0, "kept_role_by_chance": pytest.approx(1 / 3)}
    changed = totals.copy()
    changed.loc[changed["season_start"] == 2025, "assists"] = 900.0
    assert train_roles(ml, ModelRepository(TEST_DATABASE), role_spec(), changed, SEASONS).model == version.model


def test_the_share_of_kept_roles_counts_a_player_who_changes() -> None:
    ml = FakeMlClient()
    rows = season_totals(range(2023, 2025))
    profiles = rows[["player_id", "season_start"]].join(player_profiles(rows))
    model = ml.train_clusters(FEATURES, profiles[FEATURES].to_numpy().tolist(), 3)
    before, after = profiles[profiles["season_start"] == 2023], profiles[profiles["season_start"] == 2024]

    swapped = after.assign(player_id=["shooter", "creator", "big"])

    assert kept_roles(ml, model, before, swapped)["kept_role"] == pytest.approx(1 / 3)


def test_training_needs_every_season() -> None:
    with pytest.raises(InvalidDataError):
        train_roles(
            FakeMlClient(), ModelRepository(TEST_DATABASE), role_spec(), season_totals(range(2020, 2025)), SEASONS
        )


def test_the_routes_give_the_learned_roles_when_a_model_is_active(tmp_path: Path) -> None:
    client = make_client(tmp_path)
    fixed = client.get(f"/season/{TEAM}/games/{LAST_GAME}/roles").json()
    train_roles(FakeMlClient(), ModelRepository(TEST_DATABASE), role_spec(), season_totals(), SEASONS)

    body = client.get(f"/season/{TEAM}/games/{LAST_GAME}/roles").json()

    assert fixed["learned"] is False
    assert body["learned"] is True
    assert body["players"]
    names = {player["role"] for player in body["players"]}
    assert names <= {"Creator", "Outside shooter", "Interior big"}
    assert names == {summary["role"] for summary in body["roles"]}
    listed = client.get(f"/season/{TEAM}/games/{LAST_GAME}/players").json()["players"]
    roles = {player["player_id"]: player["role"] for player in listed}
    assert all(roles[player["player_id"]] == player["role"] for player in body["players"] if player["own_team"])
