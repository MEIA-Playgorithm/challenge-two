"""The search methods of scripts/study_search_methods.py, on the plan problems of the app.

A problem has 1 item for each player. The search picks 1 option for each item, so a plan is a list of option numbers.
Every method gets the same fitness as the app: the value minus the value spread for each unit of distance outside the
limits. A Judge counts each plan that a method scores and stops the method when the budget is spent.
"""
from __future__ import annotations

import math
import random
import sys
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'decisions'/'src'))
from genetic_algorithm import (  # noqa: E402
    ELITES, GENERATIONS, MUTATION_RATE, POPULATION, RUNS, SMALLEST_GAIN, TOURNAMENT, Item, Limit, Option, largest_uses,
    value_spread,
)

STEP = 4
GAME = 48
SLOTS = ('G', 'F', 'C')


class BudgetSpent(Exception):
    """The method scored as many plans as it may."""


@dataclass(frozen=True)
class Problem:
    """The options are padded with copies of the last one, so every item has the same number of rows.

    pairs[i][j] is the value of each minute that the players i and j share, or None in the problem of the app. We take
    the shared minutes of 2 players as the product of their minutes divided by 48.
    """

    names: list[list[str]]
    values: np.ndarray
    uses: np.ndarray
    lower: np.ndarray
    upper: np.ndarray
    largest: np.ndarray
    spread: float
    pairs: np.ndarray | None = None

    @cached_property
    def sizes(self):
        return [len(names) for names in self.names]

    @cached_property
    def minutes(self):
        return self.uses[:, :, 0]

    @cached_property
    def moves(self):
        """Every change of 2 items: item 1, option 1, item 2, option 2, and the number of the pair of items."""
        parts = []
        for number, (first, second) in enumerate((i, j) for i in range(len(self.sizes)) for j in range(i)):
            one, two = np.meshgrid(range(self.sizes[first]), range(self.sizes[second]), indexing='ij')
            parts.append(np.stack([np.full(one.size, first), one.ravel(), np.full(one.size, second), two.ravel(),
                                   np.full(one.size, number)]))
        return np.concatenate(parts, axis=1)

    def distances(self, totals):
        """Return how far the totals are outside the limits. 0 is inside."""
        outside = np.maximum(self.lower-totals, 0)+np.maximum(totals-self.upper, 0)
        return (outside/self.largest).sum(axis=-1)

    def score(self, plans):
        """Return the value and the distance of each plan."""
        items = np.arange(plans.shape[1])
        values = self.values[items, plans].sum(axis=1)
        if self.pairs is not None:
            minutes = self.minutes[items, plans]
            values = values+((minutes@self.pairs)*minutes).sum(axis=1)/2/GAME
        return values, self.distances(self.uses[items, plans].sum(axis=1))


def build(items, limits, pairs=None):
    """Return the problem of the items and limits that the backend sends to the decisions service."""
    kept = [Item(item['name'], [Option(**option) for option in item['options']]) for item in items]
    bounds = [Limit(**limit) for limit in limits]
    if limits[0]['resource'] != 'minutes':
        raise ValueError('the first limit must be the minutes')
    most = max(len(item.options) for item in kept)
    padded = [item.options+[item.options[-1]]*(most-len(item.options)) for item in kept]
    return Problem(
        names=[[option.name for option in item.options] for item in kept],
        values=np.array([[option.value for option in options] for options in padded]),
        uses=np.array([[[option.uses.get(limit.resource, 0) for limit in bounds] for option in options]
                       for options in padded], dtype=float),
        lower=np.array([-math.inf if limit.lower is None else limit.lower for limit in bounds]),
        upper=np.array([math.inf if limit.upper is None else limit.upper for limit in bounds]),
        largest=np.array([largest_uses(kept, bounds)[limit.resource] for limit in bounds]),
        spread=value_spread(kept), pairs=pairs)


class Judge:
    """Count the scored plans and keep the best plan inside the limits. trace holds (plans scored, best value)."""

    def __init__(self, budget=None):
        self.budget, self.used, self.best, self.plan, self.trace = budget, 0, None, None, []

    def keep(self, value, plan):
        if self.best is None or value > self.best+SMALLEST_GAIN:
            self.best, self.plan = float(value), list(plan)
            self.trace.append((self.used, self.best))

    def spend(self, count=1):
        self.used += count
        if self.budget is not None and self.used >= self.budget:
            raise BudgetSpent

    def population(self, problem, plans):
        """Score plans, as many as the budget still allows, and return their values and distances."""
        if self.budget is not None:
            plans = plans[:self.budget-self.used]
        values, distances = problem.score(plans)
        inside = np.flatnonzero(distances == 0)
        if len(inside):
            best = inside[np.argmax(values[inside])]
            self.used += int(best)+1
            self.keep(values[best], plans[best].tolist())
            self.used -= int(best)+1
        self.spend(len(plans))
        return values, distances


