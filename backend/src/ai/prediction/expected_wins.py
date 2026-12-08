import numpy as np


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


def simulate_wins(chances: list[float], simulations: int, seed: int) -> np.ndarray:
    """Return the number of wins of each simulated run. Each game is a win with its chance."""
    generator = np.random.default_rng(seed)
    draws = generator.random((simulations, len(chances)))
    return (draws < np.array(chances)).sum(axis=1)


def simulated_distribution(wins: np.ndarray, games: int) -> list[float]:
    """Return the share of runs for each number of wins, from 0 to games."""
    return (np.bincount(wins, minlength=games + 1) / len(wins)).tolist()


def standard_deviation(chances: list[float]) -> float:
    return float(np.sqrt(sum(chance * (1 - chance) for chance in chances)))


def percentile_interval(wins: np.ndarray, level: float) -> tuple[int, int]:
    """Return the low and high numbers of wins that hold the share `level` of the runs, with equal tails."""
    # inverted_cdf takes a value from the runs, so the bounds are integers and cover at least the share `level`.
    tail = (1 - level) / 2 * 100
    low = np.percentile(wins, tail, method="inverted_cdf")
    high = np.percentile(wins, 100 - tail, method="inverted_cdf")
    return int(low), int(high)
