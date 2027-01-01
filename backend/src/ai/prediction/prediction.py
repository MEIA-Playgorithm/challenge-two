from dataclasses import dataclass
from datetime import date, datetime


@dataclass(frozen=True)
class Driver:
    """The push of one feature on the predicted margin of the team, in points.

    The push is the coefficient times the distance of the feature from its train mean. A missing feature pushes 0.
    """

    feature: str
    label: str
    points: float


@dataclass(frozen=True)
class WinChance:
    """The win chance of a team from the predicted margin of the game result model.

    margin: the predicted score of the team minus the score of the opponent. sigma: the standard deviation of the
    validation errors of the margin. win_probability is the chance that a normal margin with this mean and sigma is
    above 0. intercept plus the points of the drivers is the margin: the intercept holds the home edge and the
    features that are not in the drivers.
    """

    game_id: str
    home: bool
    win_probability: float
    margin: float
    sigma: float
    algorithm: str
    model_version: int
    cutoff: date
    drivers: list[Driver]
    intercept: float


@dataclass(frozen=True)
class StatLine:
    points: float
    rebounds: float
    assists: float


@dataclass(frozen=True)
class PlayerPrediction:
    points: float
    rebounds: float
    assists: float
    source: str


@dataclass(frozen=True)
class Range:
    """A value with the low and high end of its 80% range."""

    value: float
    low: float
    high: float


@dataclass(frozen=True)
class PlayerRanges:
    points: Range
    rebounds: Range
    assists: Range


@dataclass(frozen=True)
class GamePlayer:
    player_id: str
    name: str
    position: str
    age: float | None
    minutes: float | None
    points: float | None
    rebounds: float | None
    assists: float | None
    fatigue: float
    days_since_last_game: int | None
    form: float
    status: str | None
    status_reason: str | None
    cutoff: date
    # The games in a row that the team played without him.
    missed_games: int
    availability: float
    prediction: PlayerPrediction | None
    spread: StatLine | None
    minutes_prediction: Range | None
    ranges: PlayerRanges | None
    value_per_minute: float | None
    role: str | None
    # The coach adds him: his last game was for another team, for example before a trade.
    joined: bool = False
    # The points that he moves the margin in 48 minutes (features/player_value.py). None without an earlier game.
    margin_value: float | None = None
    # The chance that he plays, from the classifier. None for a player who joins and in a trade.
    play_chance: float | None = None

    @property
    def predicted_minutes(self) -> float | None:
        """The minutes of the model, or the average minutes for a prediction from averages."""
        return self.minutes_prediction.value if self.minutes_prediction else self.minutes


@dataclass(frozen=True)
class GamePlayers:
    game_id: str
    team_id: str
    date: date
    algorithm: str
    # The version of each model that was used, by name.
    model_versions: dict[str, int]
    # The time of the injury report that was read for the team (US Eastern), or None when the team has no report.
    report_time: datetime | None
    players: list[GamePlayer]


@dataclass(frozen=True)
class BoxScoreLine:
    player_id: str
    name: str
    played: bool
    minutes: float
    points: float
    rebounds: float
    assists: float
    steals: float = 0.0
    blocks: float = 0.0
    turnovers: float = 0.0
    field_goals_made: float = 0.0
    field_goals_attempted: float = 0.0
    three_pointers_made: float = 0.0
    three_pointers_attempted: float = 0.0
    free_throws_made: float = 0.0
    free_throws_attempted: float = 0.0
    plus_minus: float = 0.0


@dataclass(frozen=True)
class GameBoxScore:
    game_id: str
    team_id: str
    players: list[BoxScoreLine]


@dataclass(frozen=True)
class StatErrors:
    """The mean absolute error (MAE) of the players who played and had a prediction, and their count."""

    points: float
    rebounds: float
    assists: float
    players: int


@dataclass(frozen=True)
class AvailabilityCounts:
    hits: int
    total: int
    played: int


@dataclass(frozen=True)
class GamePredictionError:
    game_id: str
    date: date
    opponent_id: str
    home: bool
    win_chance: float
    won: bool
    correct: bool
    log_loss: float
    brier: float
    stats: StatErrors
    availability: AvailabilityCounts


@dataclass(frozen=True)
class PredictionErrors:
    team_id: str
    game_result_algorithm: str
    player_algorithm: str
    games: list[GamePredictionError]


@dataclass(frozen=True)
class ExpectedWinsSettings:
    """strength_shift is the spread of the unknown strength of a team, in points of margin."""

    simulations: int
    seed: int
    strength_shift: float


@dataclass(frozen=True)
class ExpectedWinsGame:
    game_id: str
    date: date
    opponent_id: str
    home: bool
    win_chance: float


@dataclass(frozen=True)
class WinsProbability:
    wins: int
    exact: float
    simulated: float


@dataclass(frozen=True)
class WinsInterval:
    low: int
    high: int


@dataclass(frozen=True)
class ExpectedWins:
    wins_so_far: int
    games_played: int
    games_left: int
    games: list[ExpectedWinsGame]
    mean: float
    simulated_mean: float
    std: float
    interval: WinsInterval
    distribution: list[WinsProbability]
    max_difference: float
    simulations: int
    seed: int
    seconds: float
    sigma: float
    target_probability: float | None


@dataclass(frozen=True)
class RoleCentre:
    """The mean rates of the players of a role, for 36 minutes."""

    points_per_36: float
    rebounds_per_36: float
    assists_per_36: float


@dataclass(frozen=True)
class RoleSummary:
    role: str
    centre: RoleCentre


@dataclass(frozen=True)
class RolePlayer:
    """x and y place the player on the chart of the roles."""

    player_id: str
    name: str
    own_team: bool
    role: str
    x: float
    y: float


@dataclass(frozen=True)
class PlayerRoles:
    """learned is True when the roles come from the role model, and False when they come from the fixed rules."""

    learned: bool
    roles: list[RoleSummary]
    players: list[RolePlayer]
