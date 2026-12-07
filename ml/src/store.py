"""Save and load the models.

A model has a folder, models/<name>/, with model.joblib and metrics.json (the ModelSummary).
"""

import json
from dataclasses import asdict
from pathlib import Path

import joblib
from sklearn.pipeline import Pipeline

from errors import NotFoundError
from ml import ModelSummary, Split


class Store:
    def __init__(self, models_dir: Path) -> None:
        self._models_dir = models_dir

    def save_model(self, summary: ModelSummary, pipeline: Pipeline) -> None:
        """Write the pipeline and the summary. A model with the same name is replaced."""
        model_dir = self._models_dir / summary.name
        model_dir.mkdir(parents=True, exist_ok=True)
        joblib.dump(pipeline, model_dir / "model.joblib")
        (model_dir / "metrics.json").write_text(json.dumps(asdict(summary), indent=2), encoding="utf-8")

    def get_model(self, name: str) -> ModelSummary:
        path = self._models_dir / name / "metrics.json"
        if not path.exists():
            raise NotFoundError("Model", name)
        fields = json.loads(path.read_text(encoding="utf-8"))
        fields["split"] = Split(**fields["split"])
        return ModelSummary(**fields)

    def list_models(self) -> list[ModelSummary]:
        """Return every model, by name. A folder counts only when it holds metrics.json."""
        if not self._models_dir.exists():
            return []
        return [
            self.get_model(folder.name)
            for folder in sorted(self._models_dir.iterdir())
            if (folder / "metrics.json").exists()
        ]
