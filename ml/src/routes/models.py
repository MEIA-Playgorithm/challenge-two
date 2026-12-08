"""The routes that list the stored models and predict with one."""

from typing import Annotated

import joblib
from fastapi import APIRouter, Path
from pydantic import BaseModel

import ml
from dependencies import SettingsDep, StoreDep
from ml import ModelSummary, Prediction

router = APIRouter(tags=["Models"])

NAME_PATTERN = r"^[a-z0-9_]+$"


class PredictRequest(BaseModel):
    rows: list[dict]


@router.get("/models")
def get_models(store: StoreDep) -> list[ModelSummary]:
    return store.list_models()


@router.get("/models/{name}")
def get_model(name: Annotated[str, Path(pattern=NAME_PATTERN)], store: StoreDep) -> ModelSummary:
    return store.get_model(name)


@router.post("/models/{name}/predict")
def predict(
    name: Annotated[str, Path(pattern=NAME_PATTERN)], request: PredictRequest, settings: SettingsDep, store: StoreDep
) -> Prediction:
    summary = store.get_model(name)
    pipeline = joblib.load(settings.models_dir / name / "model.joblib")
    return ml.predict(summary, pipeline, request.rows)
