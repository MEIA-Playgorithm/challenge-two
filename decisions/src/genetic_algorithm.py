"""The genetic algorithm: choose 1 option for each item so that the total value is high and the limits hold.

A chromosome is a list with the index of the chosen option of each item.
"""

import random
from dataclasses import dataclass, field

from pydantic import FiniteFloat

from errors import BadRequestError

POPULATION = 100
GENERATIONS = 300
TOURNAMENT = 3
ELITES = 2
MUTATION_RATE = 0.05
PENALTY = 1000
SEED = 42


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
    history: list[float]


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


def distance_outside(options: list[Option], limits: list[Limit]) -> float:
    """Return the number of units outside the limits, added over all limits."""
    distance = 0.0
    for limit in limits:
        total = sum(option.uses.get(limit.resource, 0) for option in options)
        if limit.lower is not None and total < limit.lower:
            distance += limit.lower - total
        if limit.upper is not None and total > limit.upper:
            distance += total - limit.upper
    return distance


def rank(items: list[Item], limits: list[Limit], population: list[list[int]]) -> tuple[list[list[int]], float]:
    """Return the chromosomes from the best to the worst, and the best fitness."""
    scored = []
    for chromosome in population:
        options = chosen_options(items, chromosome)
        fitness = sum(option.value for option in options) - PENALTY * distance_outside(options, limits)
        scored.append((fitness, chromosome))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [chromosome for _, chromosome in scored], scored[0][0]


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


def solve(items: list[Item], limits: list[Limit]) -> GeneticAlgorithmResult:
    check_items(items)
    check_limits(items, limits)
    rng = random.Random(SEED)

    # 1. The first population is random.
    population = [[rng.randrange(len(item.options)) for item in items] for _ in range(POPULATION)]
    ranked, best_fitness = rank(items, limits, population)
    history = [best_fitness]

    # 2. Each next generation keeps the best chromosomes. Children fill the rest.
    for _ in range(GENERATIONS - 1):
        children = [make_child(items, ranked, rng) for _ in range(POPULATION - ELITES)]
        ranked, best_fitness = rank(items, limits, ranked[:ELITES] + children)
        history.append(best_fitness)

    # 3. The answer is the best chromosome of the last generation.
    best = chosen_options(items, ranked[0])
    return GeneticAlgorithmResult(
        choices={item.name: option.name for item, option in zip(items, best, strict=True)},
        value=sum(option.value for option in best),
        feasible=distance_outside(best, limits) == 0,
        history=history,
    )
