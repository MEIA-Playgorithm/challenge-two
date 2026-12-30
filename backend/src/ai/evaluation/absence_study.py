"""Test the rule for a player who is not on the injury report and missed the last games of his team."""

from collections import defaultdict, deque
from dataclasses import dataclass, replace
from datetime import date

import numpy as np
import pandas as pd

from ai.decision.plan_service import PlanService
from ai.decision.planning import PlanRequest
from ai.evaluation.decision_backtest import difference
from ai.evaluation.evaluation import Difference
from ai.evaluation.real_value import minutes_value, real_rates, scaled
from ai.prediction.box_score_service import BoxScoreService
from ai.prediction.game_players_service import GamePlayersService
from ai.prediction.prediction import GamePlayer
from features.usual_rotation import ROSTER_TEAM_GAMES, TEAM_MINUTES

# The study counts the players with these mean minutes in their last games: the ones who matter for a rotation.
ROTATION_MINUTES = 12
MINUTES_GAMES = 5
# No player misses this many games, so nobody is out by the rule.
NO_RULE = 99


@dataclass(frozen=True)
class Attendance:
    """How many of the players who missed this many games in a row played the next one, with no line on the report."""

    missed_games: int
    players: int
    played: float


@dataclass(frozen=True)
class RuleTrial:
    """A plan with 1 value of the rule. gain is the real value of its minutes minus the ones of the coach."""

    day: date
    gain: float
    absent_share: float
    # The rotation players that the rule left out and who played.
    wrongly_out: int


@dataclass(frozen=True)
class RuleScore:
    """The mean of a value of the rule over the games. change compares with no rule."""

    missed_games: int
    games: int
    gain: float
    change: Difference
    absent_share: float
    wrongly_out: float


def attendance(games: pd.DataFrame, player_games: pd.DataFrame, reports: pd.DataFrame) -> list[Attendance]:
    """Count who plays, for each number of missed games. The games of a team need an injury report."""
    minutes: dict[tuple[str, str], dict[str, float]] = defaultdict(dict)
    for row in player_games[player_games["minutes"] > 0].to_dict("records"):
        minutes[(row["game_id"], row["team_id"])][row["player_id"]] = row["minutes"]
    reported: dict[tuple[str, str], set[str]] = defaultdict(set)
    for row in reports.to_dict("records"):
        reported[(row["game_id"], row["team_id"])].add(row["person_id"])

    counts: dict[int, list[bool]] = defaultdict(list)
    last_team: dict[str, str] = {}
    lineups: dict[tuple[int, str], deque] = defaultdict(lambda: deque(maxlen=ROSTER_TEAM_GAMES))
    for game in games.sort_values(["game_date", "game_id"]).to_dict("records"):
        for team in (game["home_team_id"], game["away_team_id"]):
            now, listed = minutes[(game["game_id"], team)], reported[(game["game_id"], team)]
            recent = lineups[(game["season_start"], team)]
            if listed and len(recent) == ROSTER_TEAM_GAMES:
                for player in {player for lineup in recent for player in lineup} - listed:
                    known = [lineup[player] for lineup in recent if player in lineup][-MINUTES_GAMES:]
                    if last_team[player] == team and np.mean(known) >= ROTATION_MINUTES:
                        missed = next(i for i, lineup in enumerate(reversed(recent)) if player in lineup)
                        counts[missed].append(player in now)
            recent.append(now)
            last_team.update(dict.fromkeys(now, team))
    return [Attendance(missed, len(played), float(np.mean(played))) for missed, played in sorted(counts.items())]


def with_rule(player: GamePlayer, missed_games: int) -> GamePlayer:
    """Return the player with his availability under another value of the rule. The report keeps its word."""
    if player.status is not None:
        return player
    return replace(player, availability=float(player.missed_games < missed_games))


def rule_trials(
    players: GamePlayersService,
    box_scores: BoxScoreService,
    plans: PlanService,
    weights: dict[str, float],
    game: tuple[str, str],
    rules: tuple[int, ...],
) -> list[RuleTrial] | None:
    """Plan a game with each value of the rule. A planned player who did not play gives nothing."""
    listed = players.players(*game)
    box_score = box_scores.box_score(*game)
    real = {line.player_id: line.minutes for line in box_score.players if line.played}
    rates = {p: rate if p in real else 0.0 for p, rate in real_rates(listed, box_score, weights).items()}
    coach = minutes_value(scaled(real), rates)
    trials = []
    for rule in rules:
        known = replace(listed, players=[with_rule(player, rule) for player in listed.players])
        plan = plans.plan_with(known, PlanRequest()).plan
        if plan is None:
            return None
        planned = {item.player_id: float(item.minutes) for item in plan.minutes}
        wrong = [
            player
            for player in known.players
            if player.status is None
            and not player.availability
            and player.player_id in real
            and (player.predicted_minutes or 0) >= ROTATION_MINUTES
        ]
        absent = sum(minutes for player, minutes in planned.items() if player not in real)
        trials.append(RuleTrial(listed.date, minutes_value(planned, rates) - coach, absent / TEAM_MINUTES, len(wrong)))
    return trials


def score_rules(games: list[list[RuleTrial]], rules: tuple[int, ...]) -> list[RuleScore]:
    """Return the mean of each value of the rule. The first value is the one with no rule."""
    days = [trials[0].day for trials in games]
    return [
        RuleScore(
            missed_games=rule,
            games=len(games),
            gain=float(np.mean([trials[i].gain for trials in games])),
            change=difference([trials[i].gain - trials[0].gain for trials in games], days),
            absent_share=float(np.mean([trials[i].absent_share for trials in games])),
            wrongly_out=float(np.mean([trials[i].wrongly_out for trials in games])),
        )
        for i, rule in enumerate(rules)
    ]
