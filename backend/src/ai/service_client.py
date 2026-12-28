"""The HTTP connection to the ML service and to the decisions service."""

import httpx

# The services close a connection that is idle for 5 seconds. The backend must drop it first: a request that leaves at
# that same moment gets no answer.
IDLE_SECONDS = 2


def service_client(base_url: str, timeout: float) -> httpx.Client:
    return httpx.Client(base_url=base_url, timeout=timeout, limits=httpx.Limits(keepalive_expiry=IDLE_SECONDS))
