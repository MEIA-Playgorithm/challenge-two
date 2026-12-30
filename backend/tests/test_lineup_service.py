from dataclasses import replace

import pandas as pd

from ai.prediction.lineup_service import LineupService
from ai.training.model_repository import ModelRepository
from ai.training.training import ModelVersion


class Models(ModelRepository):
    def __init__(self, models: list[ModelVersion]) -> None:
        self.models = models

    def versions(self, name: str) -> list[ModelVersion]:
        assert name == "starting_fives"
        return self.models


class HistoricalLineups(LineupService):
    def __init__(self, models: list[ModelVersion], season: int = 2025) -> None:
        self._models = Models(models)
        self.season = season

    def _game(self, team_id: str, game_id: str) -> tuple[pd.Timestamp, int]:
        assert (team_id, game_id) == ("t", "g")
        day = pd.Timestamp("2025-11-01")
        assert isinstance(day, pd.Timestamp)
        return day, self.season

    def _roster(self, team_id: str, day: pd.Timestamp, first_season: int) -> list[str]:
        assert (team_id, day, first_season) == ("t", pd.Timestamp("2025-11-01"), 2019)
        return ["1", "2", "unknown"]


def version() -> ModelVersion:
    return ModelVersion(
        "starting_fives",
        "games",
        "ridge",
        ["player:1", "player:2"],
        ["home_margin"],
        2019,
        2024,
        2025,
        {},
        {},
        {},
        {},
        {"features": ["player:1", "player:2"], "coefficients": [[2.5, -1.25]]},
        evidence=[{"lineups": {"training_last_season": 2024, "training_last_day": "2025-04-15"}}],
    )


def test_coefficients_have_string_ids_point_units_and_omit_unknown_players() -> None:
    service = HistoricalLineups([version()])
    assert service.coefficients("t", "g") == {"1": 2.5, "2": -1.25}


def test_current_season_or_same_day_fit_cannot_leak_through_a_newer_version() -> None:
    old = version()
    current = replace(old, validation_season=2025, version=9)
    same_day = replace(
        old, version=10, evidence=[{"lineups": {"training_last_season": 2024, "training_last_day": "2025-11-01"}}]
    )
    service = HistoricalLineups([current, same_day, old])
    assert service.coefficients("t", "g") == {"1": 2.5, "2": -1.25}
    service = HistoricalLineups([current, same_day])
    assert service.coefficients("t", "g") == {}


def test_earlier_game_season_returns_no_coefficients_and_no_versions_is_safe() -> None:
    assert HistoricalLineups([version()], season=2024).coefficients("t", "g") == {}
    assert HistoricalLineups([]).coefficients("t", "g") == {}


def test_combined_model_requires_explicit_additive_planner_coefficients() -> None:
    old = version()
    combined = replace(old, model={"features": ["player:1", "five:1|2"], "coefficients": [[99.0, 4.0]]})
    assert HistoricalLineups([combined]).coefficients("t", "g") == {}
    evidence = {**old.evidence[0]["lineups"], "planner_coefficients": {"1": 2.5}}
    safe = replace(combined, evidence=[{"lineups": evidence}])
    assert HistoricalLineups([safe]).coefficients("t", "g") == {"1": 2.5}
