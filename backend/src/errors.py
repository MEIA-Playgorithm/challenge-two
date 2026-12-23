class InvalidDataError(Exception):
    """The data or the request cannot be used."""


class ModelNotFoundError(Exception):
    """No trained model or model spec has this name."""

    def __init__(self, name: str) -> None:
        super().__init__(f"Model not found: {name}")


class UnknownTableError(Exception):
    """No raw table has this name."""

    def __init__(self, name: str) -> None:
        super().__init__(f"Raw table not found: {name}")


class TeamNotFoundError(Exception):
    """The team has no game in the season."""

    def __init__(self, team_id: str, season_start: int) -> None:
        super().__init__(f"No games found for team {team_id} in season {season_start}")


class GameNotFoundError(Exception):
    """The team has no game with this ID in the season."""

    def __init__(self, team_id: str, game_id: str, season_start: int) -> None:
        super().__init__(f"No game {game_id} for team {team_id} in season {season_start}")


class PlayerNotFoundError(Exception):
    """The data has no player with this ID."""

    def __init__(self, player_id: str) -> None:
        super().__init__(f"No player {player_id} in the data")
