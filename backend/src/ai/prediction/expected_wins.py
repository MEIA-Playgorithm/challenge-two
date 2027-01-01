from math import sqrt
from statistics import NormalDist

import numpy as np

# The number of strength shifts that stand for the whole normal distribution.
SHIFT_PARTS = 41


def exact_distribution(chances: list[float]) -> list[float]:
    """Return the Poisson-binomial distribution: the probability of each number of wins, from 0 to len(chances)."""
    probabilities = [1.0]
    for chance in chances:
        next_probabilities = [0.0] * (len(probabilities) + 1)
        for wins, probability in enumerate(probabilities):
            next_probabilities[wins] += probability * (1 - chance)
            next_probabilities[wins + 1] += probability * chance
        probabilities = next_probabilities
    return probabilities


def simulate_wins(margins: list[float], sigma: float, shift: float, simulations: int, seed: int) -> np.ndarray:
    """Return the number of wins of each simulated season.

    Each season draws 1 strength shift of the team, which moves the margin of all its games, and then the margin of
    each game. margins are the predicted margins, sigma the whole spread of the margin of 1 game and shift the part of
    it that comes from the strength.
    """
    generator = np.random.default_rng(seed)
    strength = generator.normal(0, shift, (simulations, 1))
    luck = generator.normal(0, luck_spread(sigma, shift), (simulations, len(margins)))
    return (np.array(margins) + strength + luck > 0).sum(axis=1)


def simulated_distribution(wins: np.ndarray, games: int) -> list[float]:
    """Return the share of runs for each number of wins, from 0 to games."""
    return (np.bincount(wins, minlength=games + 1) / len(wins)).tolist()


def mean_and_deviation(distribution: list[float]) -> tuple[float, float]:
    """Return the mean and the standard deviation of a distribution of the number of wins."""
    wins = np.arange(len(distribution))
    mean = float(wins @ np.array(distribution))
    return mean, float(np.sqrt((wins - mean) ** 2 @ np.array(distribution)))


def percentile_interval(wins: np.ndarray, level: float) -> tuple[int, int]:
    """Return the low and high numbers of wins that hold the share `level` of the runs, with equal tails."""
    # inverted_cdf takes a value from the runs, so the bounds are integers and cover at least the share `level`.
    tail = (1 - level) / 2 * 100
    low = np.percentile(wins, tail, method="inverted_cdf")
    high = np.percentile(wins, 100 - tail, method="inverted_cdf")
    return int(low), int(high)


def luck_spread(sigma: float, shift: float) -> float:
    """Return the spread of 1 game without the strength shift: sigma holds both, so the win chances do not change."""
    return sqrt(sigma**2 - shift**2)


def shift_points(shift: float) -> list[float]:
    """Return equally likely team strength shifts, in points of margin: the middles of equal parts of a normal."""
    if not shift:
        return [0.0]
    strength = NormalDist(0, shift)
    return [strength.inv_cdf((part + 0.5) / SHIFT_PARTS) for part in range(SHIFT_PARTS)]


def wins_distribution(margins: list[float], sigma: float, shift: float) -> list[float]:
    """Return the probability of each number of wins, when 1 unknown strength shift moves the margin of every game.

    margins are the predicted margins, sigma is the whole spread of the margin of 1 game and shift is the part of it that
    comes from the strength. Given a shift the games are independent, so the answer is the mean of the exact
    distributions over the shifts.
    """
    game = NormalDist(0, luck_spread(sigma, shift))
    parts = [exact_distribution([game.cdf(margin + move) for margin in margins]) for move in shift_points(shift)]
    return np.mean(parts, axis=0).tolist()
