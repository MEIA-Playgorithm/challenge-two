"""How good the spread of the final wins is: the share of the teams inside their interval, and the CRPS."""

from dataclasses import dataclass

import numpy as np

from ai.prediction.expected_wins import wins_distribution


@dataclass(frozen=True)
class TeamOutlook:
    """The predicted margins of the games that a team has left, and the games that it really won of them."""

    margins: list[float]
    wins: int


@dataclass(frozen=True)
class SpreadScore:
    """coverage: the share of the teams inside their 90% interval. mae: the error of the expected wins."""

    teams: int
    coverage: float
    width: float
    mae: float
    crps: float


def interval(distribution: np.ndarray, level: float) -> tuple[int, int]:
    """Return the numbers of wins that hold the share `level` of the distribution, with equal tails."""
    cumulative = np.cumsum(distribution)
    tail = (1 - level) / 2
    return int(np.searchsorted(cumulative, tail)), int(np.searchsorted(cumulative, 1 - tail))


def ranked_score(distribution: np.ndarray, wins: int) -> float:
    """Return the CRPS: the squared distance between the cumulative distribution and the real result, summed."""
    return float(((np.cumsum(distribution) - (np.arange(len(distribution)) >= wins)) ** 2).sum())


def score_spread(outlooks: list[TeamOutlook], sigma: float, shift: float, level: float = 0.9) -> SpreadScore:
    inside, widths, errors, scores = [], [], [], []
    for outlook in outlooks:
        distribution = np.array(wins_distribution(outlook.margins, sigma, shift))
        low, high = interval(distribution, level)
        inside.append(low <= outlook.wins <= high)
        widths.append(high - low)
        errors.append(abs(float(distribution @ np.arange(len(distribution))) - outlook.wins))
        scores.append(ranked_score(distribution, outlook.wins))
    return SpreadScore(
        teams=len(outlooks),
        coverage=float(np.mean(inside)),
        width=float(np.mean(widths)),
        mae=float(np.mean(errors)),
        crps=float(np.mean(scores)),
    )
