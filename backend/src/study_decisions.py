"""Study what the decisions can change on real games, and save the results in evidence/decision_study.json.

Run it from the backend folder: python src/study_decisions.py. The ML service, the decisions service and the database
must run, with trained models. It uses the games of evaluate.py and chooses no setting.
"""

import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np

from ai.decision.next_games import HorizonRequest
from ai.decision.next_games_service import NextGamesService
from ai.decision.planning import PlanRequest
from ai.decision.substitution_mdp_service import SubstitutionMdpService
from ai.decisions_client import DecisionsClient
from ai.evaluation.score_order import ScoreOrder
from ai.evaluation.what_ifs import (
    SHORT_ROTATION,
    START_MARGINS,
    HorizonTrial,
    OrderFreedom,
    PlanEffect,
    half_block_settings,
    half_blocks,
    horizon_trial,
    last_quarter,
    order_freedom,
    plan_effect,
)
from config import (
    load_data_view_settings,
    load_minutes_settings,
    load_next_games_settings,
    load_rotation_settings,
    load_substitution_settings,
)
from evaluate import GOAL_GAMES, GOAL_WINS, Game, in_parts, sample_games
from main import app, settings

FREEDOM_GAMES = 20
WORKERS = 4
RESULTS = Path(__file__).resolve().parents[1] / "evidence" / "decision_study.json"
# The most minutes of all the games, for each game, and of 2 games on 2 days in a row.
TIGHT = {"budget_per_game": 30, "back_to_back_budget": 60}
REST = 24


def orders(games: list[Game]) -> list[tuple[OrderFreedom | None, OrderFreedom | None]]:
    """Return the gain of the MDP with a short rotation: with the blocks of the app and with blocks of half the length."""
    config = settings.config_file
    rotation, used = load_rotation_settings(config), load_substitution_settings(config)
    plans, players = app.state.plan_service, app.state.game_players_service
    client = DecisionsClient(settings.decisions_url)
    pairs = [(rotation, used), (half_blocks(rotation), half_block_settings(used))]
    services = [(SubstitutionMdpService(blocks, order, plans, players, client), order) for blocks, order in pairs]
    rows = []
    for team_id, game_id in games:
        roster = players.players(team_id, game_id)
        long, short = (order_freedom(service, order, roster, plans, SHORT_ROTATION) for service, order in services)
        rows.append((long, short))
    return rows


def quarters(games: list[Game]) -> list[ScoreOrder | None]:
    state = app.state
    config = settings.config_file
    # The bonus of the usual order is no production, so it must not move the margin.
    order = replace(load_substitution_settings(config), order_bonus=0.0)
    service = SubstitutionMdpService(
        load_rotation_settings(config),
        order,
        state.plan_service,
        state.game_players_service,
        DecisionsClient(settings.decisions_url),
    )
    model = state.model_repository.active_model("game_result")
    return [
        last_quarter(
            service,
            state.game_players_service.players(team_id, game_id),
            state.plan_service,
            model,
        )
        for team_id, game_id in games
    ]


def effects(games: list[Game]) -> list[PlanEffect | None]:
    state = app.state
    model = state.model_repository.active_model("game_result")
    minutes = load_minutes_settings(settings.config_file)
    return [
        plan_effect(
            state.plan_service,
            minutes,
            model,
            state.win_chance_service.win_chance_with(model, team_id, game_id).margin,
            state.game_players_service.players(team_id, game_id),
        )
        for team_id, game_id in games
    ]


