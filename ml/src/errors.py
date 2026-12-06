class NotFoundError(Exception):
    """No model has this name."""

    def __init__(self, kind: str, name: str) -> None:
        super().__init__(f"{kind} not found: {name}")


class BadRequestError(Exception):
    """The request cannot be used."""
