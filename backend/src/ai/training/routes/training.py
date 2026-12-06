"""The routes that train a model and list the trained models."""

from fastapi import APIRouter

from ai.training.training import TrainingSpec
from dependencies import TrainingServiceDep

router = APIRouter(tags=["Training"])


@router.post("/training")
def train_model(spec: TrainingSpec, service: TrainingServiceDep) -> dict:
    return service.train(spec)


@router.get("/training/models")
def get_models(service: TrainingServiceDep) -> list[dict]:
    return service.list_models()


@router.get("/training/models/{name}")
def get_model(name: str, service: TrainingServiceDep) -> dict:
    return service.get_model(name)