def random_plans(problem, count, rng):
    return np.stack([rng.integers(size, size=count) for size in problem.sizes], axis=1)


def random_search(problem, judge, seed):
    rng = np.random.default_rng(seed)
    while True:
        judge.population(problem, random_plans(problem, POPULATION, rng))


def greedy_plan(problem, judge):
    """Build 1 plan and return it, or None: the 5 starts that add most, then the minutes that add most for each minute."""
    plan = [names.index('bench') if 'bench' in names else 0 for names in problem.names]
    minutes = problem.minutes

    def change(changes, by_minute):
        """Make the change (item, option) with the most value and return its item, or None without changes."""
        if not changes:
            return None
        plans = np.array([plan]*(len(changes)+1))
        for row, (item, option) in enumerate(changes):
            plans[row, item] = option
        values, _ = problem.score(plans)
        judge.spend(len(changes))
        gains = values[:-1]-values[-1]
        if by_minute:
            gains = gains/[minutes[item, option]-minutes[item, plan[item]] for item, option in changes]
        item, option = changes[int(np.argmax(gains))]
        plan[item] = option
        return item

    started = {}
    slots = {slot: int(problem.lower[2+number]) for number, slot in enumerate(SLOTS)}
    while any(slots.values()):
        starts = [(item, next(number for number, name in enumerate(names) if name.startswith(f'start_{slot}_')))
                  for item, names in enumerate(problem.names) if item not in started
                  for slot, left in slots.items() if left and any(name.startswith(f'start_{slot}_') for name in names)]
        item = change(starts, by_minute=False)
        if item is None:
            return None
        started[item] = problem.names[item][plan[item]].split('_')[1]
        slots[started[item]] -= 1
    while (left := problem.lower[0]-sum(minutes[item, option] for item, option in enumerate(plan))) > 0:
        playing = sum(minutes[item, option] > 0 for item, option in enumerate(plan))
        more = []
        for item, names in enumerate(problem.names):
            now = minutes[item, plan[item]]
            role = f'start_{started[item]}' if item in started else 'play'
            if now == 0 and playing >= problem.upper[1]:
                continue
            following = [number for number, name in enumerate(names)
                         if name.startswith(role+'_') and now < minutes[item, number] <= now+left]
            more.extend((item, number) for number in following[:1])
        if change(more, by_minute=True) is None:
            return None
    return plan


def greedy(problem, judge, seed):
    """The greedy plan. It scores few plans and leaves the rest of the budget."""
    del seed
    plan = greedy_plan(problem, judge)
    if plan is not None:
        values, distances = problem.score(np.array([plan]))
        if distances[0] == 0:
            judge.keep(values[0], plan)


class Walk:
    """A plan that changes 1 or 2 players at a time. A neighbour costs few sums, because only the changes count."""

    def __init__(self, problem, judge, rng):
        self.problem, self.judge, self.rng = problem, judge, rng
        self.values = problem.values.tolist()
        self.uses = [[tuple(row) for row in item] for item in problem.uses.tolist()]
        self.bounds = list(zip(problem.lower.tolist(), problem.upper.tolist(), problem.largest.tolist()))
        self.pairs = None if problem.pairs is None else (problem.pairs/GAME).tolist()
        self.items = [item for item, size in enumerate(problem.sizes) if size > 1]
        self.start([rng.randrange(size) for size in problem.sizes])

    def start(self, plan):
        self.plan = plan
        values, _ = self.problem.score(np.array([plan]))
        self.value = float(values[0])
        self.totals = [sum(self.uses[item][option][k] for item, option in enumerate(plan))
                       for k in range(len(self.bounds))]
        self.fitness = self.see(self.value, self.totals, ())
        self.shared()

    def shared(self):
        """Keep the value of 1 more minute of each player from the players he shares the court with."""
        if self.pairs is not None:
            minutes = [self.uses[item][option][0] for item, option in enumerate(self.plan)]
            self.field = [sum(a*b for a, b in zip(row, minutes)) for row in self.pairs]

    def see(self, value, totals, changes):
        """Count a plan and return its fitness."""
        distance = 0.0
        for total, (lower, upper, largest) in zip(totals, self.bounds):
            if total < lower:
                distance += (lower-total)/largest
            elif total > upper:
                distance += (total-upper)/largest
        judge = self.judge
        if distance == 0 and (judge.best is None or value > judge.best+SMALLEST_GAIN):
            plan = self.plan.copy()
            for item, option in changes:
                plan[item] = option
            judge.used += 1
            judge.keep(value, plan)
            judge.used -= 1
        judge.spend()
        return value-self.problem.spread*distance

    def neighbour(self):
        """Score a random change of 1 or 2 players and return (fitness, value, totals, changes)."""
        rng = self.rng
        # Each count of players has the same chance. An exact total of minutes needs 2 changes that balance.
        chosen = rng.sample(self.items, 2) if rng.random() < 0.5 else (rng.choice(self.items),)
        value, totals, changes, moved = self.value, self.totals, [], []
        for item in chosen:
            now = self.plan[item]
            option = rng.randrange(self.problem.sizes[item]-1)
            option += option >= now
            old, new = self.uses[item][now], self.uses[item][option]
            value += self.values[item][option]-self.values[item][now]
            totals = [total+b-a for total, a, b in zip(totals, old, new)]
            changes.append((item, option))
            if self.pairs is not None:
                value += (new[0]-old[0])*self.field[item]
                moved.append(new[0]-old[0])
        if len(moved) == 2:
            value += moved[0]*moved[1]*self.pairs[chosen[0]][chosen[1]]
        return self.see(value, totals, changes), value, totals, changes

    def go(self, neighbour):
        self.fitness, self.value, self.totals, changes = neighbour
        for item, option in changes:
            self.plan[item] = option
        self.shared()


