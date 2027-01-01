"""The routes that group rows and place new rows in the groups."""

from dataclasses import dataclass

from fastapi import APIRouter
from pydantic import BaseModel, FiniteFloat

import cluster_model
from cluster_model import ClusterModel

router = APIRouter(tags=["Clusters"])


class ClusterTrainRequest(BaseModel):
    features: list[str]
    inputs: list[list[FiniteFloat]]
    clusters: int


@router.post("/clusters/train")
def post_cluster_train(request: ClusterTrainRequest) -> ClusterModel:
    return cluster_model.train(request.features, request.inputs, request.clusters)


class ClusterPredictRequest(BaseModel):
    model: ClusterModel
    inputs: list[list[FiniteFloat]]


@dataclass(frozen=True)
class ClusterPlaces:
    clusters: list[int]
    places: list[list[float]]


@router.post("/clusters/predict")
def post_cluster_predict(request: ClusterPredictRequest) -> ClusterPlaces:
    clusters, places = cluster_model.predict(request.model, request.inputs)
    return ClusterPlaces(clusters, places)
