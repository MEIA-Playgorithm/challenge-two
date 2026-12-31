import pandas as pd

from ai.prediction.player_reader import PlayerReader
from ai.prediction.prediction import BoxScoreLine, GameBoxScore


def box_score_line(row: dict, names: dict[str, str]) -> BoxScoreLine:
    """Return the line of one box score row. A player who did not play has 0 in every stat."""
    played = row["minutes"] > 0

    def value(column: str) -> float:
        return float(row[column]) if played and pd.notna(row[column]) else 0.0

    return BoxScoreLine(
        player_id=row["player_id"],
        name=names.get(row["player_id"], row["player_id"]),
        played=played,
        minutes=round(value("minutes"), 1),
        points=value("points"),
        rebounds=value("rebounds_total"),
        assists=value("assists"),
        steals=value("steals"),
        blocks=value("blocks"),
        turnovers=value("turnovers"),
        field_goals_made=value("field_goals_made"),
        field_goals_attempted=value("field_goals_attempted"),
        three_pointers_made=value("three_pointers_made"),
        three_pointers_attempted=value("three_pointers_attempted"),
        free_throws_made=value("free_throws_made"),
        free_throws_attempted=value("free_throws_attempted"),
        plus_minus=value("plus_minus"),
    )


class BoxScoreService:
    """Give the real box score of one team in a played game."""

    def __init__(self, player_reader: PlayerReader) -> None:
        self._reader = player_reader

    def box_score(self, team_id: str, game_id: str) -> GameBoxScore:
        rows = self._reader.box_rows(team_id, game_id)
        names = self._reader.facts(rows["player_id"].tolist()).names
        lines = [box_score_line(row, names) for row in rows.to_dict("records")]
        lines.sort(key=lambda line: (-line.minutes, line.name))
        return GameBoxScore(game_id, team_id, lines)
