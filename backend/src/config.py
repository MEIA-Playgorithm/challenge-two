"""The schema of the game data used for training: column name -> pandas dtype.

The order of the columns in each schema is the order of the columns in the frame. The loaders read config.yaml.
"""

from dataclasses import dataclass
from pathlib import Path

import yaml

from ai.decision.planning import (
    DecisionSettings,
    GeneticAlgorithmSettings,
    MinutesSettings,
    PresetSettings,
    RestSettings,
    RotationSettings,
    SubstitutionMdpSettings,
    SubstitutionSettings,
)
from ai.prediction.prediction import ExpectedWinsSettings
from ai.training.training import SplitSeasons, TrainingSpec
from features.availability_features import AVAILABILITY_FEATURE_COLUMNS


@dataclass(frozen=True)
class GameDataSchema:
    """The schema of the data.

    feature_columns are the base model columns. features holds the key columns and every model column.
    """

    games_file: str
    team_statistics_file: str
    player_statistics_file: str
    players_file: str
    raw_games: dict[str, str]
    raw_team_statistics: dict[str, str]
    raw_player_statistics: dict[str, str]
    raw_players: dict[str, str]
    games_rename: dict[str, str]
    games: dict[str, str]
    team_games_rename: dict[str, str]
    team_games: dict[str, str]
    player_games_rename: dict[str, str]
    player_games: dict[str, str]
    first_season: int
    metrics: list[str]
    feature_columns: list[str]
    features: dict[str, str]
    player_targets: list[str]
    player_history: list[str]
    player_windows: list[int]
    player_min_games: int
    player_feature_columns: list[str]


@dataclass(frozen=True)
class DataViewSettings:
    """The season (start year) that the Season page shows."""

    last_season: int


def load_game_data_schema(config_file: Path) -> GameDataSchema:
    """Read the data schema from the config file."""
    config = yaml.safe_load(config_file.read_text(encoding="utf-8"))
    features = config["features"]
    feature_columns = [
        f"diff_{window}_{metric}" for window in features["windows"] for metric in features["metrics"]
    ] + features["context"]
    strength_columns = features["strength"]
    all_columns = feature_columns + [column for columns in strength_columns.values() for column in columns]
    player_features = config["player_features"]
    player_feature_columns = ["home", "history_count", "rest_days"] + [
        f"{stat}_last{window}" for stat in player_features["history"] for window in player_features["windows"]
    ]
    return GameDataSchema(
        games_file=config["raw"]["games"]["file"],
        team_statistics_file=config["raw"]["team_statistics"]["file"],
        player_statistics_file=config["raw"]["player_statistics"]["file"],
        players_file=config["raw"]["players"]["file"],
        raw_games=config["raw"]["games"]["columns"],
        raw_team_statistics=config["raw"]["team_statistics"]["columns"],
        raw_player_statistics=config["raw"]["player_statistics"]["columns"],
        raw_players=config["raw"]["players"]["columns"],
        games_rename=config["prepared"]["games"]["rename"],
        games=config["prepared"]["games"]["columns"],
        team_games_rename=config["prepared"]["team_games"]["rename"],
        team_games=config["prepared"]["team_games"]["columns"],
        player_games_rename=config["prepared"]["player_games"]["rename"],
        player_games=config["prepared"]["player_games"]["columns"],
        first_season=features["first_season"],
        metrics=features["metrics"],
        feature_columns=feature_columns,
        features={**features["keys"], **dict.fromkeys(all_columns, "float64")},
        player_targets=player_features["targets"],
        player_history=player_features["history"],
        player_windows=player_features["windows"],
        player_min_games=player_features["min_games"],
        player_feature_columns=player_feature_columns,
    )


def load_rotation_settings(config_file: Path) -> RotationSettings:
    """Read the rotation settings (block length, maximum consecutive blocks and weights) that the plan and the substitution MDP use."""
    config = yaml.safe_load(config_file.read_text(encoding="utf-8"))
    return RotationSettings(**config["rotation"])


def load_substitution_settings(config_file: Path) -> SubstitutionSettings:
    """Read the settings of the substitution planner from the config file."""
    config = yaml.safe_load(config_file.read_text(encoding="utf-8"))
    return SubstitutionSettings(**config["substitutions"])


def load_substitution_mdp_settings(config_file: Path) -> SubstitutionMdpSettings:
    """Read the limits of the substitution order MDP from the config file."""
    config = yaml.safe_load(config_file.read_text(encoding="utf-8"))
    return SubstitutionMdpSettings(**config["substitution_mdp"])


def load_data_view_settings(config_file: Path) -> DataViewSettings:
    """Read the season that the Season page shows from the config file."""
    config = yaml.safe_load(config_file.read_text(encoding="utf-8"))
    return DataViewSettings(**config["data_view"])


def load_decision_settings(config_file: Path) -> DecisionSettings:
    """Read the rules of the starting five and the AHP presets from the config file."""
    config = yaml.safe_load(config_file.read_text(encoding="utf-8"))["decision"]
    return DecisionSettings(
        off_position_fit=config["off_position_fit"],
        availability_threshold=config["availability_threshold"],
        correlation_games=config["correlation_games"],
        presets=[PresetSettings(**preset) for preset in config["presets"]],
    )


def load_rest_settings(config_file: Path) -> RestSettings:
    """Read the settings of the rest plan over the next games from the config file."""
    config = yaml.safe_load(config_file.read_text(encoding="utf-8"))["decision"]["rest"]
    return RestSettings(**config)


def load_genetic_algorithm_settings(config_file: Path) -> GeneticAlgorithmSettings:
    """Read the settings of the genetic algorithm from the config file."""
    config = yaml.safe_load(config_file.read_text(encoding="utf-8"))["decision"]["genetic_algorithm"]
    return GeneticAlgorithmSettings(**config)


def load_minutes_settings(config_file: Path) -> MinutesSettings:
    """Read the limits of the minutes plan from the config file."""
    config = yaml.safe_load(config_file.read_text(encoding="utf-8"))["decision"]["minutes"]
    return MinutesSettings(**config)


def load_expected_wins_settings(config_file: Path) -> ExpectedWinsSettings:
    """Read the settings of the expected wins simulation from the config file."""
    config = yaml.safe_load(config_file.read_text(encoding="utf-8"))["expected_wins"]
    return ExpectedWinsSettings(**config)


def load_training_specs(config_file: Path) -> list[TrainingSpec]:
    """Read the specs of the models that the app uses from the config file."""
    config = yaml.safe_load(config_file.read_text(encoding="utf-8"))
    return [TrainingSpec(**spec) for spec in config["training"]["models"]]


def load_split_seasons(config_file: Path) -> SplitSeasons:
    """Read the validation season and the test season from the config file."""
    config = yaml.safe_load(config_file.read_text(encoding="utf-8"))["training"]
    return SplitSeasons(config["validation_season"], config["test_season"])


def split_request(seasons: SplitSeasons) -> dict:
    """Return the split of the ML service: the train rows are the seasons before the validation season."""
    return {"column": "season_start", "validation": seasons.validation_season, "test": seasons.test_season}


def table_columns(table: str, schema: GameDataSchema) -> list[str]:
    """Return the model columns of a feature table."""
    if table == "game_features":
        return schema.feature_columns
    if table == "player_features":
        return schema.player_feature_columns
    return AVAILABILITY_FEATURE_COLUMNS
