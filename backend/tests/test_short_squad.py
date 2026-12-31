"""With few players left, the app counts on the next most likely ones (ai/prediction/player_description.py)."""

from ai.prediction.player_description import SHORT_SQUAD, fill_short_squad
from ai.prediction.prediction import GamePlayer
from test_plan import game_player


def squad(sure: int) -> list[GamePlayer]:
    """Return some players that the app counts on, and 4 that it does not."""
    return [
        *[game_player(player_id=f"sure {number}", play_chance=0.9) for number in range(sure)],
        game_player(player_id="unlikely", availability=0.0, play_chance=0.2),
        game_player(player_id="close", availability=0.0, play_chance=0.55),
        game_player(player_id="out", availability=0.0, play_chance=0.58, status="Out"),
        game_player(player_id="unknown", availability=0.0, play_chance=None),
    ]


def counted(players: list[GamePlayer]) -> set[str]:
    return {player.player_id for player in players if player.availability and not player.player_id.startswith("sure")}


def test_the_most_likely_players_fill_a_short_squad() -> None:
    assert counted(fill_short_squad(squad(SHORT_SQUAD - 1))) == {"close"}
    assert counted(fill_short_squad(squad(SHORT_SQUAD - 2))) == {"close", "unlikely"}


def test_a_player_who_is_out_never_fills_the_squad() -> None:
    assert counted(fill_short_squad(squad(3))) == {"close", "unlikely"}


def test_a_full_squad_stays_the_same() -> None:
    players = squad(SHORT_SQUAD)
    assert fill_short_squad(players) == players
