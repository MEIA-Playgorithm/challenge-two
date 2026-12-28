from pathlib import Path

from pydantic import TypeAdapter

from ai.evaluation.evaluation import Evaluation
from errors import EvaluationNotFoundError

EVALUATION = TypeAdapter(Evaluation)


class EvaluationService:
    """Keep the last evaluation of the decisions in a JSON file. src/evaluate.py writes it and the Models page reads it."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def read(self) -> Evaluation:
        if not self._path.exists():
            raise EvaluationNotFoundError
        return EVALUATION.validate_json(self._path.read_bytes())

    def save(self, evaluation: Evaluation) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_bytes(EVALUATION.dump_json(evaluation, indent=2) + b"\n")
