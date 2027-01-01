"""The genetic algorithm: choose 1 option for each item so that the total value is high and the limits hold.

A chromosome is a list with the index of the chosen option of each item. The genetic algorithm explores the choices in a few
separate runs, and a local search finishes the best chromosome of each run.
"""

import random
from dataclasses import dataclass, field
from itertools import combinations

from pydantic import FiniteFloat

from errors import BadRequestError

POPULATION = 200
# Short runs from different first populations find the best choice more often than 1 long run.
RUNS = 3
GENERATIONS = 34
TOURNAMENT = 3
ELITES = 2
MUTATION_RATE = 0.05
SEED = 42
# A smaller gain is rounding and not a better choice.
SMALLEST_GAIN = 1e-9


@dataclass(frozen=True)
class Option:
    name: str
    value: FiniteFloat
    uses: dict[str, FiniteFloat] = field(default_factory=dict)


@dataclass(frozen=True)
class Item:
    name: str
    options: list[Option]


@dataclass(frozen=True)
class Limit:
    resource: str
    lower: FiniteFloat | None = None
    upper: FiniteFloat | None = None


@dataclass(frozen=True)
class GeneticAlgorithmResult:
    choices: dict[str, str]
    value: float
    feasible: bool
    history: list[float | None]


def check_items(items: list[Item]) -> None:
    if not items:
        raise BadRequestError("items must hold at least 1 item")
    if len({item.name for item in items}) != len(items):
        raise BadRequestError("item names must be unique")
    for item in items:
        if not item.options:
            raise BadRequestError(f"item {item.name} has no option")
        if len({option.name for option in item.options}) != len(item.options):
            raise BadRequestError(f"option names of item {item.name} must be unique")


def check_limits(items: list[Item], limits: list[Limit]) -> None:
    if len({limit.resource for limit in limits}) != len(limits):
        raise BadRequestError("limit resources must be unique")
    used = {resource for item in items for option in item.options for resource in option.uses}
    for limit in limits:
        if limit.resource not in used:
            raise BadRequestError(f"unknown resource {limit.resource} in limits")
        if limit.lower is None and limit.upper is None:
            raise BadRequestError(f"limit {limit.resource} needs a lower or an upper bound")
        if limit.lower is not None and limit.upper is not None and limit.lower > limit.upper:
            raise BadRequestError(f"limit {limit.resource} has a lower bound above its upper bound")


def chosen_options(items: list[Item], chromosome: list[int]) -> list[Option]:
    return [item.options[gene] for item, gene in zip(items, chromosome, strict=True)]


def value_spread(items: list[Item]) -> float:
    """Return the largest difference between the best and the worst value of an item, or 1 when there is none."""
    spread = max(
        max(option.value for option in item.options) - min(option.value for option in item.options) for item in items
    )
    return spread or 1


def largest_uses(items: list[Item], limits: list[Limit]) -> dict[str, float]:
    """Return the largest use of each limited resource by 1 option, or 1 when it is not above 0."""
    largest = {}
    for limit in limits:
        use = max(option.uses.get(limit.resource, 0) for item in items for option in item.options)
        largest[limit.resource] = use if use > 0 else 1
    return largest


def total_uses(options: list[Option], limits: list[Limit]) -> list[float]:
    return [sum(option.uses.get(limit.resource, 0) for option in options) for limit in limits]


def distance_outside(totals: list[float], limits: list[Limit], largest: dict[str, float]) -> float:
    """Return how far the totals are outside the limits, added over all limits. It is 0 inside every limit.

    The distance of a limit is measured in the largest use of its resource by 1 option.
    """
    distance = 0.0
    for limit, total in zip(limits, totals, strict=True):
        if limit.lower is not None and total < limit.lower:
            distance += (limit.lower - total) / largest[limit.resource]
        if limit.upper is not None and total > limit.upper:
            distance += (total - limit.upper) / largest[limit.resource]
    return distance


def total_value(options: list[Option]) -> float:
    return sum(option.value for option in options)


def rank(
    items: list[Item], limits: list[Limit], population: list[list[int]]
) -> tuple[list[list[int]], list[int] | None]:
    """Return the chromosomes from the best to the worst fitness, and the best one inside every limit (or None).

    The fitness is the total value minus the value spread for each unit of distance outside the limits. So the units of
    the resources and the size of the values change nothing.
    """
    spread = value_spread(items)
    largest = largest_uses(items, limits)
    scored = []
    for chromosome in population:
        options = chosen_options(items, chromosome)
        distance = distance_outside(total_uses(options, limits), limits, largest)
        scored.append((total_value(options) - spread * distance, distance, chromosome))
    scored.sort(key=lambda entry: entry[0], reverse=True)
    valid = next((chromosome for _, distance, chromosome in scored if distance == 0), None)
    return [chromosome for _, _, chromosome in scored], valid


