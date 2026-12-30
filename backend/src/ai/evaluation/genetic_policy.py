"""A genetic algorithm that searches a policy of the substitution MDP. It is only a comparison for the evaluation.

A chromosome has 1 gene for each state: the index of a legal action. So it is a policy that reacts to the context, and
no operator can make an illegal one. The states of the last block of a quarter have 1 action, so they need no gene. The search reads the exact value of whole policies and never the MDP solution. See
docs/DECISION_EVALUATION.md.
"""

import numpy as np

from ai.evaluation.policy_tables import PolicyTables, expected_values

POPULATION = 40
GENERATIONS = 40
TOURNAMENT = 3
ELITES = 2
MUTATION_RATE = 0.1


def evolve_policy(tables: PolicyTables, seed: int) -> np.ndarray:
    """Return the best policy of 1 run."""
    rng = np.random.default_rng(seed)
    genes = len(tables.options)
    population = rng.integers(0, tables.options, size=(POPULATION, genes))
    children = POPULATION - ELITES
    for _ in range(GENERATIONS):
        # From the best policy to the worst, so the smallest number of a tournament is its winner.
        population = population[np.argsort(-expected_values(tables, population), kind="stable")]
        mothers, fathers = rng.integers(0, POPULATION, size=(2, children, TOURNAMENT)).min(axis=2)
        # Uniform crossover: each gene comes from 1 of the 2 parents.
        crossed = np.where(rng.random((children, genes)) < 0.5, population[mothers], population[fathers])
        mutated = rng.random((children, genes)) < MUTATION_RATE
        random = rng.integers(0, tables.options, size=(children, genes))
        population = np.concatenate([population[:ELITES], np.where(mutated, random, crossed)])
    return population[expected_values(tables, population).argmax()]
