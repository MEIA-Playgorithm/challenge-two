"""The routes that train a model, and read and activate its versions."""

from fastapi import APIRouter

from ai.training.training import ModelVersion
from dependencies import ModelRepositoryDep, TrainingServiceDep

router = APIRouter(tags=["Training"])


@router.post("/training/models/{name}")
def train_model(name: str, service: TrainingServiceDep) -> ModelVersion:
    return service.train(name)


@router.get("/training/models")
def get_models(repository: ModelRepositoryDep) -> list[ModelVersion]:
    return repository.active_models()


@router.get("/training/models/{name}")
def get_model(name: str, repository: ModelRepositoryDep) -> ModelVersion:
    return repository.active_model(name)


@router.get("/training/models/{name}/versions")
def get_versions(name: str, repository: ModelRepositoryDep) -> list[ModelVersion]:
    return repository.versions(name)


@router.post("/training/models/{name}/versions/{version}/activate")
def activate_version(name: str, version: int, repository: ModelRepositoryDep) -> ModelVersion:
    return repository.activate(name, version)
