from threading import Lock

import numpy as np
import pandas as pd

import queries
from ai.decision.assignment import NoStartingFiveError, assign_starters, can_start, greedy_starters_objective
from ai.decision.planning import (
    CriteriaCorrelation,
    CriteriaCorrelations,
    Criterion,
    DecisionCriteria,
    DecisionSettings,
    Preset,
    RankedPlayer,
    Ranking,
    StarterCandidate,
    StartingFive,
)
from ai.decision.request_cache import RequestCache
from ai.decision.starters import lock_problem
from ai.decisions_client import DecisionsClient
from ai.prediction.game_players_service import GamePlayersService
from ai.prediction.prediction import GamePlayer
from config import DataViewSettings
from db import connect, read_frame
from errors import InvalidDataError
from settings import DatabaseSettings

GAME_DTYPES = {"game_id": "str", "home_team_id": "str", "away_team_id": "str"}
# Checked in the correlation check, but not a criterion: the starter fill uses it.
CHECKED_ONLY = "availability"
DEFAULT_AGE = 27
YOUTH_BASE = 40
LOCK_VALUES = ("out", "starter")

CRITERIA = (
    Criterion("production", "Production", "Points + 1.2 rebounds + 1.5 assists. More is better.", True),
    Criterion(
        "fatigue",
        "Fatigue",
        "His minutes in his last 3 played games in the 7 days before the game. Less is better.",
        False,
    ),
    Criterion("rest", "Rest days", "Days since the last game, minus 1. More is better.", True),
    Criterion(
        "form",
        "Form",
        "Production per game in the last 3 games minus the last 10. More is better.",
        True,
    ),
    Criterion("youth", "Youth", "40 minus the age. Younger players score higher.", True),
)


def criteria_values(player: GamePlayer) -> list[float] | None:
    """Return the raw value of each criterion, or None for a player with no prediction or no earlier game."""
    if player.prediction is None or player.days_since_last_game is None:
        return None
    prediction = player.prediction
    return [
        prediction.points + 1.2 * prediction.rebounds + 1.5 * prediction.assists,
        player.fatigue,
        float(player.days_since_last_game - 1),
        player.form,
        YOUTH_BASE - (player.age if player.age is not None else DEFAULT_AGE),
    ]


