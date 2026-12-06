"""The 3 generic algorithms: AHP, TOPSIS and a 0/1 linear program. They know nothing about basketball."""

import time
from dataclasses import dataclass

import numpy as np
from ortools.linear_solver import pywraplp

from errors import BadRequestError

# Saaty's random index of a random reciprocal matrix, by matrix size.
RANDOM_INDEX = {2: 0.0, 3: 0.58, 4: 0.90, 5: 1.12, 6: 1.24, 7: 1.32, 8: 1.41, 9: 1.45, 10: 1.49}
# A matrix is consistent when the consistency ratio is below this value.
CONSISTENT_BELOW = 0.1
# A cell times its mirror cell may differ from 1 by this much. This allows rounded reciprocals such as 0.33.
RECIPROCAL_TOLERANCE = 0.05


@dataclass(frozen=True)
class AhpResult:
    weights: list[float]
    lambda_max: float
    consistency_index: float
    consistency_ratio: float
    consistent: bool


@dataclass(frozen=True)
class TopsisResult:
    closeness: list[float]


@dataclass(frozen=True)
class LinearProgramResult:
    status: str
    objective: float | None
    values: dict[str, int] | None
    seconds: float


def ahp(comparisons: list[list[float]]) -> AhpResult:
    """Return the weights and the consistency of a pair matrix.

    The weights are the normalised geometric mean of the rows.
    lambda_max is the mean of (A w)_i / w_i. CI = (lambda_max - n) / (n - 1). CR = CI / RI.
    """
    size = len(comparisons)
    if size not in RANDOM_INDEX:
        raise BadRequestError(f"The pair matrix must have 2 to {max(RANDOM_INDEX)} rows.")
    if any(len(row) != size for row in comparisons):
        raise BadRequestError("The pair matrix must be square.")
    matrix = np.array(comparisons, dtype=float)
    if not np.all(np.isfinite(matrix)) or np.any(matrix <= 0):
        raise BadRequestError("Every cell of the pair matrix must be a positive number.")
    if np.any(np.abs(np.diag(matrix) - 1) > RECIPROCAL_TOLERANCE):
        raise BadRequestError("The diagonal of the pair matrix must be 1.")
    if np.any(np.abs(matrix * matrix.T - 1) > RECIPROCAL_TOLERANCE):
        raise BadRequestError("The pair matrix must be reciprocal: the cell [j][i] must be 1 / the cell [i][j].")

    means = np.prod(matrix, axis=1) ** (1 / size)
    weights = means / means.sum()
    lambda_max = float(np.mean(matrix @ weights / weights))
    index = (lambda_max - size) / (size - 1)
    ratio = index / RANDOM_INDEX[size] if RANDOM_INDEX[size] > 0 else 0.0
    return AhpResult(weights.tolist(), lambda_max, index, ratio, ratio < CONSISTENT_BELOW)


def topsis(matrix: list[list[float]], weights: list[float], benefit: list[bool]) -> TopsisResult:
    """Return how close each row is to the best row on all criteria (1 is best, 0 is worst).

    The columns are vector-normalised, then weighted. A cost criterion has its best value at the minimum.
    When all rows are equal, every row is the ideal row and gets 1.
    """
    if not matrix or any(len(row) != len(weights) for row in matrix) or len(benefit) != len(weights):
        raise BadRequestError("The matrix needs one column, one weight and one benefit flag for each criterion.")
    values = np.array(matrix, dtype=float)
    weight = np.array(weights, dtype=float)
    if not np.all(np.isfinite(values)) or not np.all(np.isfinite(weight)) or weight.sum() <= 0:
        raise BadRequestError("The matrix and the weights must be finite, and the weights must add up to more than 0.")
    norms = np.sqrt((values**2).sum(axis=0))
    norms[norms == 0] = 1.0
    weighted = values / norms * (weight / weight.sum())
    is_benefit = np.array(benefit)
    best = np.where(is_benefit, weighted.max(axis=0), weighted.min(axis=0))
    worst = np.where(is_benefit, weighted.min(axis=0), weighted.max(axis=0))
    to_best = np.sqrt(((weighted - best) ** 2).sum(axis=1))
    to_worst = np.sqrt(((weighted - worst) ** 2).sum(axis=1))
    total = to_best + to_worst
    closeness = np.where(total == 0, 1.0, to_worst / np.where(total == 0, 1.0, total))
    return TopsisResult(closeness.tolist())


def linear_program(
    variables: list[str],
    maximize: dict[str, float],
    constraints: list[tuple[dict[str, float], float | None, float | None]],
) -> LinearProgramResult:
    """Maximise the objective of a 0/1 linear program with SCIP, to the exact optimum.

    A constraint is (terms, lower, upper). It says lower <= sum(coefficient * variable) <= upper.
    """
    if len(set(variables)) != len(variables):
        raise BadRequestError("The variable names must be unique.")
    unknown = set(maximize).union(*(terms for terms, _, _ in constraints)) - set(variables)
    if unknown:
        raise BadRequestError(f"Unknown variable: {min(unknown)}")
    if any(lower is None and upper is None for _, lower, upper in constraints):
        raise BadRequestError("Each constraint needs a lower bound, an upper bound or both.")

    started = time.perf_counter()
    solver = pywraplp.Solver.CreateSolver("SCIP")
    if solver is None:
        raise RuntimeError("The SCIP solver is not available in OR-Tools.")
    x = {name: solver.BoolVar(name) for name in variables}
    for terms, lower, upper in constraints:
        constraint = solver.Constraint(
            -solver.infinity() if lower is None else lower,
            solver.infinity() if upper is None else upper,
        )
        for name, coefficient in terms.items():
            constraint.SetCoefficient(x[name], coefficient)
    objective = solver.Objective()
    for name, coefficient in maximize.items():
        objective.SetCoefficient(x[name], coefficient)
    objective.SetMaximization()

    parameters = pywraplp.MPSolverParameters()
    parameters.SetDoubleParam(pywraplp.MPSolverParameters.RELATIVE_MIP_GAP, 0.0)
    status = solver.Solve(parameters)
    seconds = time.perf_counter() - started
    if status == pywraplp.Solver.INFEASIBLE:
        return LinearProgramResult("infeasible", None, None, seconds)
    if status != pywraplp.Solver.OPTIMAL:
        raise RuntimeError(f"The solver stopped without a plan (status {status}).")
    values = {name: round(variable.solution_value()) for name, variable in x.items()}
    return LinearProgramResult("optimal", objective.Value(), values, seconds)
