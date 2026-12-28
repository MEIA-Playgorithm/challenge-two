"""Do independent work at the same time, when most of it waits for a service or the database."""

from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor

# The decisions service answers this many searches at once.
THREADS = 4


def in_parallel[Item, Result](work: Callable[[Item], Result], items: Iterable[Item]) -> list[Result]:
    """Return the result of each item, in the order of the items."""
    with ThreadPoolExecutor(THREADS) as pool:
        return list(pool.map(work, items))
