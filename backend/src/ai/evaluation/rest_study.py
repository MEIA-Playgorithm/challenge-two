"""Test the rest nights, the plan without a player and the price of an absence on real games."""

from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import date

import numpy as np
import pandas as pd

from ai.decision.plan_problem import player_cap
from ai.decision.plan_service import PlanService
from ai.decision.planning import Lock, MinutesSettings, PlanPlayer, PlanRequest
from ai.decision.rest_nights import RestRequest
from ai.decision.rest_service import RestService, named_choices
from ai.evaluation.decision_backtest import as_played, difference
from ai.evaluation.evaluation import Difference
from ai.evaluation.real_value import minutes_value, real_rates
from ai.prediction.box_score_service import BoxScoreService
from ai.prediction.game_players_service import GamePlayersService
from config import GameDataSchema
from errors import InvalidDataError
from features.opening_squads import TeamLists, opening_squads
from features.player_value import add_lineup_value
from features.usual_rotation import NOT_PLAYING, RECENT_GAMES, absent_players

# The players of each plan who get a plan B in the study: the ones with the most minutes.
ABSENT_PLAYERS = 3
# The input of the win model that changes when a player is out.
ABSENCE_INPUTS = ("diff_lineup_value",)
# A teammate with these minutes in the last game of the team is a regular.
REGULAR_MINUTES = 20


@dataclass(frozen=True)
class RestTrial:
    """1 window of games. Each way to choose the nights holds its expected wins and its chance of the goal."""

    day: date
    nobody: tuple[float, float]
    ways: dict[str, tuple[float, float]]
    # The win chance that the best player costs in each game, when he rests alone.
    star_costs: tuple[float, ...]


def rest_trial(
    service: RestService, team_id: str, game_id: str, games: int, target: int, resting: int
) -> RestTrial | None:
    """Rest the players with the most predicted minutes 1 night each, and compare the ways to choose the nights."""
    request = RestRequest(games, target)
    try:
        first = service.rest(team_id, game_id, request)
        players = tuple(player.player_id for player in first.players[:resting])
        table = service.table(team_id, game_id, replace(request, resting=players))
    except InvalidDataError:
        return None
    scored = service.choices(table, players, target)
    costs = first.players[0].costs
    if not scored or any(cost is None for cost in costs):
        return None
    ways = {
        choice.name: (choice.expected_wins, choice.target_probability)
        for choice in named_choices(scored, players, table)
    }
    # The mean over every allowed choice is what a coach gets when he picks the nights at random.
    ways["random"] = (
        float(np.mean([choice.expected_wins for _, choice in scored])),
        float(np.mean([choice.target_probability for _, choice in scored])),
    )
    nobody = (first.nobody.expected_wins, first.nobody.target_probability)
    return RestTrial(first.games[0].date, nobody, ways, tuple(cost for cost in costs if cost is not None))


def score_rest(trials: list[RestTrial]) -> dict[str, object]:
    """Return what the best nights gain over each other way, in wins and in points of goal chance."""
    days = [trial.day for trial in trials]
    summary: dict[str, object] = {
        "windows": len(trials),
        "price_of_rest_wins": difference([t.nobody[0] - t.ways["best"][0] for t in trials], days),
        "star_cost": difference([100 * float(np.mean(t.star_costs)) for t in trials], days),
        "star_cost_range": difference([100 * (max(t.star_costs) - min(t.star_costs)) for t in trials], days),
    }
    for name in ("back_to_back", "random", "worst"):
        known = [trial for trial in trials if name in trial.ways]
        known_days = [trial.day for trial in known]
        gains = [100 * (t.ways["best"][1] - t.ways[name][1]) for t in known]
        summary[f"best_over_{name}"] = {
            "windows": len(known),
            "wins": difference([t.ways["best"][0] - t.ways[name][0] for t in known], known_days),
            "goal_points": difference(gains, known_days),
            "most_goal_points": max(gains),
        }
    return summary


@dataclass(frozen=True)
class RepairTrial:
    """The real production of 2 answers to the absence of 1 player: a new plan, and a simple repair of the old one."""

    day: date
    planned_again: float
    repaired: float


