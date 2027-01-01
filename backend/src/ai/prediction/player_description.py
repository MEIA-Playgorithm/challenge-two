"""Describe a player before a game: his form, his fatigue, his injury status and his prediction."""

from dataclasses import replace
from datetime import timedelta

import pandas as pd

from ai.prediction.player_predictor import Forecast
from ai.prediction.player_reader import GameRoster
from ai.prediction.prediction import GamePlayer, PlayerRanges, StatLine
from ai.prediction.production import player_range, weighted_production
from ai.prediction.roles import player_role
from ai.training.training import ModelVersion
from features.player_value import value_before
from features.usual_rotation import RECENT_GAMES, is_absent

POSITIONS = ["G", "F", "C"]
FORM_GAMES = 3
FATIGUE_GAMES = 3
FATIGUE_DAYS = 7
# With fewer players than this, the app also counts on the next most likely ones. From 2020-21 to 2024-25, 315 such
# players had a chance of 52% on average, and 72% of them played: the classifier does not see that the squad is short.
SHORT_SQUAD = 8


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


def availability(status: str | None, missed_games: int, chance: float | None) -> float:
    """Return 1 for a player that the app counts on and 0 for the others."""
    return 0.0 if is_absent(status, missed_games, chance) else 1.0


def fill_short_squad(players: list[GamePlayer]) -> list[GamePlayer]:
    """Count on the players with the best chance to play until the squad has 8. A player who is Out stays out."""
    missing = SHORT_SQUAD - sum(player.availability > 0 for player in players)
    spare = [
        player
        for player in players
        if not player.availability
        and player.status != "Out"
        and player.play_chance is not None
        and player.value_per_minute is not None
    ]
    spare.sort(key=lambda player: (-(player.play_chance or 0.0), player.player_id))
    called = {player.player_id for player in spare[: max(missing, 0)]}
    return [replace(player, availability=1.0) if player.player_id in called else player for player in players]


def describe_player(
    player_id: str, roster: GameRoster, forecast: Forecast | None, model: ModelVersion, weights: dict[str, float]
) -> GamePlayer:
    """Return one player of the list. The spread and the ranges come from the validation errors of the player model."""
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
            points=player_range(model, "points", prediction.points),
            rebounds=player_range(model, "rebounds_total", prediction.rebounds),
            assists=player_range(model, "assists", prediction.assists),
        )
        if prediction.source == "model":
            errors = [round(model.validation[f"mae_{stat}"], 1) for stat in ("points", "rebounds_total", "assists")]
            spread = StatLine(*errors)

    birth_date = roster.facts.birth_dates.get(player_id)
    # A player who is not in the raw players table keeps the name of the injury report.
    report_name = first_last_name(injury["player_name"]) if injury and pd.notna(injury["player_name"]) else None
    status = injury["status"] if injury else None
    joined = player_id in roster.joined
    missed_games = 0 if joined else roster.missed_games(player_id)
    chance = None if joined else roster.chances.get(player_id)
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
        availability=availability(status, missed_games, chance),
        play_chance=round_or_none(chance, 3) if chance is not None else None,
        prediction=prediction,
        spread=spread,
        minutes_prediction=minutes_prediction,
        ranges=ranges,
        value_per_minute=None,
        role=None,
        joined=joined,
        margin_value=None if games is None else round(value_before(games, roster.season_start), 2),
    )
    player = replace(player, role=player_role(prediction, player.predicted_minutes, player.position))
    if prediction is None or not player.predicted_minutes or player.predicted_minutes <= 0:
        return player
    return replace(player, value_per_minute=weighted_production(prediction, weights) / player.predicted_minutes)
