from collections.abc import Callable
from threading import Lock
from typing import Generic, TypeVar

Result = TypeVar("Result")


class RequestCache(Generic[Result]):  # noqa: UP046
    """Keep the last results of a service, keyed by the request inputs.

    The cache lives in the memory of one process. Each process has its own. Results are frozen dataclasses.
    """

    def __init__(self, size: int = 16) -> None:
        self._size = size
        self._results: dict[tuple, Result] = {}
        self._order: list[tuple] = []
        self._lock = Lock()

    @staticmethod
    def key(team_id: str, game_id: str, comparisons: list[list[float]], locks: dict[str, str]) -> tuple:
        return (team_id, game_id, tuple(tuple(row) for row in comparisons), tuple(sorted(locks.items())))

    def get(self, key: tuple, compute: Callable[[], Result]) -> Result:
        """Return the cached result, or compute it. The computation runs outside the lock.

        Two identical requests at the same time may both compute. The last one stored stays.
        """
        with self._lock:
            if key in self._results:
                return self._results[key]
        result = compute()
        with self._lock:
            if key not in self._results:
                self._order.append(key)
                if len(self._order) > self._size:
                    del self._results[self._order.pop(0)]
            self._results[key] = result
        return result