def repair(
    planned: dict[str, float], absent: str, players: list[PlanPlayer], minutes: MinutesSettings
) -> dict[str, float]:
    """Share the minutes of the absent player among the others in proportion to their minutes, inside their limits."""
    limits = {player.player_id: float(player_cap(player, {}, minutes)) for player in players}
    given = {player: value for player, value in planned.items() if player != absent}
    full: dict[str, float] = {}
    # A player who would pass his limit stays on it, and the others share what is left. Each round fixes 1 or more.
    while len(full) < len(given):
        free = {player: value for player, value in given.items() if player not in full}
        scale = (sum(planned.values()) - sum(full.values())) / sum(free.values())
        over = {player: limits[player] for player, value in free.items() if value * scale > limits[player]}
        if not over:
            return {**full, **{player: value * scale for player, value in free.items()}}
        full |= over
    return full


def repair_trials(
    players: GamePlayersService,
    box_scores: BoxScoreService,
    plans: PlanService,
    minutes: MinutesSettings,
    weights: dict[str, float],
    game: tuple[str, str],
) -> list[RepairTrial]:
    """Plan a game with the players who played, take each of the top players out, and value both answers."""
    box_score = box_scores.box_score(*game)
    listed = as_played(players.players(*game), box_score)
    out: dict[str, Lock] = {player.player_id: "out" for player in listed.players if not player.availability}
    result = plans.plan_with(listed, PlanRequest(locks=out))
    if result.plan is None:
        return []
    rates = real_rates(listed, box_score, weights)
    planned = {item.player_id: float(item.minutes) for item in result.plan.minutes}
    trials = []
    for absent in sorted(planned, key=lambda player: -planned[player])[:ABSENT_PLAYERS]:
        other = plans.plan_with(listed, PlanRequest(locks={**out, absent: "out"})).plan
        repaired = repair(planned, absent, list(result.players), minutes)
        # A short team cannot always fill 240 minutes, and then the 2 answers are not comparable.
        if other is None or abs(sum(repaired.values()) - minutes.total) > 1e-6:
            continue
        again = {item.player_id: float(item.minutes) for item in other.minutes}
        trials.append(RepairTrial(listed.date, minutes_value(again, rates), minutes_value(repaired, rates)))
    return trials


def score_repair(trials: list[RepairTrial]) -> dict[str, object]:
    gains = [trial.planned_again - trial.repaired for trial in trials]
    return {
        "absences": len(trials),
        "planned_again": float(np.mean([trial.planned_again for trial in trials])),
        "gain": difference(gains, [trial.day for trial in trials]),
        "better_share": float(np.mean([gain > 0 for gain in gains])),
    }


def star_absences(
    games: pd.DataFrame, player_games: pd.DataFrame, reports: pd.DataFrame, weights: dict[str, float], min_games: int
) -> pd.DataFrame:
    """Return the games where the best player of a team is on the injury report and did not play.

    The best player has the highest mean production in his last 10 games of the season, among the ones who played the
    last game of the team. So each row is the first game of an absence, before the other features know about it.
    others_out counts the regulars of that last game who did not play either.
    """
    played = player_games[player_games["minutes"] > 0]
    production = sum(weight * played[stat].fillna(0) for stat, weight in weights.items())
    lineups: dict[tuple[str, str], dict[str, float]] = defaultdict(dict)
    minutes: dict[tuple[str, str], dict[str, float]] = defaultdict(dict)
    rows = zip(played["game_id"], played["team_id"], played["player_id"], production, played["minutes"], strict=True)
    for game_id, team_id, player_id, value, given in rows:
        lineups[(game_id, team_id)][player_id] = value
        minutes[(game_id, team_id)][player_id] = given
    missing = reports[reports["status"].isin(NOT_PLAYING)]
    out = set(zip(missing["game_id"], missing["team_id"], missing["person_id"], strict=True))

    recent: dict[tuple[int, str], list[float]] = defaultdict(list)
    previous: dict[tuple[int, str], dict[str, float]] = {}
    found = []
    for game in games.sort_values(["game_date", "game_id"]).to_dict("records"):
        season = game["season_start"]
        for side in ("home", "away"):
            team = game[f"{side}_team_id"]
            now = lineups[(game["game_id"], team)]
            means = {
                player: float(np.mean(recent[(season, player)][-RECENT_GAMES:]))
                for player in previous.get((season, team), {})
                if len(recent[(season, player)]) >= min_games
            }
            star = max(means, key=lambda player: means[player], default=None)
            if star and star not in now and (game["game_id"], team, star) in out:
                regulars = {p for p, given in previous[(season, team)].items() if given >= REGULAR_MINUTES}
                others = len(regulars - now.keys() - {star})
                found.append((game["game_id"], team, star, side == "home", others))
            for player, value in now.items():
                recent[(season, player)].append(value)
            previous[(season, team)] = minutes[(game["game_id"], team)]
    return pd.DataFrame(found, columns=["game_id", "team_id", "player_id", "home", "others_out"])


