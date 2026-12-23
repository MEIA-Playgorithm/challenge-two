"""How good the win chances of the predicted margins are: calibration, confusion and ROC curve."""

from dataclasses import dataclass
from statistics import NormalDist

import numpy as np

BINS = 10
ROC_THRESHOLDS = 101


@dataclass(frozen=True)
class Bin:
    """The mean said chance of the games of a bin, the share that the home team won, and the number of games."""

    predicted: float
    observed: float
    n: int


@dataclass(frozen=True)
class Calibration:
    """ece is the expected calibration error: the mean gap between said and observed, weighted by games."""

    bins: list[Bin]
    ece: float


@dataclass(frozen=True)
class Outcome:
    """confusion has the rows "home lost" and "home won", and the columns "said lost" and "said won".

    Each point of roc is (false alarm rate, hit rate).
    """

    calibration: Calibration
    confusion: list[list[int]]
    roc: list[tuple[float, float]]


def outcome(predicted_margins: np.ndarray, actual_margins: np.ndarray, residual_std: float) -> Outcome:
    """Turn each home margin into the win chance of the app and compare it with the winner."""
    # The chance that a normal margin with this mean and spread is above 0.
    spread = NormalDist(0.0, residual_std)
    chances = np.array([spread.cdf(margin) for margin in predicted_margins])
    won = actual_margins > 0

    bins = []
    # A chance of 1 belongs to the last bin.
    bin_of_game = np.minimum((chances * BINS).astype(int), BINS - 1)
    for number in range(BINS):
        games = bin_of_game == number
        if games.any():
            bins.append(Bin(float(chances[games].mean()), float(won[games].mean()), int(games.sum())))
    ece = sum(item.n * abs(item.observed - item.predicted) for item in bins) / len(chances)

    said = chances > 0.5
    confusion = [
        [int(((won == actual) & (said == guess)).sum()) for guess in (False, True)] for actual in (False, True)
    ]

    winners, losers = max(won.sum(), 1), max((~won).sum(), 1)
    roc = []
    for threshold in np.linspace(1.0, 0.0, ROC_THRESHOLDS):
        alarms = chances >= threshold
        roc.append((float((alarms & ~won).sum() / losers), float((alarms & won).sum() / winners)))
    return Outcome(Calibration(bins, float(ece)), confusion, roc)
