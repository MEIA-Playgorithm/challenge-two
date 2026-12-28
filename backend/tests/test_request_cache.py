from threading import Event, Thread

from ai.decision.request_cache import RequestCache


def test_a_slow_compute_does_not_block_another_key() -> None:
    cache: RequestCache[int] = RequestCache()
    started = Event()
    release = Event()

    def slow() -> int:
        started.set()
        release.wait(timeout=10)
        return 1

    worker = Thread(target=lambda: cache.get(("slow",), slow))
    worker.start()
    assert started.wait(timeout=10)
    try:
        assert cache.get(("fast",), lambda: 2) == 2
    finally:
        release.set()
        worker.join()
    assert cache.get(("slow",), lambda: 99) == 1


def test_the_cache_keeps_the_last_keys_only() -> None:
    cache: RequestCache[int] = RequestCache(size=2)
    for key in range(3):
        cache.get((key,), lambda key=key: key)

    assert cache.get((0,), lambda: 10) == 10
    assert cache.get((2,), lambda: 20) == 2


def test_a_result_that_started_before_a_clear_is_not_kept() -> None:
    cache: RequestCache[str] = RequestCache()

    def compute() -> str:
        cache.clear()
        return "old"

    assert cache.get(("a",), compute) == "old"
    assert cache.get(("a",), lambda: "new") == "new"
