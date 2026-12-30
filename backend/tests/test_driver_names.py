from pathlib import Path

from ai.prediction.win_chance_service import FEATURE_NAMES
from config import load_training_specs

CONFIG_FILE = Path(__file__).parents[1] / "config.yaml"


def test_every_input_of_the_margin_model_has_a_name_for_the_coach() -> None:
    spec = next(spec for spec in load_training_specs(CONFIG_FILE) if spec.name == "game_result")
    assert spec.features is not None
    assert set(spec.features) <= FEATURE_NAMES.keys()


def test_the_margin_model_reads_the_elo_rating() -> None:
    spec = next(spec for spec in load_training_specs(CONFIG_FILE) if spec.name == "game_result")
    assert spec.features is not None
    assert "diff_elo" in spec.features
    assert spec.ablation["team rating"] == ["diff_elo"]
