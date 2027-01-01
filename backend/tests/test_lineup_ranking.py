from dataclasses import replace

from ai.prediction.lineup_ranking_service import SHOWN, LineupRankingService
from ai.prediction.player_reader import PlayerFacts, PlayerReader
from ai.training.model_repository import ModelRepository
from ai.training.training import ModelVersion
from test_lineup_service import version


class Models(ModelRepository):
    def __init__(self, coefficients: dict[str, float]) -> None:
        evidence = {"training_last_season": 2024, "planner_coefficients": coefficients}
        self._model = replace(version(), version=3, evidence=[{"lineups": evidence}])

    def active_model(self, name: str) -> ModelVersion:
        assert name == "starting_fives"
        return self._model


class Reader(PlayerReader):
    def __init__(self) -> None:
        pass

    def facts(self, player_ids: list[str]) -> PlayerFacts:
        return PlayerFacts({player: f"Name {player}" for player in player_ids if player != "0"}, {}, {})


def test_the_ranking_names_the_players_and_starts_with_the_largest_effect() -> None:
    ranking = LineupRankingService(Models({str(i): float(i) for i in range(30)}), Reader()).ranking()

    assert (ranking.model_version, ranking.last_season, ranking.players) == (3, 2024, 30)
    assert [player.coefficient for player in ranking.highest] == [29.0 - i for i in range(SHOWN)]
    assert [player.coefficient for player in ranking.lowest] == [float(i) for i in range(SHOWN)]
    assert ranking.highest[0].name == "Name 29"
    # A player with no name keeps his ID.
    assert ranking.lowest[0].name == "0"


def test_no_player_is_in_both_lists() -> None:
    ranking = LineupRankingService(Models({"1": 2.0, "2": 1.0}), Reader()).ranking()

    assert [player.player_id for player in ranking.highest] == ["1", "2"]
    assert ranking.lowest == []
