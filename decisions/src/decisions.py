"""The generic genetic algorithm. It knows nothing about basketball."""

import random
import time
from dataclasses import dataclass

from errors import BadRequestError


@dataclass(frozen=True)
class Option:
    name: str
    value: float
    uses: dict[str, float]


@dataclass(frozen=True)
class Item:
    name: str
    options: list[Option]


@dataclass(frozen=True)
class Limit:
    resource: str
    lower: float | None
    upper: float | None


@dataclass(frozen=True)
class Settings:
    population: int
    generations: int
    tournament: int
    elites: int
    mutation_rate: float
    penalty: float
    seed: int


@dataclass(frozen=True)
class GeneticAlgorithmResult:
    choices: dict[str, str]
    objective: float
    feasible: bool
    history: list[float]
    seconds: float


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


def check_settings(settings: Settings) -> None:
    if settings.population < 2 or settings.generations < 1 or settings.tournament < 1:
        raise BadRequestError("population must be 2 or more, generations and tournament 1 or more")
    if not 0 <= settings.elites < settings.population:
        raise BadRequestError("elites must be from 0 to population - 1")
    if not 0 <= settings.mutation_rate <= 1:
        raise BadRequestError("mutation_rate must be from 0 to 1")
    if settings.penalty < 0:
        raise BadRequestError("penalty must be 0 or more")


class GeneticAlgorithm:
    """Choose 1 option for each item. A chromosome holds the option index of each item.

    The history holds the best fitness of each generation, so it has `generations` values. The first
    generation is the random population. The same seed gives the same answer.
    """

    def __init__(self, items: list[Item], limits: list[Limit], settings: Settings) -> None:
        self.items = items
        self.limits = limits
        self.settings = settings
        self.rng = random.Random(settings.seed)

    def objective(self, chromosome: list[int]) -> float:
        return sum(item.options[gene].value for item, gene in zip(self.items, chromosome, strict=True))

    def distance_outside(self, chromosome: list[int]) -> float:
        distance = 0.0
        for limit in self.limits:
            total = sum(
                item.options[gene].uses.get(limit.resource, 0)
                for item, gene in zip(self.items, chromosome, strict=True)
            )
            if limit.lower is not None and total < limit.lower:
                distance += limit.lower - total
            if limit.upper is not None and total > limit.upper:
                distance += total - limit.upper
        return distance

    def fitness(self, chromosome: list[int]) -> float:
        return self.objective(chromosome) - self.settings.penalty * self.distance_outside(chromosome)

    def tournament(self, population: list[list[int]]) -> list[int]:
        contenders = [self.rng.choice(population) for _ in range(self.settings.tournament)]
        return max(contenders, key=self.fitness)

    def child(self, population: list[list[int]]) -> list[int]:
        parent_a = self.tournament(population)
        parent_b = self.tournament(population)
        genes = [self.rng.choice(pair) for pair in zip(parent_a, parent_b, strict=True)]
        for index, item in enumerate(self.items):
            if self.rng.random() < self.settings.mutation_rate:
                genes[index] = self.rng.randrange(len(item.options))
        return genes

    def run(self) -> GeneticAlgorithmResult:
        start = time.perf_counter()
        population = [
            [self.rng.randrange(len(item.options)) for item in self.items] for _ in range(self.settings.population)
        ]
        history = [max(self.fitness(chromosome) for chromosome in population)]
        for _ in range(self.settings.generations - 1):
            ranked = sorted(population, key=self.fitness, reverse=True)
            population = ranked[: self.settings.elites]
            while len(population) < self.settings.population:
                population.append(self.child(ranked))
            history.append(max(self.fitness(chromosome) for chromosome in population))

        best = max(population, key=self.fitness)
        return GeneticAlgorithmResult(
            choices={item.name: item.options[gene].name for item, gene in zip(self.items, best, strict=True)},
            objective=self.objective(best),
            feasible=self.distance_outside(best) == 0,
            history=history,
            seconds=time.perf_counter() - start,
        )


def genetic_algorithm(items: list[Item], limits: list[Limit], settings: Settings) -> GeneticAlgorithmResult:
    check_items(items)
    check_limits(items, limits)
    check_settings(settings)
    return GeneticAlgorithm(items, limits, settings).run()
