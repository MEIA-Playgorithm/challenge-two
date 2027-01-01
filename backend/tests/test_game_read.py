from dataclasses import replace
from datetime import date

import pytest

from ai.decision.game_reasons import game_reasons, reason_pairs
from ai.prediction.prediction import GamePlayer, PlayerPrediction


def player(name: str, rebounds: float = 5.0, assists: float = 5.0, **changes) -> GamePlayer:
    base = GamePlayer(
        player_id=name,
        name=name,
        position="G",
        age=None,
        minutes=30.0,
        points=10.0,
        rebounds=rebounds,
        assists=assists,
        fatigue=0.0,
        days_since_last_game=2,
        form=0.0,
        status=None,
        status_reason=None,
        cutoff=date(2024, 1, 1),
        missed_games=0,
        availability=1.0,
        prediction=PlayerPrediction(10.0, rebounds, assists, "average"),
        spread=None,
        minutes_prediction=None,
        ranges=None,
        value_per_minute=1.0,
        role=None,
    )
    return replace(base, **changes)


TEAM = [player(f"p{i}") for i in range(5)]


def test_2_equal_teams_give_no_reason_and_equal_pairs() -> None:
    reasons = game_reasons(TEAM, TEAM, 0.5)

    assert reasons == []
    assert [pair.value for pair in reason_pairs(reasons)] == [1.0, 1.0, 1.0]


def test_more_centres_are_no_reason_when_we_get_more_rebounds() -> None:
    centres = [player(f"c{i}", position="C", rebounds=1.0) for i in range(2)]

    assert game_reasons([*TEAM, player("big", rebounds=20.0)], [*TEAM, *centres], 0.5) == []


def test_a_loss_to_injuries_asks_for_the_stat_that_the_team_loses_most() -> None:
    ours = [*TEAM, player("big", rebounds=20.0, availability=0.0)]

    loss = game_reasons(ours, TEAM, 0.5)[0]

    assert loss.need == "rebounds"
    assert "big will not play" in loss.detail
    assert 2 <= loss.judgment <= 5


def test_their_rebounds_passing_and_best_player_and_a_low_chance_are_reasons() -> None:
    theirs = [player(f"t{i}", rebounds=7.0, assists=7.0) for i in range(5)]
    theirs.append(player("star", value_per_minute=3.0, availability=0.0))

    reasons = game_reasons(TEAM, theirs, 0.2)

    assert [(reason.need, reason.title) for reason in reasons] == [
        ("rebounds", "They are stronger on the boards"),
        ("assists", "They pass better"),
        ("points", "Their best player is out"),
        ("points", "They are the favourites"),
    ]
    points_rebounds = reason_pairs(reasons)[0]
    assert points_rebounds.value == pytest.approx(3 * 2 / reasons[0].judgment)
