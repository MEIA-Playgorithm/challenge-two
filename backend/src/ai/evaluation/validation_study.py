"""Study the settings of the plan on the validation season, with models that saw only earlier seasons.

The saved models also learned from the validation season, so this study fits its own models and saves none of them.
"""

from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date

import numpy as np
import psycopg
from psycopg import sql

import queries
from ai.decision.plan_problem import build_limits, plan_items
from ai.decision.plan_service import PlanService
from ai.decision.planning import DecisionSettings, Lock, MinutesSettings, PlanRequest, RotationSettings
from ai.decisions_client import DecisionsClient
from ai.evaluation.decision_backtest import as_played, difference
from ai.evaluation.evaluation import Difference
from ai.evaluation.real_value import minutes_value, real_rates, scaled
from ai.ml_client import MlClient
from ai.prediction.box_score_service import BoxScoreService
from ai.prediction.game_players_service import GamePlayersService
from ai.prediction.lineup_service import LineupService
from ai.prediction.player_predictor import PlayerPredictor
from ai.prediction.player_reader import PlayerReader
from ai.training.fitting import fit, predict
from ai.training.lineups import indicator_rows, starter_rows
from ai.training.model_repository import ModelRepository
from ai.training.scores import score
from ai.training.training import ModelVersion, TrainingSpec
from config import GameDataSchema, table_columns
from db import read_frame
from features.player_features import player_feature_dtypes

# The ridge penalty that the training selects for the starting fives.
LINEUP_PENALTY = 100
FIRST_LINEUP_SEASON = 2019
STARTERS = 5


class SeasonModels(ModelRepository):
    """A repository that knows only the player model of the study, and never reads or writes the database."""

    def __init__(self, model: ModelVersion) -> None:
        self._model = model

    def active_model(self, name: str) -> ModelVersion:
        del name
        return self._model


class SeasonLineups(LineupService):
    """The starting-five coefficients of the study, the same for every game of the season."""

    def __init__(self, coefficients: dict[str, float]) -> None:
        self._coefficients = coefficients

    def coefficients(self, team_id: str, game_id: str) -> dict[str, float]:
        del team_id, game_id
        return self._coefficients


def season_player_model(
    conn: psycopg.Connection, ml: MlClient, spec: TrainingSpec, schema: GameDataSchema, season: int
) -> ModelVersion:
    """Fit the player model on the seasons before this one. The season before it gives the validation errors."""
    features = spec.features or table_columns(spec.data, schema)
    columns = ["season_start", *features, *spec.targets]
    query = sql.SQL("SELECT {} FROM player_features WHERE season_start BETWEEN %s AND %s").format(
        sql.SQL(", ").join(sql.Identifier(column) for column in columns)
    )
    rows = read_frame(conn, query, (spec.first_season, season - 1), player_feature_dtypes(schema)).dropna(
        subset=spec.targets
    )
    last = rows[rows["season_start"] == season - 1]
    trial = fit(ml, spec.algorithm, features, spec.targets, rows[rows["season_start"] < season - 1])
    actual, predicted = last[spec.targets].to_numpy(), predict(ml, trial, last)
    return ModelVersion(
        name=spec.name,
        data=spec.data,
        algorithm=spec.algorithm,
        features=features,
        targets=spec.targets,
        first_season=spec.first_season,
        validation_season=season - 1,
        test_season=season,
        rows={"final": len(rows)},
        validation=score(spec.targets, actual, predicted),
        test={},
        residual_std=dict(zip(spec.targets, (actual - predicted).std(axis=0, ddof=1).tolist(), strict=True)),
        model=fit(ml, spec.algorithm, features, spec.targets, rows),
    )


def season_lineups(conn: psycopg.Connection, ml: MlClient, schema: GameDataSchema, season: int) -> dict[str, float]:
    """Return the starting-five coefficient of each player, from the seasons before this one."""
    seasons = (FIRST_LINEUP_SEASON, season - 1)
    games = read_frame(conn, "SELECT * FROM games WHERE season_start BETWEEN %s AND %s", seasons, schema.games)
    players = read_frame(
        conn,
        "SELECT p.* FROM player_games p JOIN games g USING (game_id) WHERE g.season_start BETWEEN %s AND %s",
        seasons,
        schema.player_games,
    )
    rows, _ = starter_rows(games, players)
    model = ml.train_sparse(indicator_rows(rows, quintets=False), rows["home_margin"].tolist(), LINEUP_PENALTY)
    names = [feature.removeprefix("player:") for feature in model["features"]]
    return dict(zip(names, model["coefficients"][0], strict=True))


@dataclass(frozen=True)
class PlanShape:
    """How a set of minutes looks: is it a rotation that a coach would recognize?"""

    players: int
    most_minutes: float
    starters_at_limit: int
    top5_minutes: float
    # A player from the bench has more minutes than a starter.
    bench_above_starter: bool


@dataclass(frozen=True)
class StudyPlan:
    """What 1 setting gave in 1 game. gain is the real value of its minutes minus the ones of the coach."""

    setting: str
    value: float
    day: date
    gain: float
    same_starters: int
    minutes_mae: float
    shape: PlanShape


@dataclass(frozen=True)
class SettingScore:
    """The mean of a setting over the games. gain compares with the coach and change with the settings of the app."""

    setting: str
    value: float
    used: bool
    games: int
    gain: Difference
    change: Difference
    same_starters: float
    minutes_mae: float


