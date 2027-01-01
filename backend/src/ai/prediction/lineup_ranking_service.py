"""The players who move the margin of a starting five the most, with their names, for the Models page."""

from dataclasses import dataclass

from ai.prediction.player_reader import PlayerReader
from ai.training.model_repository import ModelRepository

SHOWN = 8


@dataclass(frozen=True)
class RankedPlayer:
    """coefficient is in points of margin for the team that starts the player."""

    player_id: str
    name: str
    coefficient: float


@dataclass(frozen=True)
class LineupRanking:
    model_version: int
    last_season: int
    players: int
    highest: list[RankedPlayer]
    lowest: list[RankedPlayer]


class LineupRankingService:
    def __init__(self, model_repository: ModelRepository, player_reader: PlayerReader) -> None:
        self._models = model_repository
        self._reader = player_reader

    def ranking(self) -> LineupRanking:
        """Return the highest and the lowest coefficients of the active model, each from the largest effect on."""
        model = self._models.active_model("starting_fives")
        evidence = model.evidence[0]["lineups"]
        ordered = sorted(evidence["planner_coefficients"].items(), key=lambda entry: -entry[1])
        highest, lowest = ordered[:SHOWN], ordered[SHOWN:][-SHOWN:][::-1]
        names = self._reader.facts([player for player, _ in (*highest, *lowest)]).names

        def ranked(entries: list[tuple[str, float]]) -> list[RankedPlayer]:
            return [RankedPlayer(player, names.get(player, player), value) for player, value in entries]

        return LineupRanking(
            model.version, evidence["training_last_season"], len(ordered), ranked(highest), ranked(lowest)
        )
