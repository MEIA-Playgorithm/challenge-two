"""The routes of the decision criteria and their correlations."""

from fastapi import APIRouter

from ai.decision.planning import CriteriaCorrelations, DecisionCriteria
from dependencies import RankingServiceDep

router = APIRouter(tags=["Decision"])


@router.get("/planning/criteria")
def get_criteria(service: RankingServiceDep) -> DecisionCriteria:
    return service.criteria()


@router.get("/planning/correlations")
def get_correlations(service: RankingServiceDep) -> CriteriaCorrelations:
    return service.correlations()
