class InvalidDataError(Exception):
    """The data or the request cannot be used."""


class ServiceDownError(Exception):
    """A service that the backend needs does not answer."""

    def __init__(self, name: str) -> None:
        super().__init__(f"The {name} does not answer. Start it and try again.")


class ModelNotFoundError(Exception):
    """No trained model or model spec has this name."""

    def __init__(self, name: str) -> None:
        super().__init__(f"Model not found: {name}")


class EvaluationNotFoundError(Exception):
    """No evaluation of the decisions is saved."""

    def __init__(self) -> None:
        super().__init__("No evaluation yet. Run python src/evaluate.py in the backend folder.")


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
