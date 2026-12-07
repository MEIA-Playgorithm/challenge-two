# Decisions service contract

Status: agreed design, 2026-12-07. The service is built around one genetic algorithm.

The decisions service runs a generic genetic algorithm. It knows nothing about basketball. The backend owns every basketball rule. It turns the rules into items, options, values and resource limits, and sends them in each request.

The app uses 2 decision algorithms only:
- the **genetic algorithm** (this service) plans the starting five and the minutes of the next game;
- the **Markov decision process** (in the backend) plans the substitution order during the game.

| | Backend | Decisions service |
|---|---|---|
| Folder | `backend/` | `decisions/` |
| Port | 8000 | 8002 |
| Knows basketball | yes | no |
| Reads PostgreSQL | yes | no |
| Stores anything | no | no |

The service holds no state. The same request, with the same seed, always gives the same answer.

## POST /genetic-algorithm

Chooses exactly 1 option for each item, so that the sum of the option values is as high as possible and every resource stays within its limits.

```json
{
  "items": [
    {"name": "a", "options": [
      {"name": "bench", "value": 0, "uses": {}},
      {"name": "play", "value": 5, "uses": {"minutes": 10, "players": 1}}
    ]},
    {"name": "b", "options": [
      {"name": "bench", "value": 0, "uses": {}},
      {"name": "play", "value": 3, "uses": {"minutes": 10, "players": 1}}
    ]}
  ],
  "limits": [
    {"resource": "minutes", "lower": 10, "upper": 10},
    {"resource": "players", "upper": 1}
  ],
  "settings": {"population": 40, "generations": 2, "tournament": 3, "elites": 2, "mutation_rate": 0.3, "penalty": 100, "seed": 42}
}
```

- `items`: the names are unique. Each item has at least 1 option, and its option names are unique.
- `uses`: how much of each resource an option takes. A missing resource counts 0.
- `limits`: `lower <= sum of the uses of the chosen options <= upper`. `lower` and `upper` are optional, but a limit needs at least one of them.
- `settings`: the population size, the number of generations, the tournament size, the number of elites kept each generation, the chance that a gene mutates, the penalty for each unit outside a limit, and the random seed.

How it works:
1. A chromosome holds 1 gene for each item: the index of its chosen option.
2. The first population is random.
3. Fitness = the sum of the chosen values - `penalty` x the total distance outside the limits.
4. Each generation keeps the elites, then fills the rest with children: 2 parents by tournament, uniform crossover, and a mutation that picks a random option for each gene with chance `mutation_rate`.
5. The answer is the best chromosome of the last generation.

```json
{
  "choices": {"a": "play", "b": "bench"},
  "objective": 5.0,
  "feasible": true,
  "history": [5.0, 5.0],
  "seconds": 0.02
}
```

- `choices`: the chosen option name of each item.
- `objective`: the sum of the chosen values, without the penalty.
- `feasible`: true when every limit holds.
- `history`: the best fitness of each generation (`generations` values, the first from the random population), so the page can show how the search converges.
- `seconds`: the solve time.

A request that breaks the rules above (an unknown resource in `limits`, repeated names, a limit with no bound, an item with no option, settings out of range) gives status 400. Wrong types, `NaN` and infinity give status 422.

## How the backend uses it

`POST /season/{team_id}/games/{game_id}/plan` builds 1 item for each player of the team who may play:

| Option | Value | Uses |
|---|---|---|
| `bench` | 0 | nothing |
| `play_<m>` (a bench player plays m minutes) | value per minute x m | `minutes: m`, `players: 1` |
| `start_<slot>_<m>` (starts in slot G, F or C and plays m minutes) | value per minute x m x fit | `minutes: m`, `players: 1`, `start_<slot>: 1` |

- Value per minute = predicted production (points + 1.2 rebounds + 1.5 assists) x chance to play / predicted minutes.
- Fit = 1 in a slot of the player's own position, `off_position_fit` (0.8) in any other slot.
- The minutes go from `min_player` to `max_player` in steps of `step`. A starter plays at least `min_starter`. A tired player plays at most `max_tired`.
- Limits: `minutes` = `total` (240), `players` from `min_rotation` to `max_rotation`, `start_G` = 2, `start_F` = 2, `start_C` = 1.
- Locks: a player locked Out has only `bench`. A player locked Starter has only `start_*` options. A player under `availability_threshold` to play has no `start_*` option unless he is locked Starter.
- The GA settings come from `decision.genetic_algorithm` in `backend/config.yaml`.

The substitution Markov decision process reads this plan.
