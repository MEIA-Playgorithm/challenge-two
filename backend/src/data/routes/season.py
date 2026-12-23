"""The routes of the season tables: the games and the roster of a team."""

from datetime import date

from fastapi import APIRouter

from data.season import PlayerHistory, TeamRoster, TeamSeason
from dependencies import SeasonServiceDep

router = APIRouter(tags=["Season"])


@router.get("/season/{team_id}/games")
def get_team_games(team_id: str, service: SeasonServiceDep) -> TeamSeason:
    return service.team_season(team_id)


@router.get("/season/{team_id}/roster")
def get_team_roster(team_id: str, before: date, service: SeasonServiceDep) -> TeamRoster:
    return service.team_roster(team_id, before)


@router.get("/season/{team_id}/players/{player_id}")
def get_player_history(
    team_id: str, player_id: str, before: date, service: SeasonServiceDep, season: int | None = None
) -> PlayerHistory:
    return service.player_history(team_id, player_id, before, season)
