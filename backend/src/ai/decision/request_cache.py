from collections.abc import Callable
from threading import Lock


class RequestCache[Result]:
    """Keep the last results of a service, keyed by the request inputs.

    The cache lives in the memory of one process. Each process has its own. Results are frozen dataclasses.
    """

    def __init__(self, size: int = 16) -> None:
        self._size = size
        self._results: dict[tuple, Result] = {}
        self._order: list[tuple] = []
        self._lock = Lock()

    def clear(self) -> None:
        with self._lock:
            # New objects, so a computation that started before the clear does not store its old result.
            self._results = {}
            self._order = []

    def get(self, key: tuple, compute: Callable[[], Result]) -> Result:
        """Return the cached result, or compute it. The computation runs outside the lock.

        Two identical requests at the same time may both compute. The last one stored stays.
        """
        with self._lock:
            results = self._results
            if key in results:
                return results[key]
        result = compute()
        with self._lock:
            if results is not self._results:
                return result
            if key not in self._results:
                self._order.append(key)
                if len(self._order) > self._size:
                    del self._results[self._order.pop(0)]
            self._results[key] = result
        return result
