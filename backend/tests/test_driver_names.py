from pathlib import Path

from ai.prediction.win_chance_service import DRIVER_GROUPS
from config import load_training_specs

CONFIG_FILE = Path(__file__).parents[1] / "config.yaml"


def test_every_input_of_the_margin_model_has_a_name_for_the_coach() -> None:
    spec = next(spec for spec in load_training_specs(CONFIG_FILE) if spec.name == "game_result")
    assert spec.features is not None
    grouped = [feature for group in DRIVER_GROUPS for feature in group.features]
    assert set(spec.features) <= set(grouped)
    # A feature in 2 groups would count twice in the margin.
    assert len(grouped) == len(set(grouped))


def test_each_input_of_the_margin_model_is_its_own_reason() -> None:
    # The 4 inputs say different things, so each push can stand alone. The home team and the away team can be tired.
    spec = next(spec for spec in load_training_specs(CONFIG_FILE) if spec.name == "game_result")
    assert spec.features == [
        "diff_lineup_value",
        "diff_opponent_adjusted_margin",
        "home_back_to_back",
        "away_back_to_back",
    ]


def test_the_inputs_of_older_versions_that_repeat_the_strength_are_1_reason() -> None:
    # They move together, so the model gives some of them opposite signs. Alone, 1 could name the wrong team.
    group = next(group for group in DRIVER_GROUPS if "diff_impact" in group.features)
    assert {"diff_elo", "diff_previous_margin", "diff_previous_win"} <= set(group.features)