def horizons(games: list[Game]) -> list[dict[str, HorizonTrial | None]]:
    """Return the plan of the next games under the rules of the app, and under 3 harder or freer cases."""
    state = app.state
    config = settings.config_file
    used = load_next_games_settings(config)
    cases = {
        "app": used,
        "tight": replace(used, **TIGHT),
        "free": replace(used, efforts={"rest": REST, **used.efforts}),
    }
    services = {
        name: NextGamesService(
            case,
            load_minutes_settings(config),
            load_data_view_settings(config),
            state.season_service,
            state.horizon_chance_service,
            state.game_players_service,
            state.plan_service,
            state.model_repository,
            DecisionsClient(settings.decisions_url),
        )
        for name, case in cases.items()
    }
    goal = HorizonRequest(games=GOAL_GAMES, target=GOAL_WINS)
    rows = []
    for team_id, game_id in games:
        trials = {name: horizon_trial(services[name], cases[name], team_id, game_id, goal) for name in cases}
        plan = state.plan_service.plan_with(state.game_players_service.players(team_id, game_id), PlanRequest()).plan
        if plan:
            best = max(plan.minutes, key=lambda item: item.minutes).player_id
            absent = replace(goal, locks={best: "out"})
            trials["absence"] = horizon_trial(services["app"], used, team_id, game_id, absent)
        rows.append(trials)
    return rows


def mean(values: list[float]) -> float:
    return float(np.mean(values))


def spread(values: list[float]) -> dict[str, float]:
    return {"mean": mean(values), "low": min(values), "high": max(values)}


def order_summary(rows: list[OrderFreedom]) -> dict[str, object]:
    return {
        "games": len(rows),
        "fixed_gain": spread([row.fixed_gain for row in rows]),
        "greedy_gain": spread([row.greedy_gain for row in rows]),
        "states": mean([row.states for row in rows]),
        "choice_share": sum(row.choice_states for row in rows) / sum(row.states for row in rows),
    }


def horizon_summary(trials: list[HorizonTrial]) -> dict[str, object]:
    gains = [trial.chances["mdp"] - trial.chances["same_effort"] for trial in trials]
    return {
        "windows": len(trials),
        "chances": {name: mean([trial.chances[name] for trial in trials]) for name in trials[0].chances},
        "gain_over_same_effort": spread(gains),
        "effort_change": spread([trial.effort_change for trial in trials]),
    }


def quarter_summary(rows: list[ScoreOrder]) -> list[dict[str, float]]:
    return [
        {
            "margin": margin,
            **{
                name: mean([getattr(row, name)[margin] for row in rows])
                for name in ("best", "production", "fixed", "worst")
            },
            "most_over_fixed": max(row.best[margin] - row.fixed[margin] for row in rows),
            "most_over_production": max(row.best[margin] - row.production[margin] for row in rows),
        }
        for margin in START_MARGINS
    ]


def main() -> None:
    games = sample_games()
    with ProcessPoolExecutor(WORKERS) as pool:
        effect_rows = [row for row in in_parts(pool, effects, games) if row]
        quarter_rows = [row for row in in_parts(pool, quarters, games) if row]
        horizon_rows = in_parts(pool, horizons, games)
        order_rows = [(long, short) for long, short in in_parts(pool, orders, games[:FREEDOM_GAMES]) if long and short]

    cases = {name: [trial for row in horizon_rows if (trial := row.get(name))] for name in horizon_rows[0]}
    cases["app, with a back-to-back"] = [trial for trial in cases["app"] if trial.back_to_back]
    results = {
        "season": load_data_view_settings(settings.config_file).last_season,
        "goal": {"games": GOAL_GAMES, "wins": GOAL_WINS},
        "orders": {
            "players": SHORT_ROTATION,
            "blocks_4": order_summary([long for long, _ in order_rows]),
            "blocks_2": order_summary([short for _, short in order_rows]),
        },
        "last_quarter": {"games": len(quarter_rows), "margins": quarter_summary(quarter_rows)},
        "horizon": {name: horizon_summary(trials) for name, trials in cases.items()},
        "win_chance": {
            "games": len(effect_rows),
            "plan": spread([row.plan - row.model for row in effect_rows]),
            "plan_over_equal_minutes": spread([row.plan - row.equal_minutes for row in effect_rows]),
            "without_best_player": spread(
                [row.without_best - row.plan for row in effect_rows if row.without_best is not None]
            ),
        },
    }
    RESULTS.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
