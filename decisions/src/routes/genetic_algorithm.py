"""The route of the genetic algorithm."""

from fastapi import APIRouter
from pydantic import BaseModel

import genetic_algorithm
from genetic_algorithm import GeneticAlgorithmResult, Item, Limit

router = APIRouter(tags=["Genetic algorithm"])


class GeneticAlgorithmRequest(BaseModel):
    items: list[Item]
    limits: list[Limit] = []


@router.post("/genetic-algorithm")
def post_genetic_algorithm(request: GeneticAlgorithmRequest) -> GeneticAlgorithmResult:
    return genetic_algorithm.solve(request.items, request.limits)
