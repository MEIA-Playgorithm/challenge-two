"""Score the models of the app season by season, and by the part of the season.

Each season is scored by models that learned only from the seasons before it.
"""

from dataclasses import dataclass
from statistics import NormalDist

import numpy as np
import pandas as pd

from ai.evaluation.decision_backtest import difference
from ai.evaluation.evaluation import Difference
from ai.training.evidence import DRAWS, SEED

# The part of the season: the first game number of each part, from the team that played fewer games.
PHASES = {"games 1 to 5": 0, "games 6 to 10": 5, "games 11 to 20": 10, "games 21 to 40": 20, "games 41 to 82": 40}


@dataclass(frozen=True)
class MarginScore:
    """How good the predicted margins are. A gain is the error of a simple rule minus the one of the model.

    said is the mean chance that the model gives to its favourite, and right the share of favourites that won. bias is
    the mean of the real minus the predicted home margin, and spread the standard deviation of the errors.
    """

    games: int
    error: float
    season_margin_gain: Difference
    team_rating_gain: Difference
    said: float
    right: float
    home_won: float
    bias: float
    spread: float
    brier: float


@dataclass(frozen=True)
class EarlyErrors:
    """Do the errors of a team in its first games say something about its next ones?

    carried is the part of the mean early error that comes back in the next games: 0 is nothing and 1 is all of it. A
    correction from the first results helps only when it is clearly above 0.
    """

    first_games: int
    next_games: int
    teams: int
    carried: Difference


@dataclass(frozen=True)
class PlayerScore:
    """The mean absolute error of 1 target. gain is the error of the recent form minus the one of the model."""

    rows: int
    error: float
    gain: Difference


def phase_of(games_played: pd.Series) -> pd.Series:
    """Return the name of the part of the season for each number of games already played."""
    places = np.searchsorted(list(PHASES.values()), games_played.to_numpy(), side="right") - 1
    return pd.Series(np.array(list(PHASES))[places], index=games_played.index)


def shifted_rule(train: pd.DataFrame, rows: pd.DataFrame, column: str, target: str) -> np.ndarray:
    """Return the column as the prediction, moved by its mean error on the train rows, as on the Models page."""
    mean = train[column].mean()
    shift = (train[target] - train[column].fillna(mean)).mean()
    return (rows[column].fillna(mean) + shift).to_numpy()


def line_rule(train: pd.DataFrame, rows: pd.DataFrame, column: str, target: str) -> np.ndarray:
    """Return the prediction of the best straight line through 1 column. The rating is not in points, so it needs one."""
    known = train.dropna(subset=[column])
    slope, start = np.polyfit(known[column], known[target], 1)
    return start + slope * rows[column].fillna(train[column].mean()).to_numpy()


def score_margins(rows: pd.DataFrame) -> MarginScore:
    """Score rows with the columns game_date, actual, predicted, season_margin, team_rating and sigma."""
    actual, predicted = rows["actual"].to_numpy(), rows["predicted"].to_numpy()
    errors, days = np.abs(actual - predicted), list(rows["game_date"])
    won = actual > 0
    chances = np.array([NormalDist(0.0, s).cdf(m) for m, s in zip(predicted, rows["sigma"], strict=True)])
    return MarginScore(
        games=len(rows),
        error=float(errors.mean()),
        season_margin_gain=difference(list(np.abs(actual - rows["season_margin"].to_numpy()) - errors), days),
        team_rating_gain=difference(list(np.abs(actual - rows["team_rating"].to_numpy()) - errors), days),
        said=float(np.maximum(chances, 1 - chances).mean()),
        right=float(((predicted > 0) == won).mean()),
        home_won=float(won.mean()),
        bias=float((actual - predicted).mean()),
        spread=float((actual - predicted).std(ddof=1)),
        brier=float(((chances - won) ** 2).mean()),
    )


def score_player_target(actual: np.ndarray, predicted: np.ndarray, rule: np.ndarray, days: pd.Series) -> PlayerScore:
    errors = np.abs(actual - predicted)
    return PlayerScore(len(actual), float(errors.mean()), difference(list(np.abs(actual - rule) - errors), list(days)))


def early_errors(rows: pd.DataFrame, first_games: int, next_games: int) -> EarlyErrors:
    """Compare the mean error of each team in its first games with the one in the games after them.

    rows also has the columns season, home_team_id and away_team_id, in the order of the games.
    """
    error = rows["actual"] - rows["predicted"]
    sides = [
        pd.DataFrame({"season": rows["season"], "team": rows[f"{side}_team_id"], "error": sign * error})
        for side, sign in (("home", 1), ("away", -1))
    ]
    # Both sides keep the index of the game, so a stable sort puts the games of a team in order again.
    teams = pd.concat(sides).sort_index(kind="stable").groupby(["season", "team"])["error"]
    early = teams.apply(lambda errors: errors.iloc[:first_games].mean()).to_numpy()
    later = teams.apply(lambda errors: errors.iloc[first_games : first_games + next_games].mean()).to_numpy()
    random = np.random.default_rng(SEED)
    drawn = random.integers(len(early), size=(DRAWS, len(early)))
    slopes = [np.polyfit(early[draw], later[draw], 1)[0] for draw in drawn]
    low, high = np.percentile(slopes, [2.5, 97.5])
    carried = Difference(float(np.polyfit(early, later, 1)[0]), float(low), float(high))
    return EarlyErrors(first_games, next_games, len(early), carried)
