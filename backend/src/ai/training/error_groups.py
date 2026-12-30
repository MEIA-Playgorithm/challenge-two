"""The validation errors of the small and of the large predictions, for the 80% ranges of the player model."""

import numpy as np

from ai.training.evidence_types import ErrorGroup

GROUPS = 8
# A group needs enough errors to give its 10% and 90% points.
GROUP_ROWS = 100


def error_groups(actual: np.ndarray, predicted: np.ndarray) -> list[ErrorGroup]:
    """Return GROUPS groups with the same number of rows, from the smallest predictions to the largest.

    A star misses his prediction by more points than a player of the bench, so each group has its own errors.
    """
    if len(predicted) < GROUPS * GROUP_ROWS:
        return []
    edges = np.unique(np.quantile(predicted, np.linspace(0, 1, GROUPS + 1))[1:-1])
    places = np.digitize(predicted, edges, right=True)
    groups = []
    for place in np.unique(places):
        low, high = np.quantile((actual - predicted)[places == place], [0.1, 0.9])
        up_to = float(edges[place]) if place < len(edges) else None
        groups.append(ErrorGroup(up_to, float(min(low, 0.0)), float(max(high, 0.0))))
    return groups
