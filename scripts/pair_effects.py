"""The model of the pairs: the margin of a stint is the sum of the players plus a small value for each pair of team mates.

A ridge penalty shrinks both parts. The margin counts in points for 48 minutes, and a stint weighs its seconds, so a
penalty of 100 has the weight of 100 games of 48 minutes.
"""
from __future__ import annotations

from itertools import combinations

import numpy as np
import scipy.linalg
from scipy import sparse
from scipy.sparse.linalg import LinearOperator, cg

GAME_SECONDS = 2880


def pairs_of(players):
    return combinations(sorted(players), 2)


def design(stints, keys=None):
    """Return (home column and players, pairs, points for 48 minutes, weights, keys).

    The home team counts +1 and the away team -1. keys = (players, pairs) maps each name to its column. Names that are
    not in the given keys do not count, like a player that the model never saw.
    """
    if keys is None:
        lineups = [*stints.ours, *stints.theirs]
        players = {player: place+1 for place, player in enumerate(sorted({p for lineup in lineups for p in lineup}))}
        pairs = {pair: place for place, pair in enumerate(sorted({q for lineup in set(lineups) for q in pairs_of(lineup)}))}
        keys = players, pairs
    players, pairs = keys
    entries = {'player': ([], [], []), 'pair': ([], [], [])}
    for row, (ours, theirs) in enumerate(zip(stints.ours, stints.theirs)):
        for sign, lineup in ((1.0, ours), (-1.0, theirs)):
            for names, places, (rows, columns, values) in ((lineup, players, entries['player']),
                                                           (pairs_of(lineup), pairs, entries['pair'])):
                for name in names:
                    if name in places:
                        rows.append(row)
                        columns.append(places[name])
                        values.append(sign)
    count = len(stints)
    rows, columns, values = entries['player']
    single = sparse.csr_matrix((values+[1.0]*count, (rows+list(range(count)), columns+[0]*count)),
                               shape=(count, len(players)+1))
    rows, columns, values = entries['pair']
    double = sparse.csr_matrix((values, (rows, columns)), shape=(count, len(pairs)))
    seconds = stints.seconds.to_numpy(float)
    return single, double, stints.change.to_numpy(float)*GAME_SECONDS/seconds, seconds/GAME_SECONDS, keys


def penalties(single, double, player, pair):
    """The home column has almost no penalty."""
    return np.r_[1e-6, np.full(single.shape[1]-1, float(player)), np.full(double.shape[1], float(pair))]


def fit(single, double, target, weights, player, pair=None):
    """Return the values of the home court and players, and of the pairs. pair None leaves the pairs out."""
    x = single if pair is None else sparse.hstack([single, double]).tocsr()
    penalty = penalties(single, double, player, pair or 1.0)[:x.shape[1]]
    turned = x.T.tocsr()
    diagonal = np.asarray(x.multiply(x).T @ weights).ravel()+penalty
    size = x.shape[1]
    normal = LinearOperator((size, size), matvec=lambda b: turned @ (weights*(x @ b))+penalty*b)
    scaled = LinearOperator((size, size), matvec=lambda b: b/diagonal)
    values, failed = cg(normal, turned @ (weights*target), rtol=1e-8, maxiter=5000, M=scaled)
    if failed:
        raise RuntimeError('the fit did not finish')
    parts = np.zeros(double.shape[1])
    if pair is not None:
        parts = values[single.shape[1]:]
    return values[:single.shape[1]], parts


class Likelihood:
    """The chance of the scores for each size of the player and pair values, with the noise at its best size.

    The values are normal around 0, and the spread of a value is the noise divided by the root of its penalty.
    """

    def __init__(self, single, double, target, weights):
        x = sparse.hstack([single, double]).tocsr()
        self.single, self.double, self.count = single, double, len(target)
        weighted = x.multiply(weights[:, None]).tocsr()
        self.normal = np.asarray((x.T @ weighted).todense())
        self.right = np.asarray(weighted.T @ target).ravel()
        self.total = float(weights @ target**2)

    def factor(self, player, pair=None):
        """Return the triangle of the fit, and the part of the score that does not depend on the scores of the games."""
        size = self.single.shape[1]+(self.double.shape[1] if pair is not None else 0)
        penalty = penalties(self.single, self.double, player, pair or 1.0)[:size]
        matrix = self.normal[:size, :size].copy()
        matrix[np.diag_indices(size)] += penalty
        factor = scipy.linalg.cholesky(matrix, lower=True, overwrite_a=True, check_finite=False)
        return factor, 2*np.log(np.diag(factor)).sum()-np.log(penalty).sum()

    def score(self, player, pair=None):
        """Return (minus 2 log likelihood without its constant part, spread of the noise in points for 48 minutes)."""
        factor, determinant = self.factor(player, pair)
        score, noise = likelihood(factor, determinant, self.right[:, None], np.array([self.total]), self.count)
        return float(score[0]), float(noise[0])


def likelihood(factor, determinant, right, totals, count):
    """Return minus 2 log likelihood and the spread of the noise, for each column of right."""
    solved = scipy.linalg.solve_triangular(factor, right[:len(factor)], lower=True, check_finite=False)
    noise = (totals-(solved**2).sum(axis=0))/count
    return count*np.log(noise)+determinant, np.sqrt(noise)
