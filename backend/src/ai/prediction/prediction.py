from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class WinChance:
    game_id: str
    home: bool
    win_probability: float
    technique: str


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
class GamePlayer:
    player_id: str
    name: str
    position: str
    age: float | None
    minutes: float | None
    points: float | None
    rebounds: float | None
    assists: float | None
    plus_minus_per_48: float | None
    fatigue: float
    days_since_last_game: int | None
    form: float
    availability: float
    prediction: PlayerPrediction | None
    spread: StatLine | None


@dataclass(frozen=True)
class GamePlayers:
    game_id: str
    team_id: str
    date: date
    technique: str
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


@dataclass(frozen=True)
class GameBoxScore:
    game_id: str
    team_id: str
    players: list[BoxScoreLine]


@dataclass(frozen=True)
class StatErrorSums:
    """The sum of the absolute errors of the players who played and had a prediction, and their count."""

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
    stats: StatErrorSums
    availability: AvailabilityCounts


@dataclass(frozen=True)
class PredictionErrors:
    team_id: str
    game_result_technique: str
    player_technique: str
    games: list[GamePredictionError]


@dataclass(frozen=True)
class ExpectedWinsSettings:
    simulations: int
    seed: int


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
    actual_final_wins: int
    simulations: int
    seed: int
    seconds: float
