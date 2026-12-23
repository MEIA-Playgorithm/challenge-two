from data.injury_audit import InjuryAuditSeason
from db import connect
from settings import DatabaseSettings


class InjuryAuditService:
    """Read the counts of the injury report files. Preparation computes them, so a call reads a few rows."""

    def __init__(self, database: DatabaseSettings) -> None:
        self._database = database

    def injury_audit(self) -> list[InjuryAuditSeason]:
        query = "SELECT season, rows, player_rows, matched_ids, games_with_report FROM injury_audit ORDER BY season"
        with connect(self._database) as conn:
            rows = conn.execute(query).fetchall()
        return [InjuryAuditSeason(*row) for row in rows]
