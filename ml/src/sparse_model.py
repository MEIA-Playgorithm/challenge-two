"""Generic unscaled sparse ridge for indicator features, without domain rules."""

import numpy as np
from scipy.sparse import csr_matrix
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import Ridge

from errors import BadRequestError
from linear_model import LinearModel


def train(inputs: list[dict[str, float]], outputs: list[float], alpha: float) -> LinearModel:
    """Learn vocabulary on fit rows only and export plain numeric state."""
    if not inputs or len(inputs) != len(outputs) or alpha not in (10, 100, 1000):
        raise BadRequestError("sparse ridge requires matched nonempty rows and alpha 10, 100 or 1000")
    vectorizer = DictVectorizer()
    x = vectorizer.fit_transform(inputs)
    if x.shape[1] == 0:
        raise BadRequestError("sparse ridge needs at least one feature")
    model = Ridge(alpha=alpha, solver="lsqr").fit(x, outputs)
    features = vectorizer.get_feature_names_out().tolist()
    return LinearModel(
        "ridge", features, ["value"], [0.0] * len(features), [float(model.intercept_)], [model.coef_.tolist()]
    )


def predict(model: LinearModel, inputs: list[dict[str, float]]) -> list[list[float]]:
    """Ignore categories outside the training vocabulary; never densify indicator rows."""
    if len(model.coefficients) != 1 or len(model.coefficients[0]) != len(model.features) or len(model.intercepts) != 1:
        raise BadRequestError("sparse prediction requires a single-target coefficient model")
    if len(set(model.features)) != len(model.features):
        raise BadRequestError("sparse feature names must be distinct")
    vocabulary = {feature: i for i, feature in enumerate(model.features)}
    values, rows, columns = [], [], []
    for i, row in enumerate(inputs):
        for feature, value in row.items():
            if feature in vocabulary:
                rows.append(i)
                columns.append(vocabulary[feature])
                values.append(value)
    x = csr_matrix((values, (rows, columns)), shape=(len(inputs), len(vocabulary)))
    return (np.asarray(x @ np.asarray(model.coefficients[0])) + model.intercepts[0]).reshape(-1, 1).tolist()