class RankingService:
    """Rank the players of a game with TOPSIS. The weights come from an AHP pair matrix."""

    def __init__(
        self,
        decision_settings: DecisionSettings,
        min_players: int,
        data_view_settings: DataViewSettings,
        database: DatabaseSettings,
        game_players_service: GamePlayersService,
        decisions_client: DecisionsClient,
    ) -> None:
        self._settings = decision_settings
        self._min_players = min_players
        self._view = data_view_settings
        self._database = database
        self._game_players = game_players_service
        self._decisions = decisions_client
        self._correlations: CriteriaCorrelations | None = None
        self._cache: RequestCache[Ranking] = RequestCache()
        self._lock = Lock()

    def criteria(self) -> DecisionCriteria:
        presets = []
        for preset in self._settings.presets:
            result = self._decisions.ahp(preset.comparisons)
            presets.append(
                Preset(preset.name, preset.comparisons, tuple(result["weights"]), result["consistency_ratio"])
            )
        return DecisionCriteria(CRITERIA, tuple(presets))

    def ranking(
        self,
        team_id: str,
        game_id: str,
        comparisons: list[list[float]],
        locks: dict[str, str],
    ) -> Ranking:
        """Return the ranking. The last requests are cached in this process."""
        key = RequestCache.key(team_id, game_id, comparisons, locks)
        return self._cache.get(key, lambda: self.compute_ranking(team_id, game_id, comparisons, locks))

    def compute_ranking(
        self,
        team_id: str,
        game_id: str,
        comparisons: list[list[float]],
        locks: dict[str, str],
    ) -> Ranking:
        """Return the ranking with no cache."""
        if len(comparisons) != len(CRITERIA):
            raise InvalidDataError(f"The pair matrix needs {len(CRITERIA)} rows, one for each criterion.")
        if any(lock not in LOCK_VALUES for lock in locks.values()):
            raise InvalidDataError(f"A lock must be one of: {', '.join(LOCK_VALUES)}.")
        result = self._decisions.ahp(comparisons)
        rows = self._rows(team_id, game_id)
        # The service gets no empty matrix.
        closeness = (
            self._decisions.topsis([values for _, values in rows], result["weights"], [c.benefit for c in CRITERIA])
            if rows
            else []
        )
        order = sorted(range(len(rows)), key=lambda i: closeness[i], reverse=True)
        ordered = [(rows[i][0].player_id, rows[i][0].position) for i in order]
        problem = self._unknown_starter(rows, locks) or lock_problem(ordered, locks, self._min_players)
        candidates = [
            StarterCandidate(rows[i][0].player_id, rows[i][0].position, closeness[i], rows[i][0].availability)
            for i in order
        ]
        threshold = self._settings.availability_threshold
        fit = self._settings.off_position_fit
        assignment = None
        starting = None
        if not problem:
            try:
                assignment = assign_starters(self._decisions, candidates, locks, fit, threshold)
            except NoStartingFiveError as error:
                problem = str(error)
        if assignment is not None:
            greedy = greedy_starters_objective(candidates, locks, fit, threshold)
            starting = StartingFive(round(assignment.objective, 4), round(greedy, 4), fit, threshold)
        slots = assignment.slots if assignment else {}
        by_id = {c.player_id: c for c in candidates}
        players = tuple(
            RankedPlayer(
                player_id=rows[i][0].player_id,
                name=rows[i][0].name,
                position=rows[i][0].position,
                closeness=closeness[i],
                rank=rank,
                starter=rows[i][0].player_id in slots,
                values=tuple(rows[i][1]),
                slot=slots.get(rows[i][0].player_id),
                off_position=slots.get(rows[i][0].player_id, rows[i][0].position) != rows[i][0].position,
                availability=rows[i][0].availability,
                can_start=can_start(by_id[rows[i][0].player_id], locks.get(rows[i][0].player_id), threshold),
            )
            for rank, i in enumerate(order, start=1)
        )
        return Ranking(
            weights=tuple(result["weights"]),
            consistency_ratio=result["consistency_ratio"],
            consistent=result["consistent"],
            lock_error=problem,
            players=players,
            starting=starting,
        )

    @staticmethod
    def _unknown_starter(rows: list[tuple[GamePlayer, list[float]]], locks: dict[str, str]) -> str | None:
        """Return a message for a locked starter that is not ranked, or None. A lock "out" on such a player is ignored."""
        ranked = {player.player_id for player, _ in rows}
        for player_id, lock in locks.items():
            if lock == "starter" and player_id not in ranked:
                return f"Player {player_id} is locked but has no prediction for this game."
        return None

    def _rows(self, team_id: str, game_id: str) -> list[tuple[GamePlayer, list[float]]]:
        """Return each player of the game with his criteria values. Players with no values are left out."""
        rows = []
        for player in self._game_players.players(team_id, game_id).players:
            values = criteria_values(player)
            if values is not None:
                rows.append((player, values))
        return rows

    def correlations(self) -> CriteriaCorrelations:
        with self._lock:
            if self._correlations is None:
                self._correlations = self._compute_correlations()
            return self._correlations

    def _compute_correlations(self) -> CriteriaCorrelations:
        """Return the Pearson correlation of each pair of criteria.

        The rows are the players that the players route gives for both teams of some games of the last season.
        The games are spread evenly over the season.
        """
        with connect(self._database) as conn:
            games = read_frame(
                conn,
                queries.SEASON_GAME_IDS,
                (self._view.last_season,),
                GAME_DTYPES,
            )
        count = min(self._settings.correlation_games, len(games))
        picks = np.linspace(0, len(games) - 1, count).round().astype(int) if count else []
        values = []
        team_games = 0
        for _, game in games.iloc[picks].iterrows():
            for team_id in (game["home_team_id"], game["away_team_id"]):
                team_games += 1
                values.extend([*row, player.availability] for player, row in self._rows(team_id, game["game_id"]))
        keys = [criterion.key for criterion in CRITERIA] + [CHECKED_ONLY]
        # A column with no spread has no correlation: it counts as 0.
        matrix = pd.DataFrame(values, columns=keys).corr().fillna(0.0)
        pairs = tuple(
            CriteriaCorrelation(a, b, round(float(matrix.loc[a, b]), 3))
            for i, a in enumerate(keys)
            for b in keys[i + 1 :]
        )
        return CriteriaCorrelations(tuple(keys), team_games, pairs)
