from dataclasses import dataclass

import pandas as pd

from ai.decision.request_cache import RequestCache
from ai.ml_client import MlClient
from ai.training.play_classifier import PLAY_ROW_TYPES, season_chances
from config import GameDataSchema
from db import connect, write_table
from features.availability_features import availability_rows
from features.expected_rotation import position_shares
from features.game_features import build_features
from features.opening_squads import TeamLists, opening_squads
from features.player_features import build_player_features
from features.player_value import add_lineup_value
from features.usual_rotation import absent_players, add_plan_differences
from preparation.clean_data import (
    injury_audit,
    injury_file_counts,
    last_injury_reports,
    prepare_every_report,
    prepare_games,
    prepare_player_games,
    prepare_schedule,
    prepare_team_games,
    prepare_teams,
    reports_of_the_day_before,
)
from preparation.raw_data_repository import RawDataRepository
from settings import DatabaseSettings

# The seasons before the first rows of the chance to play that give the past of each player.
HISTORY_SEASONS = 2


@dataclass(frozen=True)
class TableCount:
    name: str
    rows: int


@dataclass(frozen=True)
class PreparationResult:
    tables: list[TableCount]


class PreparationService:
    """Clean the raw CSV files, build the features and write 11 tables to the database.

    The tables are emptied and filled again at each run. The run is one transaction. caches holds the answers built from
    the old tables, so a run clears them.
    """

    def __init__(
        self,
        game_data_schema: GameDataSchema,
        raw_data_repository: RawDataRepository,
        database: DatabaseSettings,
        weights: dict[str, float],
        ml_client: MlClient,
        caches: tuple[RequestCache, ...] = (),
    ) -> None:
        self._caches = caches
        self._ml = ml_client
        self._schema = game_data_schema
        self._weights = weights
        self._repository = raw_data_repository
        self._database = database

    def prepare(self) -> PreparationResult:
        schema = self._schema
        games = prepare_games(self._repository.read(schema.games_file, schema.raw_games), schema)
        team_games = prepare_team_games(
            self._repository.read(schema.team_statistics_file, schema.raw_team_statistics), schema
        )
        player_games = prepare_player_games(
            self._repository.read(schema.player_statistics_file, schema.raw_player_statistics), games, schema
        )
        schedule = prepare_schedule(
            [
                self._repository.read(file, columns)
                for file, columns in zip(schema.schedule_files, schema.raw_schedule, strict=True)
            ],
            schema,
        )
        teams = prepare_teams(self._repository.read(schema.teams_file, schema.raw_teams), schema)
        injury_reports, final_reports, audit = self._injury_tables(int(games["season_start"].max()))
        # The feature tables cover the seasons from the first season of the config.
        feature_games = games[games["season_start"] >= schema.first_season]
        play_rows = self._play_rows(games, player_games, injury_reports, final_reports)
        play_chances = season_chances(self._ml, play_rows)
        positions = position_shares(self._repository.read(schema.players_file, schema.raw_players))
        player_features = build_player_features(
            player_games, feature_games, injury_reports, schema, play_chances, positions
        )
        game_features = add_plan_differences(
            build_features(feature_games, team_games, schema),
            player_games,
            feature_games,
            injury_reports,
            self._weights,
            schema.player_min_games,
        )
        absent = absent_players(injury_reports, play_chances)
        lists = TeamLists(opening_squads(feature_games, player_games, injury_reports), injury_reports)
        game_features = add_lineup_value(game_features, player_games, feature_games, absent, lists)
        tables = {
            "games": games,
            "team_games": team_games,
            "player_games": player_games,
            "game_features": game_features,
            "player_features": player_features,
            "schedule": schedule,
            "teams": teams,
            "injury_reports": injury_reports,
            "injury_audit": audit,
            "play_chances": play_chances,
            "play_rows": play_rows,
        }
        with connect(self._database) as conn:
            for name, frame in tables.items():
                write_table(conn, name, frame)
        for cache in self._caches:
            cache.clear()
        return PreparationResult([TableCount(name, len(frame)) for name, frame in tables.items()])

    def _play_rows(
        self, games: pd.DataFrame, player_games: pd.DataFrame, reports: pd.DataFrame, final_reports: pd.DataFrame
    ) -> pd.DataFrame:
        """Return the inputs of the chance to play of each listed player, from the first season of the final reports."""
        first = self._schema.injury_reports_history_season
        # The seasons before the first rows give the last games and the career of each player.
        recent = games[games["season_start"] >= first - HISTORY_SEASONS]
        boxes = player_games[player_games["game_id"].isin(recent["game_id"])]
        rows = availability_rows(recent, boxes, reports, final_reports, first)
        return rows if len(rows) else pd.DataFrame(columns=list(PLAY_ROW_TYPES)).astype(PLAY_ROW_TYPES)

    def _injury_tables(self, last_season: int) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """Return the last reports from before the day of each game, the last ones of all, and the audit.

        It reads the file of each season to the last season of the games. The file of the history season has few games,
        so it only gives last reports of all.
        Each file is cleaned before the next one is read, so the raw rows of all seasons are never in memory together.
        """
        schema = self._schema
        usable, final, counts = [], [], []
        for season_start in range(schema.injury_reports_history_season, last_season + 1):
            # The file name holds the year in which the season ends.
            raw = self._repository.read(
                schema.injury_reports_file.format(year=season_start + 1), schema.raw_injury_reports
            )
            every = prepare_every_report(raw, schema)
            final.append(last_injury_reports(every, schema))
            if season_start >= schema.injury_reports_first_season:
                counts.append(injury_file_counts(season_start, raw))
                usable.append(reports_of_the_day_before(every))
        injury_reports = last_injury_reports(pd.concat(usable), schema)
        return injury_reports, pd.concat(final), injury_audit(counts, injury_reports, schema)
