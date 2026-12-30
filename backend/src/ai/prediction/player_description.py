"""Describe a player before a game: his form, his fatigue, his injury status and his prediction."""

from dataclasses import replace
from datetime import timedelta

import pandas as pd

from ai.prediction.player_predictor import Forecast
from ai.prediction.player_reader import GameRoster
from ai.prediction.prediction import GamePlayer, PlayerRanges, StatLine
from ai.prediction.production import eighty_percent_range, weighted_production
from ai.prediction.roles import player_role
from features.usual_rotation import NOT_PLAYING, RECENT_GAMES

POSITIONS = ["G", "F", "C"]
FORM_GAMES = 3
FATIGUE_GAMES = 3
FATIGUE_DAYS = 7
# A player who is not on the injury report and missed this many games in a row does not play. From 2020-21 to 2023-24,
# such a rotation player came back in 45% of the games after 2 missed games, and in 65% after 1.
ABSENT_GAMES = 2


def round_or_none(value: float, digits: int = 1) -> float | None:
    return None if pd.isna(value) else round(float(value), digits)


def production(games: pd.DataFrame) -> pd.Series:
    return games["points"] + 1.2 * games["rebounds_total"] + 1.5 * games["assists"]


def first_last_name(name: str) -> str:
    """Return "First Last" from the "Last, First" name of an injury report. A name with no comma stays as it is."""
    last, comma, first = name.partition(",")
    return f"{first.strip()} {last.strip()}" if comma else name.strip()


def position(player_id: str, roster: GameRoster) -> str:
    """Return the position that he started in most often, or the position of the players table."""
    games = roster.played.get(player_id)
    if games is not None:
        starts = games["starting_position"]
        starts = starts[starts.isin(POSITIONS)]
        if not starts.empty:
            return starts.mode().sort_values().iloc[0]
    return roster.facts.flag_positions.get(player_id, "F")


def availability(status: str | None, missed_games: int) -> float:
    """Return 1 for a player who can play and 0 for the others: the injury report first, then his last games."""
    absent = status is None and missed_games >= ABSENT_GAMES
    return 0.0 if status in NOT_PLAYING or absent else 1.0


def describe_player(
    player_id: str, roster: GameRoster, forecast: Forecast | None, errors: StatLine, weights: dict[str, float]
) -> GamePlayer:
    """Return one player of the list. errors is the validation MAE of each stat of the player model."""
    games = roster.played.get(player_id)
    injury = roster.injuries.get(player_id)
    minutes = points = rebounds = assists = None
    days_since_last_game = None
    fatigue = 0.0
    form = 0.0
    if games is not None:
        recent = games.tail(RECENT_GAMES)
        minutes = round_or_none(recent["minutes"].mean())
        points = round_or_none(recent["points"].mean())
        rebounds = round_or_none(recent["rebounds_total"].mean())
        assists = round_or_none(recent["assists"].mean())
        days_since_last_game = (roster.day - games["game_date"].iloc[-1]).days
        near = games[games["game_date"] >= roster.day - pd.Timedelta(days=FATIGUE_DAYS)]
        fatigue = round(float(near.tail(FATIGUE_GAMES)["minutes"].sum()), 1)
        change = production(recent.tail(FORM_GAMES)).mean() - production(recent).mean()
        form = 0.0 if pd.isna(change) else round(float(change), 2)

    prediction = spread = ranges = minutes_prediction = None
    if forecast is not None:
        prediction = forecast.prediction
        minutes_prediction = forecast.minutes
        ranges = PlayerRanges(
            points=eighty_percent_range(prediction.points, errors.points),
            rebounds=eighty_percent_range(prediction.rebounds, errors.rebounds),
            assists=eighty_percent_range(prediction.assists, errors.assists),
        )
        if prediction.source == "model":
            spread = StatLine(round(errors.points, 1), round(errors.rebounds, 1), round(errors.assists, 1))

    birth_date = roster.facts.birth_dates.get(player_id)
    # A player who is not in the raw players table keeps the name of the injury report.
    report_name = first_last_name(injury["player_name"]) if injury and pd.notna(injury["player_name"]) else None
    status = injury["status"] if injury else None
    joined = player_id in roster.joined
    missed_games = 0 if joined else roster.missed_games(player_id)
    player = GamePlayer(
        player_id=player_id,
        name=roster.facts.names.get(player_id) or report_name or player_id,
        position=position(player_id, roster),
        age=round_or_none((roster.day - birth_date).days / 365.25) if birth_date is not None else None,
        minutes=minutes,
        points=points,
        rebounds=rebounds,
        assists=assists,
        fatigue=fatigue,
        days_since_last_game=days_since_last_game,
        form=form,
        # The status and the reason come from the last injury report before the day of the game.
        status=status,
        status_reason=injury["reason"] if injury and pd.notna(injury["reason"]) else None,
        cutoff=roster.day.date() - timedelta(days=1),
        missed_games=missed_games,
        availability=availability(status, missed_games),
        prediction=prediction,
        spread=spread,
        minutes_prediction=minutes_prediction,
        ranges=ranges,
        value_per_minute=None,
        role=None,
        joined=joined,
    )
    player = replace(player, role=player_role(prediction, player.predicted_minutes, player.position))
    if prediction is None or not player.predicted_minutes or player.predicted_minutes <= 0:
        return player
    return replace(player, value_per_minute=weighted_production(prediction, weights) / player.predicted_minutes)
