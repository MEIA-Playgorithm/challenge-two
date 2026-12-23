from dataclasses import dataclass


@dataclass(frozen=True)
class InjuryAuditSeason:
    """The counts of the injury report file of one season (start year).

    rows are all rows of the file, player_rows the rows with a player name, matched_ids the rows with a player id and
    games_with_report the games that have a row in the injury reports table.
    """

    season: int
    rows: int
    player_rows: int
    matched_ids: int
    games_with_report: int
