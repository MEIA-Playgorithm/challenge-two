"""Association rules of a team: who is on court and who sits, in each minute of its games.

A basket is 1 team minute. It holds "on" for each of the 5 players on court and "sits" for each other player who plays in
that game. Apriori finds the frequent sets. The usual lift expects independent items, but only 5 players fit on the
court, so 2 players meet less than independent items. The chance here is a random order of lineups in which each player
keeps his minutes of the game.
"""
from __future__ import annotations

from itertools import combinations

import numpy as np

FIVE = 5


def apriori(baskets, minimum, largest=3):
    """Return the support of each set of at most largest items in at least the share minimum of the baskets.

    baskets is a table of True and False with 1 row for each basket. A set is a tuple of column numbers in order.
    """
    baskets = np.asarray(baskets, dtype=bool)
    count = len(baskets)
    kept = {(item,): baskets[:, item] for item in range(baskets.shape[1])}
    kept = {items: rows for items, rows in kept.items() if rows.sum() >= minimum*count}
    support = {items: rows.sum()/count for items, rows in kept.items()}
    for size in range(2, largest+1):
        names = sorted(kept)
        found = {}
        for number, first in enumerate(names):
            for second in names[number+1:]:
                if first[:-1] != second[:-1]:
                    break
                items = (*first, second[-1])
                # Every smaller set of a frequent set is frequent.
                if any(part not in kept for part in combinations(items, size-1)):
                    continue
                rows = kept[first] & kept[second]
                if rows.sum() >= minimum*count:
                    found[items] = rows
        support |= {items: rows.sum()/count for items, rows in found.items()}
        kept = found
    return support


def rules(support, confidence):
    """Return (if, then, support, confidence, lift) for each rule with 1 item in its second part."""
    result = []
    for items, share in support.items():
        for then in items if len(items) > 1 else ():
            rest = tuple(item for item in items if item != then)
            sure = share/support[rest]
            if sure >= confidence:
                result.append((rest, then, share, sure, sure/support[then,]))
    return result


def chance_together(shares, rounds=200):
    """Return the share of the minutes that each 2 players meet by chance, from the share that each one plays.

    The shares add up to 5. The random lineups are the most even ones that keep every share (maximum entropy).
    """
    shares = np.clip(np.asarray(shares, dtype=float), 1e-4, 1-1e-4)
    shares = shares*FIVE/shares.sum()
    lineups = np.array([[player in lineup for player in range(len(shares))]
                        for lineup in combinations(range(len(shares)), FIVE)], dtype=float)
    logs = np.log(shares/np.maximum(1-shares, 1e-4))
    for _ in range(rounds):
        chance = np.exp(lineups @ logs-(lineups @ logs).max())
        chance /= chance.sum()
        now = chance @ lineups
        if np.abs(now-shares).max() < 1e-4:
            break
        # A step on the log odds stays stable for a player who almost never rests.
        logs += np.log(shares/now)-np.log(np.maximum(1-shares, 1e-4)/np.maximum(1-now, 1e-9))
    return (lineups*chance[:, None]).T @ lineups