def make_child(items: list[Item], ranked: list[list[int]], rng: random.Random) -> list[int]:
    # Each parent wins a tournament: of a few random chromosomes, the one that ranks first.
    mother = ranked[min(rng.randrange(len(ranked)) for _ in range(TOURNAMENT))]
    father = ranked[min(rng.randrange(len(ranked)) for _ in range(TOURNAMENT))]
    # Uniform crossover: each gene comes from 1 of the 2 parents.
    child = [rng.choice(genes) for genes in zip(mother, father, strict=True)]
    # Mutation: a gene sometimes changes to a random option.
    for index, item in enumerate(items):
        if rng.random() < MUTATION_RATE:
            child[index] = rng.randrange(len(item.options))
    return child


def best_change(
    items: list[Item], limits: list[Limit], largest: dict[str, float], chromosome: list[int]
) -> list[int] | None:
    """Return the chromosome after the best change of 1 or 2 genes, or None when no change helps.

    Outside the limits, the best change is the one that comes closest to them. Inside, it is the one with the most value
    that stays inside.
    """
    chosen = chosen_options(items, chromosome)
    totals = total_uses(chosen, limits)
    distance = distance_outside(totals, limits, largest)
    # The value and the uses of each option against the option that the item has now, from the most value to the least.
    changes = [
        sorted(
            (
                (
                    option.value - now.value,
                    [option.uses.get(limit.resource, 0) - now.uses.get(limit.resource, 0) for limit in limits],
                    gene,
                )
                for gene, option in enumerate(item.options)
            ),
            key=lambda change: -change[0],
        )
        for item, now in zip(items, chosen, strict=True)
    ]
    # How much closer to the limits a change comes, and then the value that it adds.
    best_gain = (0.0, SMALLEST_GAIN)
    best = None
    for first, second in combinations(range(len(items)), 2):
        for first_value, first_uses, i in changes[first]:
            for second_value, second_uses, j in changes[second]:
                value = first_value + second_value
                # Inside the limits only the value counts, and the next options have even less of it.
                if distance == 0 and value <= best_gain[1]:
                    break
                after = [total + a + b for total, a, b in zip(totals, first_uses, second_uses, strict=True)]
                closer = distance - distance_outside(after, limits, largest)
                if (closer, value) > best_gain:
                    best_gain = (closer, value)
                    best = (first, i, second, j)
    if best is None:
        return None
    first, i, second, j = best
    changed = chromosome.copy()
    changed[first] = i
    changed[second] = j
    return changed


def local_search(items: list[Item], limits: list[Limit], chromosome: list[int]) -> list[int]:
    """Change 1 or 2 genes at a time while the chromosome gets better.

    A limit such as an exact total needs 2 changes that balance each other. The mutation of the genetic algorithm seldom
    finds them. With tight limits it can end outside them, and this search then goes inside first.
    """
    largest = largest_uses(items, limits)

    def score(genes: list[int]) -> tuple[float, float]:
        options = chosen_options(items, genes)
        return -distance_outside(total_uses(options, limits), limits, largest), total_value(options)

    # A change is measured from the totals before it, so rounding can make a worse one look better. The score of the whole
    # chromosome must grow, so the search always ends and never leaves the limits.
    while (changed := best_change(items, limits, largest, chromosome)) is not None:
        if score(changed) <= score(chromosome):
            break
        chromosome = changed
    return chromosome


def evolve(items: list[Item], limits: list[Limit], rng: random.Random, history: list[float | None]) -> list[int]:
    """Run the genetic algorithm once and return its best chromosome.

    It adds the best value so far, over all the runs, to the history after each generation.
    """
    # 1. The first population is random.
    population = [[rng.randrange(len(item.options)) for item in items] for _ in range(POPULATION)]
    ranked = population
    best: list[int] | None = None
    best_value: float | None = None
    for generation in range(GENERATIONS):
        ranked, valid = rank(items, limits, population)
        if valid is not None:
            value = total_value(chosen_options(items, valid))
            if best_value is None or value > best_value:
                best, best_value = valid, value
        history.append(max((value for value in (best_value, *history[-1:]) if value is not None), default=None))
        # 2. Each next generation keeps the best chromosomes. Children fill the rest.
        if generation < GENERATIONS - 1:
            population = ranked[:ELITES] + [make_child(items, ranked, rng) for _ in range(POPULATION - ELITES)]
    # Without a chromosome inside the limits, the best of the last generation is the one that comes closest.
    return ranked[0] if best is None else best


def solve(items: list[Item], limits: list[Limit]) -> GeneticAlgorithmResult:
    check_items(items)
    check_limits(items, limits)
    rng = random.Random(SEED)
    history: list[float | None] = []
    starts = [evolve(items, limits, rng, history) for _ in range(RUNS)]

    # 3. The local search finishes the best chromosome of each run. The best result wins, and inside the limits comes first.
    largest = largest_uses(items, limits)

    def score(chromosome: list[int]) -> tuple[float, float]:
        options = chosen_options(items, chromosome)
        return -distance_outside(total_uses(options, limits), limits, largest), total_value(options)

    final = max((local_search(items, limits, start) for start in starts), key=score)
    options = chosen_options(items, final)
    feasible = score(final)[0] == 0
    if feasible:
        history.append(total_value(options))

    return GeneticAlgorithmResult(
        choices={item.name: option.name for item, option in zip(items, options, strict=True)},
        value=total_value(options),
        feasible=feasible,
        history=history,
    )
