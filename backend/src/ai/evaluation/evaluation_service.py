from pathlib import Path

from pydantic import TypeAdapter

from ai.evaluation.evaluation import CloseGames, Evaluation
from errors import EvaluationNotFoundError

EVALUATION = TypeAdapter(Evaluation)
CLOSE_GAMES = TypeAdapter(CloseGames)


class EvaluationService:
    """Keep the last evaluation of the decisions in JSON files, for the Models page.

    src/evaluate.py writes the evaluation, and src/study_close_games.py writes the close games next to it.
    """

    def __init__(self, path: Path) -> None:
        self._path = path
        self._close_games = path.with_name("close_games.json")

    def read(self) -> Evaluation:
        if not self._path.exists():
            raise EvaluationNotFoundError
        return EVALUATION.validate_json(self._path.read_bytes())

    def save(self, evaluation: Evaluation) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_bytes(EVALUATION.dump_json(evaluation, indent=2) + b"\n")

    def read_close_games(self) -> CloseGames:
        if not self._close_games.exists():
            raise EvaluationNotFoundError
        return CLOSE_GAMES.validate_json(self._close_games.read_bytes())

    def save_close_games(self, close_games: CloseGames) -> None:
        self._close_games.parent.mkdir(parents=True, exist_ok=True)
        self._close_games.write_bytes(CLOSE_GAMES.dump_json(close_games, indent=2) + b"\n")