def without_star(absent: pd.DataFrame, absences: pd.DataFrame) -> pd.DataFrame:
    """Return the absent players as if the best player of each absence could play."""
    stars = set(zip(absences["game_id"], absences["player_id"], strict=True))
    listed = [pair in stars for pair in zip(absent["game_id"], absent["person_id"], strict=True)]
    return absent[~np.array(listed, dtype=bool)]


def absence_differences(
    games: pd.DataFrame,
    player_games: pd.DataFrame,
    reports: pd.DataFrame,
    chances: pd.DataFrame,
    weights: dict[str, float],
    schema: GameDataSchema,
) -> pd.DataFrame:
    """Return each absence of a best player, with the inputs as they are (without him) and as if he played (with him).

    Each of ABSENCE_INPUTS gives 2 columns, diff_lineup_value_without and diff_lineup_value_with.
    """
    absences = star_absences(games, player_games, reports, weights, schema.player_min_games)
    fixtures = games[games["game_id"].isin(absences["game_id"])]
    absent = absent_players(reports, chances)
    squads = opening_squads(games, player_games, reports)
    for name, listed in (("without", absent), ("with", without_star(absent, absences))):
        filled = add_lineup_value(fixtures, player_games, games, listed, TeamLists(squads, reports))
        for column in ABSENCE_INPUTS:
            absences[f"{column}_{name}"] = absences["game_id"].map(filled.set_index("game_id")[column])
    return absences.dropna(subset=["diff_lineup_value_without", "diff_lineup_value_with"])


@dataclass(frozen=True)
class AbsenceMargins:
    """What the absence of the best player costs his team, in points of margin.

    predicted_drop is the margin of the model with him minus the one without him. real_drop is the margin of the model
    with him minus the real margin. gap is real_drop minus predicted_drop: 0 when the model prices an absence well.
    """

    games: int
    predicted_drop: Difference
    real_drop: Difference
    gap: Difference


def score_absences(rows: pd.DataFrame) -> AbsenceMargins:
    """Compare the margins of the rows: the real one, and the predicted ones with and without him, for his team."""
    days = [day.date() for day in rows["game_date"]]
    predicted, real = rows["margin_with"] - rows["margin_without"], rows["margin_with"] - rows["margin"]
    return AbsenceMargins(
        games=len(rows),
        predicted_drop=difference(predicted.tolist(), days),
        real_drop=difference(real.tolist(), days),
        gap=difference((real - predicted).tolist(), days),
    )


def score_factor(chosen_on: pd.DataFrame, tested_on: pd.DataFrame) -> dict[str, object]:
    """Multiply the predicted drop by the factor that fits the first games, and test it on the others.

    error_change is the change of the absolute error of the margin, in points: below 0 the factor helps.
    """

    def drops(rows: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
        return rows["margin_with"] - rows["margin_without"], rows["margin_with"] - rows["margin"]

    predicted, real = drops(chosen_on)
    factor = float(real.mean() / predicted.mean())
    predicted, real = drops(tested_on)
    change = (real - factor * predicted).abs() - (real - predicted).abs()
    return {
        "factor": factor,
        "games": len(tested_on),
        "mae_before": float((real - predicted).abs().mean()),
        "mae_after": float((real - factor * predicted).abs().mean()),
        "error_change": difference(change.tolist(), [day.date() for day in tested_on["game_date"]]),
    }
