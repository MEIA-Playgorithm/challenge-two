"""K-means and PCA: group rows of numbers that look alike, and place each row on a map with 2 axes."""

from dataclasses import dataclass
from typing import Literal

import numpy as np
from pydantic import FiniteFloat
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

from errors import BadRequestError
from linear_model import check_rows

MAP_AXES = 2
# K-means keeps the best of 10 starts, and the seed makes a fit repeatable.
STARTS = 10
SEED = 42


@dataclass(frozen=True)
class ClusterModel:
    """A fitted model. A row is scaled with (value - mean) / scale. The centres and the axes are in scaled units.

    axes: the 2 main directions of the data (PCA), with 1 weight for each feature. explained: the part of the variance
    of each axis. silhouette (-1 to 1) and sizes (rows of each group) describe the groups of the training rows.
    """

    algorithm: Literal["k_means"]
    features: list[str]
    means: list[FiniteFloat]
    scales: list[FiniteFloat]
    centres: list[list[FiniteFloat]]
    axes: list[list[FiniteFloat]]
    explained: list[FiniteFloat]
    silhouette: FiniteFloat
    sizes: list[int]


def train(features: list[str], inputs: list[list[float]], clusters: int) -> ClusterModel:
    if len(features) < MAP_AXES:
        raise BadRequestError("features needs at least 2 names")
    check_rows(inputs, len(features), "inputs")
    if clusters < 2:
        raise BadRequestError("clusters must be 2 or more")
    rows = np.array(inputs, dtype=float)
    # The silhouette needs more rows than groups, and k-means needs 1 different row for each group.
    if len(rows) <= clusters or len(np.unique(rows, axis=0)) < clusters:
        raise BadRequestError("inputs needs more rows than clusters, with 1 different row for each cluster")

    scaler = StandardScaler()
    scaled = scaler.fit_transform(rows)
    groups = KMeans(clusters, n_init=STARTS, random_state=SEED).fit(scaled)
    pca = PCA(MAP_AXES).fit(scaled)
    return ClusterModel(
        algorithm="k_means",
        features=features,
        means=np.asarray(scaler.mean_, dtype=float).tolist(),
        scales=np.asarray(scaler.scale_, dtype=float).tolist(),
        centres=groups.cluster_centers_.tolist(),
        axes=pca.components_.tolist(),
        explained=pca.explained_variance_ratio_.tolist(),
        silhouette=float(silhouette_score(scaled, groups.labels_)),
        sizes=np.bincount(groups.labels_, minlength=clusters).tolist(),
    )


def predict(model: ClusterModel, inputs: list[list[float]]) -> tuple[list[int], list[list[float]]]:
    """Return the number of the nearest centre of each row, and the place of each row on the 2 axes."""
    width = len(model.features)
    check_rows(model.centres, width, "centres")
    check_rows(model.axes, width, "axes")
    if len(model.means) != width or len(model.scales) != width or min(model.scales, default=0) <= 0:
        raise BadRequestError("the means and the scales of the model do not match its features")
    check_rows(inputs, width, "inputs")

    scaled = (np.array(inputs, dtype=float) - model.means) / model.scales
    distances = ((scaled[:, None] - np.array(model.centres)[None]) ** 2).sum(axis=2)
    return distances.argmin(axis=1).tolist(), (scaled @ np.array(model.axes).T).tolist()
