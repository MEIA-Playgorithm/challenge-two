# Genetic algorithm against the exact optimum

Problems: team-games of 2024-25 with player values from last-10 averages, not from the app models. The exact optimum comes from dynamic programming. rho is the loss of value per extra 4-minute block. Gaps are means over feasible runs. Every run was feasible.

`ga_eval.py`: the GA of the app, 20 problems, seed 42.

| Setting | rho | Mean gap | Worst gap | Seconds |
|---|---|---|---|---|
| 100 x 300, mutation 0.05 (app) | 0 | 6.02% | 18.05% | 1.61 |
| 200 x 300, mutation 0.10 | 0 | 10.29% | 21.06% | 4.03 |
| 100 x 300, mutation 0.05 (app) | 0.04 | 3.97% | 10.14% | 1.40 |
| 200 x 300, mutation 0.10 | 0.04 | 8.84% | 18.47% | 3.87 |

`repair.py`: a separate GA with a repair step written for this problem (not the decisions service), 40 problems, 3 seeds.

| Setting | rho | Mean gap | Worst gap | Share optimal | Seconds |
|---|---|---|---|---|---|
| 50 x 40, mutation 0.05 | 0 | 0.05% | 1.76% | 0.90 | 0.13 |
| 100 x 100, mutation 0.10 | 0 | 0.00% | 0.00% | 1.00 | 0.79 |
| Repair only | 0 | 4.15% | 14.89% | 0.20 | under 0.01 |
| 50 x 40, mutation 0.05 | 0.04 | 0.04% | 1.24% | 0.93 | 0.13 |
| 100 x 100, mutation 0.10 | 0.04 | 0.00% | 0.00% | 1.00 | 0.77 |
| Repair only | 0.04 | 4.18% | 14.81% | 0.15 | under 0.01 |

`generic.py`: the GA class of the decisions service plus a repair that knows no basketball (single-gene moves that reduce the distance outside the limits). 16 problems, 3 seeds, rho 0.04. All runs were feasible. Times are from a loaded machine.

| Setting | Mean gap | Worst gap | Share optimal | Seconds |
|---|---|---|---|---|
| 30 x 20, mutation 0.10 | 0.49% | 1.99% | 0.27 | 1.55 |
| 50 x 40, mutation 0.10 | 0.06% | 0.66% | 0.81 | 6.80 |
