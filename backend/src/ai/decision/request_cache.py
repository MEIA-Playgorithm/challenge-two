from collections.abc import Callable
from concurrent.futures import Future
from threading import Lock


class RequestCache[Result]:
    """Keep the last results of a service, keyed by the request inputs.

    The cache lives in the memory of one process. Each process has its own. Results are frozen dataclasses, or answers
    that nobody changes.
    """

    def __init__(self, size: int = 16) -> None:
        self._size = size
        # The insertion order is the age: the first key is the oldest one.
        self._results: dict[tuple, Future[Result]] = {}
        self._lock = Lock()

    def clear(self) -> None:
        with self._lock:
            # A new object, so a computation that started before the clear does not touch the new results.
            self._results = {}

    def get(self, key: tuple, compute: Callable[[], Result]) -> Result:
        """Return the cached result, or compute it. The computation runs outside the lock.

        Identical requests at the same time share 1 computation. An error goes to each of them, and is not kept.
        """
        with self._lock:
            results = self._results
            future = results.get(key)
            mine = future is None
            if future is None:
                future = Future()
                results[key] = future
                if len(results) > self._size:
                    del results[next(iter(results))]
        if not mine:
            return future.result()
        try:
            result = compute()
        except BaseException as error:
            with self._lock:
                if results.get(key) is future:
                    del results[key]
            future.set_exception(error)
            raise
        future.set_result(result)
        return result
