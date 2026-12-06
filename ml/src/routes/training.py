"""The route that trains a model."""

from fastapi import APIRouter
from pydantic import BaseModel, Field

import ml
from dependencies import SettingsDep, StoreDep
from ml import ModelSummary, Split, Technique

router = APIRouter(tags=["Training"])


class TrainRequest(BaseModel):
    name: str = Field(pattern=r"^[a-z0-9_]+$")
    table: str
    features: list[str]
    target: list[str]
    technique: Technique
    parameters: dict
    split: Split


@router.post("/train")
def train_model(request: TrainRequest, settings: SettingsDep, store: StoreDep) -> ModelSummary:
    summary, pipeline = ml.train(
        settings.database,
        request.name,
        request.table,
        request.features,
        request.target,
        request.technique,
        request.parameters,
        request.split,
    )
    store.save_model(summary, pipeline)
    return summary
