"""Study how many inputs the win model needs, and save evidence/win_inputs.json. See docs/MODELS.md.

Run it from the backend folder: python src/study_win_inputs.py. The ML service and the database must run, with prepared
tables. Each season is scored by models that saw only earlier seasons. The seasons to 2024-25 chose the inputs of the
app. 2025-26 is only a check of the choice. The study changes no table and no model.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from ai.ml_client import MlClient
from config import load_game_data_schema, load_split_seasons, load_training_specs
from settings import load_settings
from study_player_value import CONTEXT, NEW, gain, read_tables, rolling

ADJUSTED = "diff_opponent_adjusted_margin"
TIRED = ["home_back_to_back", "away_back_to_back"]
REST = ["home_rest_days", "away_rest_days"]
BEFORE = "14 inputs"
CHOSEN = "4 inputs"
MODELS = {
    BEFORE: [*CONTEXT, NEW],
    "without last season": [name for name in [*CONTEXT, NEW] if not name.startswith("diff_previous")],
    CHOSEN: [NEW, ADJUSTED, *TIRED],
    "4 inputs and the Elo rating": [NEW, ADJUSTED, *TIRED, "diff_elo"],
    "4 inputs and the rest days": [NEW, ADJUSTED, *TIRED, *REST],
    "4 inputs and the season margin": [NEW, ADJUSTED, *TIRED, "diff_season_margin"],
    "without the results": [NEW, *TIRED],
    "without tired legs": [NEW, ADJUSTED],
    "without the players": [ADJUSTED, *TIRED],
}
FIRST_SCORED = 2021
RESULTS = Path(__file__).resolve().parents[1] / "evidence" / "win_inputs.json"


def main() -> None:
    settings = load_settings()
    config = settings.config_file
    test_season = load_split_seasons(config).test_season
    spec = next(spec for spec in load_training_specs(config) if spec.name == "game_result")
    ml = MlClient(settings.ml_url)
    *_, stored = read_tables(load_game_data_schema(config), spec.first_season, test_season)
    rows = stored.dropna(subset=spec.targets).set_index("game_id")
    parts = {
        "2021-22 to 2024-25": (range(FIRST_SCORED, test_season), list(MODELS)),
        "2025-26": ([test_season], [BEFORE, CHOSEN]),
    }
    results = {}
    lines = []
    for part, (seasons, names) in parts.items():
        scored = {
            name: pd.concat([rolling(ml, spec, rows, MODELS[name], season) for season in seasons]) for name in names
        }
        of_part = rows.loc[scored[BEFORE].index]
        days, won = of_part["game_date"], of_part["home_margin"] > 0
        errors = {name: (of_part["home_margin"] - found["margin"]).abs() for name, found in scored.items()}
        losses = {name: -np.log(found["chance"].where(won, 1 - found["chance"])) for name, found in scored.items()}
        results[part] = {
            name: {
                "inputs": MODELS[name],
                "games": len(of_part),
                "error": float(errors[name].mean()),
                "error_saved": gain(errors[BEFORE], errors[name], days),
                "error_saved_by_season": {
                    str(season): float(gaps.mean())
                    for season, gaps in (errors[BEFORE] - errors[name]).groupby(of_part["season_start"])
                },
                "log_loss": float(losses[name].mean()),
                "log_loss_saved": gain(losses[BEFORE], losses[name], days),
                "winners": float(((found["margin"] > 0) == won).mean()),
                "weights": {
                    column.removeprefix("weight_"): [
                        float(weight) for weight in found.groupby(of_part["season_start"])[column].first()
                    ]
                    for column in found.filter(like="weight_")
                },
            }
            for name, found in scored.items()
        }
        for name in names:
            saved = gain(errors[BEFORE], errors[name], days)
            lines.append(
                f"{part} {name}: error {errors[name].mean():.3f}, saved {saved['mean']:.3f} "
                f"({saved['low']:.3f} to {saved['high']:.3f}), log loss {losses[name].mean():.4f}"
            )
    RESULTS.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