def hill_climbing(problem, judge, seed, patience=1000):
    """Take each random neighbour that is better. After patience neighbours with no gain, start from a new random plan."""
    rng = random.Random(seed)
    walk = Walk(problem, judge, rng)
    failed = 0
    while True:
        neighbour = walk.neighbour()
        if neighbour[0] > walk.fitness+SMALLEST_GAIN:
            walk.go(neighbour)
            failed = 0
        else:
            failed += 1
            if failed >= patience:
                walk.start([rng.randrange(size) for size in problem.sizes])
                failed = 0


def simulated_annealing(problem, judge, seed, hot=0.1, cold=0.001):
    """Take a worse neighbour with the chance exp(loss / temperature). The temperature falls over the whole budget.

    hot and cold are the first and the last temperature, as shares of the value spread.
    """
    rng = random.Random(seed)
    walk = Walk(problem, judge, rng)
    while True:
        temperature = problem.spread*hot*(cold/hot)**(judge.used/judge.budget)
        neighbour = walk.neighbour()
        gain = neighbour[0]-walk.fitness
        if gain >= 0 or rng.random() < math.exp(gain/temperature):
            walk.go(neighbour)


def tabu_search(problem, judge, seed, candidates=100, tenure=10):
    """Go to the best of some random neighbours, also when it is worse.

    A player cannot go back to an option that he left in the last tenure steps, except for a new best plan.
    """
    rng = random.Random(seed)
    walk = Walk(problem, judge, rng)
    banned, step = {}, 0
    while True:
        step += 1
        best = None
        for _ in range(candidates):
            before = judge.best
            neighbour = walk.neighbour()
            if best is not None and neighbour[0] <= best[0]:
                continue
            if judge.best == before and any(banned.get(change, 0) >= step for change in neighbour[3]):
                continue
            best = neighbour
        if best is not None:
            for item, _ in best[3]:
                banned[item, walk.plan[item]] = step+tenure
            walk.go(best)


def local_search(problem, judge, plan):
    """The local search of the app: make the best change of 1 or 2 players until no change helps.

    In the problem of the app it counts only the changes that the app scores: the app skips a change with less value than
    the best one so far. The count is a little above the real one, because the app also learns inside a pair of players.
    """
    plan = np.array(plan)
    first, one, second, two, number = problem.moves
    minutes, items = problem.minutes, np.arange(len(plan))
    starts = np.flatnonzero(np.diff(number, prepend=-1))
    while True:
        values, distances = problem.score(plan[None])
        value, distance = values[0], distances[0]
        gains = (problem.values[first, one]-problem.values[first, plan[first]]
                 + problem.values[second, two]-problem.values[second, plan[second]])
        totals = (problem.uses[items, plan].sum(axis=0)+problem.uses[first, one]-problem.uses[first, plan[first]]
                  + problem.uses[second, two]-problem.uses[second, plan[second]])
        if problem.pairs is not None:
            field = problem.pairs@minutes[items, plan]/GAME
            a = minutes[first, one]-minutes[first, plan[first]]
            b = minutes[second, two]-minutes[second, plan[second]]
            gains = gains+a*field[first]+b*field[second]+a*b*problem.pairs[first, second]/GAME
        after = problem.distances(totals)
        if distance == 0:
            allowed = np.where(after == 0, gains, -np.inf)
            best = int(np.argmax(allowed))
            scored = len(gains)
            if problem.pairs is None:
                known = np.maximum.accumulate(np.maximum(np.maximum.reduceat(allowed, starts), SMALLEST_GAIN))
                scored = int((gains > np.concatenate([[SMALLEST_GAIN], known[:-1]])[number]).sum())
            better = allowed[best] > SMALLEST_GAIN
        else:
            best = int(np.lexsort((gains, -after))[-1])
            scored = len(gains)
            better = (distance-after[best], gains[best]) > (0.0, SMALLEST_GAIN)
        if better:
            plan = plan.copy()
            plan[first[best]], plan[second[best]] = one[best], two[best]
            if after[best] == 0 and (judge.budget is None or judge.used+scored <= judge.budget):
                judge.used += scored
                judge.keep(value+gains[best], plan.tolist())
                judge.used -= scored
        judge.spend(scored)
        if not better:
            return plan


