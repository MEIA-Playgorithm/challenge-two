"""The health route."""

from fastapi import APIRouter

from data.health import Health
from dependencies import HealthServiceDep

router = APIRouter(tags=["Health"])


@router.get("/health")
def get_health(service: HealthServiceDep) -> Health:
    return service.check()
