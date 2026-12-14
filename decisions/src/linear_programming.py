"""The generic 0/1 linear program, solved to the exact optimum with SCIP (OR-Tools). It knows nothing about basketball."""

import time
from dataclasses import dataclass

from ortools.linear_solver import pywraplp

from errors import BadRequestError


@dataclass(frozen=True)
class LinearProgramResult:
    status: str
    objective: float | None
    values: dict[str, int] | None
    seconds: float


def check_problem(
    variables: list[str],
    maximize: dict[str, float],
    constraints: list[tuple[dict[str, float], float | None, float | None]],
) -> None:
    """Raise BadRequestError for a problem that breaks the rules of the contract."""
    if not variables:
        raise BadRequestError("The linear program needs at least 1 variable.")
    if len(set(variables)) != len(variables):
        raise BadRequestError("The variable names must be unique.")
    unknown = set(maximize).union(*(terms for terms, _, _ in constraints)) - set(variables)
    if unknown:
        raise BadRequestError(f"Unknown variable: {min(unknown)}")
    if any(lower is None and upper is None for _, lower, upper in constraints):
        raise BadRequestError("Each constraint needs a lower bound, an upper bound or both.")


def linear_program(
    variables: list[str],
    maximize: dict[str, float],
    constraints: list[tuple[dict[str, float], float | None, float | None]],
) -> LinearProgramResult:
    """Maximise the objective of a 0/1 linear program with SCIP, to the exact optimum.

    A constraint is (terms, lower, upper). It says lower <= sum(coefficient * variable) <= upper.
    """
    check_problem(variables, maximize, constraints)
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
