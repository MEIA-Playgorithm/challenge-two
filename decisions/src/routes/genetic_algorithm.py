"""The route of the genetic algorithm."""

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

import decisions
from decisions import GeneticAlgorithmResult, Item, Limit, Option, Settings

router = APIRouter(tags=["Genetic algorithm"])


class OptionBody(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    name: str
    value: float
    uses: dict[str, float] = {}


class ItemBody(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    name: str
    options: list[OptionBody]


class LimitBody(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    resource: str
    lower: float | None = None
    upper: float | None = None


class SettingsBody(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    population: int
    generations: int
    tournament: int
    elites: int
    mutation_rate: float
    penalty: float
    seed: int


class GeneticAlgorithmRequest(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    items: list[ItemBody]
    limits: list[LimitBody] = []
    settings: SettingsBody


@router.post("/genetic-algorithm")
def post_genetic_algorithm(request: GeneticAlgorithmRequest) -> GeneticAlgorithmResult:
    items = [
        Item(item.name, [Option(option.name, option.value, option.uses) for option in item.options])
        for item in request.items
    ]
    limits = [Limit(limit.resource, limit.lower, limit.upper) for limit in request.limits]
    return decisions.genetic_algorithm(items, limits, Settings(**request.settings.model_dump()))