def local_search_restarts(problem, judge, seed):
    """The local search of the app from random plans, again and again, with no genetic algorithm before it."""
    rng = np.random.default_rng(seed)
    while True:
        local_search(problem, judge, random_plans(problem, 1, rng)[0])


@dataclass(frozen=True)
class Genetic:
    """The parts of the genetic algorithm. The first values are the ones of the app."""

    runs: int = RUNS
    generations: int = GENERATIONS
    crossover: bool = True
    mutation: float = MUTATION_RATE
    elites: int = ELITES
    local: bool = True
    # Without selection, each parent is a random plan of the population.
    tournament: int = TOURNAMENT


def genetic_algorithm(problem, judge, seed, parts=Genetic()):
    """The genetic algorithm of decisions/src/genetic_algorithm.py, with parts that can be switched off."""
    rng = np.random.default_rng(seed)
    items = len(problem.sizes)
    sizes = np.array(problem.sizes)
    for _ in range(parts.runs):
        plans = random_plans(problem, POPULATION, rng)
        best, best_value = None, -math.inf
        for generation in range(parts.generations):
            values, distances = judge.population(problem, plans)
            order = np.argsort(-(values-problem.spread*distances), kind='stable')
            inside = np.where(distances == 0, values, -np.inf)
            if inside.max() > best_value:
                best, best_value = plans[np.argmax(inside)], inside.max()
            ranked = plans[order]
            if generation == parts.generations-1:
                break
            children = POPULATION-parts.elites
            parents = rng.integers(POPULATION, size=(2, children, parts.tournament)).min(axis=2)
            plans = ranked[parents[0]]
            if parts.crossover:
                plans = np.where(rng.random((children, items)) < 0.5, plans, ranked[parents[1]])
            mutated = rng.random((children, items)) < parts.mutation
            plans = np.where(mutated, rng.integers(sizes, size=(children, items)), plans)
            plans = np.concatenate([ranked[:parts.elites], plans])
        if parts.local:
            local_search(problem, judge, ranked[0] if best is None else best)


def exact_value(problem):
    """Return the best value of a problem with no pairs, or None: dynamic programming over the players.

    A state holds the minutes, the players and the starters of each slot so far. So it holds all that the limits need.
    """
    if problem.pairs is not None:
        raise ValueError('the value of a pair does not fit in the state')
    whole = problem.uses.copy()
    whole[:, :, 0] /= STEP
    whole = whole.astype(int)
    top = [int(problem.upper[0]//STEP), *problem.upper[1:].astype(int)]
    best = np.full([size+1 for size in top], -np.inf)
    best[(0,)*len(top)] = 0
    for item, size in enumerate(problem.sizes):
        after = np.full_like(best, -np.inf)
        for option in range(size):
            use = whole[item, option]
            if any(amount > most for amount, most in zip(use, top)):
                continue
            to = tuple(slice(amount, None) for amount in use)
            before = tuple(slice(None, most+1-amount) for amount, most in zip(use, top))
            np.maximum(after[to], best[before]+problem.values[item, option], out=after[to])
        best = after
    least = [math.ceil(problem.lower[0]/STEP), *np.maximum(problem.lower[1:], 0).astype(int)]
    value = best[tuple(slice(low, None) for low in least)].max()
    return None if value == -np.inf else float(value)


METHODS = {'random': random_search, 'greedy': greedy, 'hill_climbing': hill_climbing, 'local': local_search_restarts,
           'simulated_annealing': simulated_annealing, 'tabu': tabu_search, 'genetic': genetic_algorithm}
