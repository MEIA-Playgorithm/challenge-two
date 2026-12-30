# Decisions service contract

The decisions service runs 2 algorithms: a genetic algorithm and a Markov decision process (MDP). It knows nothing about basketball. It has no database, stores nothing and has no settings to tune. The same request always gives the same answer. It runs 4 processes, so it answers 4 requests at the same time.

The backend owns the basketball rules. It writes each problem as items and limits, or as states and actions, and reads the answer.

## POST /genetic-algorithm

It chooses 1 option for each item, so that the total value is as high as possible and each resource stays inside its limits.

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
  ]
}
```

- `items`: the item names are unique. Each item has 1 or more options with unique names.
- `uses`: how much of each resource the option takes. A resource that is not named counts as 0.
- `limits`: `lower` and `upper` are optional, but each limit has at least one of them.

```json
{"choices": {"a": "play", "b": "bench"}, "value": 5.0, "feasible": true, "history": [null, 5.0, 5.0]}
```

- `choices`: the chosen option of each item.
- `value`: the sum of the chosen values.
- `feasible`: true when every limit holds.
- `history`: for each generation of each run, the best value found so far inside every limit. It is null until the first valid choice. The last value comes after the local search.

How it works:

1. A chromosome holds the chosen option of each item. The first population is random, with a fixed seed.
2. The fitness is the total value minus a penalty for each limit that is broken. The penalty has no fixed size. The distance outside a limit is measured in the largest use of that resource by 1 option. Each such distance costs the largest difference between the best and the worst value of an item. So the units of the resources and the size of the values change nothing.
3. Each generation keeps the best chromosomes. Children of 2 tournament winners fill the rest, with uniform crossover and a small chance of mutation.
4. The steps 1 to 3 run 3 times, for 34 generations each, from different first populations. A local search finishes the best valid chromosome of each run, and the best result wins. It makes the best change of 1 or 2 genes inside every limit, and repeats while the value grows. This matters for a limit with an exact total, where 2 changes must balance each other.
5. With tight limits, a run may find no valid chromosome. The local search then starts from the best chromosome of its last generation, and its changes first come closer to the limits.
6. The answer is the chromosome after the local search. `feasible` is false when it is still outside a limit.

The population size, the number of generations and the other settings are constants in the code.

## POST /mdp

It finds the best action in each state of a problem that ends, when the next state is uncertain.

```json
{
  "start": "game 1",
  "states": {
    "game 1": {
      "push": {"reward": 0, "next": {"won": 0.6, "lost": 0.4}},
      "rest": {"reward": 0, "next": {"won": 0.5, "lost": 0.5}}
    },
    "won": {"finish": {"reward": 1, "next": {}}},
    "lost": {}
  }
}
```

- `states`: each state has its actions. A state with no action is an end.
- `reward`: the value of taking the action.
- `next`: the chance of each next state. The chances add up to 1. An empty `next` ends the problem.

```json
{"policy": {"game 1": "push", "won": "finish"}, "values": {"game 1": 0.6, "won": 1.0, "lost": 0.0}}
```

- `values`: the best expected total reward from each state to the end.
- `policy`: the best action of each state that has actions. The first action wins a tie.

The value of an action is its reward plus the value of each next state times its chance (the Bellman equation). The service solves the last states first. It answers only for the states that `start` can reach.

## Errors

The service answers status 400 with a `detail` message when the request makes no sense: no items, repeated names, an unknown resource, a limit with no bound, an unknown state, chances that do not add up to 1, or states that form a loop. It answers status 422 for a wrong type, NaN or infinity.