def plan_shape(minutes: dict[str, float], starters: set[str], limit: float) -> PlanShape:
    played = sorted((value for value in minutes.values() if value > 0), reverse=True)
    bench = [value for player, value in minutes.items() if player not in starters]
    first = [minutes.get(player, 0.0) for player in starters]
    return PlanShape(
        players=len(played),
        most_minutes=played[0],
        starters_at_limit=sum(value >= limit for value in first),
        top5_minutes=sum(played[:STARTERS]),
        bench_above_starter=bool(bench and first) and max(bench) > min(first),
    )


class ValidationStudy:
    """Plan the games of a past season with the players who played, and compare the plans with the coach."""

    def __init__(
        self,
        reader: PlayerReader,
        predictor: PlayerPredictor,
        model: ModelVersion,
        lineups: dict[str, float],
        rotation: RotationSettings,
        decision: DecisionSettings,
        minutes: MinutesSettings,
        decisions_client: DecisionsClient,
    ) -> None:
        self._reader = reader
        self._players = GamePlayersService(reader, predictor, SeasonModels(model), rotation.weights)
        self._box_scores = BoxScoreService(reader)
        self._lineups = SeasonLineups(lineups)
        self._rotation = rotation
        self._decision = decision
        self._minutes = minutes
        self._decisions = decisions_client

    def _plans(self, decision: DecisionSettings) -> PlanService:
        return PlanService(self._rotation, decision, self._minutes, self._players, self._decisions, self._lineups)

    def game(
        self, team_id: str, game_id: str, settings: dict[str, tuple[float, ...]]
    ) -> tuple[list[StudyPlan], PlanShape] | None:
        """Return the plan of each value of each setting, and the shape of the real rotation.

        A game where a player with no prediction played has no fair plan.
        """
        box_score = self._box_scores.box_score(team_id, game_id)
        rows = self._reader.box_rows(team_id, game_id)
        starters = set(rows.loc[rows["starting_position"].fillna("").str.strip().ne(""), "player_id"])
        real = {line.player_id: line.minutes for line in box_score.players if line.played}
        players = as_played(self._players.players(team_id, game_id), box_score)
        rates = real_rates(players, box_score, self._rotation.weights)
        coach = scaled(real)
        plans = []
        for setting, values in settings.items():
            for value in values:
                result = self._plans(replace(self._decision, **{setting: value})).plan_with(players, PlanRequest())
                if result.plan is None or not real.keys() <= {player.player_id for player in result.players}:
                    return None
                planned = {item.player_id: float(item.minutes) for item in result.plan.minutes}
                first = {starter.player_id for starter in result.plan.starters}
                everyone = planned.keys() | coach.keys()
                plans.append(
                    StudyPlan(
                        setting=setting,
                        value=value,
                        day=players.date,
                        gain=minutes_value(planned, rates) - minutes_value(coach, rates),
                        same_starters=len(first & starters),
                        minutes_mae=float(np.mean([abs(planned.get(p, 0.0) - coach.get(p, 0.0)) for p in everyone])),
                        shape=plan_shape(planned, first, self._minutes.max_player),
                    )
                )
        return plans, plan_shape(coach, starters, self._minutes.max_player)

    def problem(self, team_id: str, game_id: str, minutes: MinutesSettings, max_rotation: int) -> dict | None:
        """Return the items and the limits of a plan, as the planner sends them, or None when it has no plan."""
        players = self._players.players(team_id, game_id)
        locks: dict[str, Lock] = {player.player_id: "out" for player in players.players if not player.availability}
        result = self._plans(self._decision).plan_with(players, PlanRequest(locks=locks))
        if result.plan is None:
            return None
        items = plan_items(list(result.players), locks, {}, minutes, self._decision)
        return {"items": items, "limits": build_limits(max_rotation, minutes)}


def score_settings(games: list[list[StudyPlan]], used: Callable[[str], float]) -> list[SettingScore]:
    """Return the mean of each value of each setting. The change is against the value that the app uses."""
    scores = []
    for index, first in enumerate(games[0]):
        plans = [plans[index] for plans in games]
        base = next(
            i for i, plan in enumerate(games[0]) if plan.setting == first.setting and plan.value == used(plan.setting)
        )
        days = [plan.day for plan in plans]
        scores.append(
            SettingScore(
                setting=first.setting,
                value=first.value,
                used=index == base,
                games=len(plans),
                gain=difference([plan.gain for plan in plans], days),
                change=difference([plans_of[index].gain - plans_of[base].gain for plans_of in games], days),
                same_starters=float(np.mean([plan.same_starters for plan in plans])),
                minutes_mae=float(np.mean([plan.minutes_mae for plan in plans])),
            )
        )
    return scores


def mean_shape(shapes: list[PlanShape]) -> dict[str, float]:
    """Return the mean shape of a set of rotations."""
    return {
        "players": float(np.mean([shape.players for shape in shapes])),
        "most_minutes": float(np.mean([shape.most_minutes for shape in shapes])),
        "top5_minutes": float(np.mean([shape.top5_minutes for shape in shapes])),
        "all_starters_at_limit": float(np.mean([shape.starters_at_limit == STARTERS for shape in shapes])),
        "bench_above_starter": float(np.mean([shape.bench_above_starter for shape in shapes])),
    }


def season_games(conn: psycopg.Connection, schema: GameDataSchema, season: int) -> dict[str, list[str]]:
    """Return the IDs of the games of each team, in order."""
    games = read_frame(conn, queries.SEASON_GAMES, (season,), schema.games)
    teams: dict[str, list[str]] = {}
    for game in games.sort_values(["game_date", "game_id"]).to_dict("records"):
        for side in ("home_team_id", "away_team_id"):
            teams.setdefault(game[side], []).append(game["game_id"])
    return teams
