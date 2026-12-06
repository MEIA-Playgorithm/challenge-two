# Decisions service contract

Status: built. The service runs in `decisions/`, and the backend calls it. Read the [decisions README](../decisions/README.md) to run it.

The decisions service runs the generic decision algorithms: AHP, TOPSIS and a 0/1 linear program. It knows nothing about basketball. The backend owns every basketball rule. It turns the rules into numbers (matrices, weights, coefficients and bounds) and sends them in each request.

| | Backend | Decisions service |
|---|---|---|
| Folder | `backend/` | `decisions/` |
| Port | 8000 | 8002 |
| Knows basketball | yes | no |
| Reads PostgreSQL | yes | no |
| Stores anything | no | no |
| OR-Tools | no | yes |

The service holds no state. The same request always gives the same answer.

## Endpoints

### POST /ahp

The analytic hierarchy process: turns a matrix of pair comparisons into weights.

```json
{"comparisons": [[1, 5, 3], [0.2, 1, 0.5], [0.3333, 2, 1]]}
```

`comparisons[i][j]` says how much more criterion `i` matters than criterion `j`, on the Saaty scale (1/9 to 9). The matrix is square, has 1 on the diagonal and holds `comparisons[j][i] = 1 / comparisons[i][j]` within 5%. It has 2 to 10 rows.

```json
{"weights": [0.65, 0.12, 0.23], "lambda_max": 3.004, "consistency_index": 0.002, "consistency_ratio": 0.003, "consistent": true}
```

The weights are the normalised geometric mean of the rows. They add up to 1. `consistent` is true when the consistency ratio is below 0.1. A matrix that breaks the rules above gives status 400.

### POST /topsis

TOPSIS: ranks the rows of a matrix by their closeness to the ideal row.

```json
{"matrix": [[20.1, 0.1], [15.4, 0.3]], "weights": [0.7, 0.3], "benefit": [true, false]}
```

One row for each option and one column for each criterion. `benefit[j]` is true when more is better for criterion `j`, and false when less is better.

```json
{"closeness": [1.0, 0.0]}
```

One value for each row, from 0 to 1. 1 is best. In the example, row 1 is best on both criteria (more of the first, less of the second), so it scores 1 and row 2 scores 0. The service normalises each column by its vector length and then applies the weights. When all rows are equal, every row scores 1. Mismatched lengths, an empty matrix or weights that do not add up to more than 0 give status 400.

### POST /linear-program

Solves a 0/1 linear program with the OR-Tools linear solver (SCIP), to the exact optimum (relative gap 0). Every variable is 0 or 1.

```json
{
  "variables": ["a", "b", "c"],
  "maximize": {"a": 3.0, "b": 2.0, "c": 4.0},
  "constraints": [
    {"terms": {"a": 1, "b": 1, "c": 1}, "lower": 1, "upper": 2},
    {"terms": {"a": 1, "c": 1}, "upper": 1}
  ]
}
```

- `variables`: the names, unique.
- `maximize`: the objective coefficient of each variable. A missing variable has 0.
- `constraints`: each one says `lower <= sum(coefficient x variable) <= upper`. `lower` and `upper` are optional, but a constraint needs at least one of them. Equality uses the same value for both.

```json
{"status": "optimal", "objective": 6.0, "values": {"a": 0, "b": 1, "c": 1}, "seconds": 0.004}
```

`status` is `optimal` or `infeasible`. When it is `infeasible`, `objective` and `values` are `null`. `seconds` is the solve time. A name in `maximize` or `constraints` that is not in `variables` gives status 400. Repeated variable names and a constraint with neither `lower` nor `upper` also give status 400. If the solver ends with a status other than optimal or infeasible, the service answers status 500.

## Errors

| Status | When |
|---|---|
| 400 | A request that has the right types but breaks a rule above, for example a pair matrix that is not reciprocal. The body is `{"detail": "<message>"}`. |
| 422 | A body with the wrong types or a missing field. FastAPI validates the body before the service runs. |

Every request body rejects `NaN` and infinity. Such a request gets status 422. The error answer leaves out the bad `input`, because JSON cannot hold `NaN`.

## How the backend uses it

The backend calls the service through `DecisionsClient` (`backend/src/ai/decisions_client.py`), an httpx client. The setting `DECISIONS_URL` holds the address (default `http://localhost:8002`). A status 400 from the service becomes an `InvalidDataError`, which the backend answers with status 422. Each call has a time limit of 300 seconds.

| Backend part | Endpoint | What the backend builds |
|---|---|---|
| Criteria weights (Decide) | `/ahp` | The preset or custom pair comparisons. |
| Player ranking (Decide) | `/topsis` | One row for each player (production, fatigue, rest, form, youth), the AHP weights and the benefit flags. |
| Starting five | `/linear-program` | One variable for each player and slot (G, G, F, F, C). The objective is the closeness times the position fit. Each slot gets 1 player, each player at most 1 slot, and locks and the availability rule fix variables. |
| Minutes plan | `/linear-program` | One variable for each player and allowed minutes value. Each player takes at most 1 value (no value means 0 minutes), and a starter takes exactly 1. The total is 240, and the rotation size is a constraint. The starter minimum and the tired cap limit the allowed values. |
| Rest plan | `/linear-program` | One variable for each player and game (1 = plays). The rotation size for each game, the back-to-back rule for load-managed players, and the locks of the next game are constraints. |

The backend builds each 0/1 program in `assignment.py`, `minutes_linear_programming.py` and `rest_problem.py` (the `build_*` functions), sends it, and reads the values back (the `read_*` functions). The genetic algorithm and the tabu search are removed. The exact linear program plans the minutes. The substitution Markov decision process stays in the backend.
