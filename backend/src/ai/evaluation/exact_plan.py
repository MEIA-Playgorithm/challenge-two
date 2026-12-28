"""The exact best value of a genetic algorithm problem, to measure how close the genetic algorithm comes.

It is only a yardstick for the evaluation. The app plans with the genetic algorithm.
"""

from math import gcd

import numpy as np


def best_value(items: list[dict], limits: list[dict]) -> float | None:
    """Return the best total value inside every limit, or None when no choice fits.

    Dynamic programming over the items: a table holds the best value for each amount used of each resource. Each limit
    needs an upper bound and each use is a whole number.
    """
    resources = [limit["resource"] for limit in limits]
    options = [option for item in items for option in item["options"]]
    # The amounts are counted in the largest unit that fits every use, for example blocks of 4 minutes.
    units = [gcd(*(option["uses"].get(name, 0) for option in options)) or 1 for name in resources]
    sizes = [limit["upper"] // unit + 1 for limit, unit in zip(limits, units, strict=True)]
    table = np.full(sizes, -np.inf)
    table[(0,) * len(sizes)] = 0.0
    for item in items:
        following = np.full(sizes, -np.inf)
        for option in item["options"]:
            shift = [option["uses"].get(name, 0) // unit for name, unit in zip(resources, units, strict=True)]
            if any(step >= size for step, size in zip(shift, sizes, strict=True)):
                continue
            after = tuple(slice(step, None) for step in shift)
            before = tuple(slice(None, size - step) for step, size in zip(shift, sizes, strict=True))
            following[after] = np.maximum(following[after], table[before] + option["value"])
        table = following
    inside = tuple(
        slice(-(-(limit.get("lower") or 0) // unit), None) for limit, unit in zip(limits, units, strict=True)
    )
    best = float(table[inside].max(initial=-np.inf))
    return None if best == -np.inf else best
