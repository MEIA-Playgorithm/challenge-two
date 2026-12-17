import pandas as pd
import pytest

from conftest import SCHEMA
from features.game_features import add_plan_differences, build_features
from features.player_features import PLAYER_KEYS, build_player_features
from preparation.clean_data import parse_minutes, prepare_games, prepare_player_games, prepare_team_games

GOOD_GAME = {
    "gameId": "22100001",
    "gameDateTimeEst": "2021-10-20 19:00:00",
    "hometeamCity": "Atlanta",
    "hometeamName": "Hawks",
    "hometeamId": "1610612737",
    "awayteamCity": "Boston",
    "awayteamName": "Celtics",
    "awayteamId": "1610612738.0",
    "homeScore": 110.0,
    "awayScore": 100.0,
}
GOOD_STATS = {
    "gameId": "0022100001",
    "teamId": "1610612737",
    "opponentTeamId": "1610612738",
    "home": "1",
    "teamScore": 110.0,
    "assists": 20.0,
    "fieldGoalsAttempted": 80.0,
    "fieldGoalsMade": 40.0,
    "fieldGoalsPercentage": 0.5,
    "threePointersAttempted": 30.0,
    "threePointersMade": 10.0,
    "threePointersPercentage": 0.333,
    "freeThrowsAttempted": 20.0,
    "freeThrowsMade": 15.0,
    "freeThrowsPercentage": 0.75,
    "reboundsOffensive": 10.0,
    "reboundsTotal": 40.0,
    "turnovers": 12.0,
}
GOOD_PLAYER = {
    "gameId": "0022100001",
    "personId": "201",
    "playerteamId": "1610612737",
    "opponentteamId": "1610612738",
    "playerteamName": "Hawks",
    "home": "1",
    "numMinutes": "30:30",
    "startingPosition": "G",
    "points": 20.0,
    "assists": 5.0,
    "reboundsTotal": 6.0,
    "steals": 1.0,
    "blocks": 0.0,
    "turnovers": 2.0,
    "fieldGoalsAttempted": 15.0,
    "fieldGoalsMade": 8.0,
    "threePointersAttempted": 5.0,
    "threePointersMade": 2.0,
    "freeThrowsAttempted": 4.0,
    "freeThrowsMade": 2.0,
    "plusMinusPoints": 3.0,
}
NAN = float("nan")

# One change to the good game for each rule.
BAD_GAMES = {
    "not a regular season id": {"gameId": "12100001"},
    "missing score": {"awayScore": NAN},
    "blank date": {"gameDateTimeEst": NAN},
    "bad date": {"gameDateTimeEst": "not a date"},
    "missing team": {"awayteamId": NAN},
}
# One change to the good team game for each rule.
BAD_TEAM_GAMES = {
    "not a regular season id": {"gameId": "0012100001"},
    "missing team id": {"teamId": NAN},
    "missing opponent id": {"opponentTeamId": NAN},
    "missing score": {"teamScore": NAN},
}
# One change to the good player game for each rule.
BAD_PLAYER_GAMES = {
    "not a regular season id": {"gameId": "0012100001"},
    "missing player id": {"personId": NAN},
    "missing team id and a team name not in the game": {"playerteamId": NAN, "playerteamName": "Lakers"},
}


def raw_games(*rows: dict) -> pd.DataFrame:
    """Return rows as the raw games table: the columns of the config, with the types that the CSV reader gives."""
    return pd.DataFrame(rows).astype(SCHEMA.raw_games)


def raw_stats(*rows: dict) -> pd.DataFrame:
    return pd.DataFrame(rows).astype(SCHEMA.raw_team_statistics)


def raw_players(*rows: dict) -> pd.DataFrame:
    return pd.DataFrame(rows).astype(SCHEMA.raw_player_statistics)


def prepared_games() -> pd.DataFrame:
    return prepare_games(raw_games(GOOD_GAME), SCHEMA)


@pytest.mark.parametrize("changes", BAD_GAMES.values(), ids=BAD_GAMES.keys())
def test_prepare_games_drops_a_row_that_breaks_a_rule(changes: dict) -> None:
    raw = raw_games(GOOD_GAME, {**GOOD_GAME, **changes})

    games = prepare_games(raw, SCHEMA)

    assert games["game_id"].tolist() == ["0022100001"]


def test_prepare_games_keeps_the_first_of_two_games_with_the_same_id() -> None:
    raw = raw_games(GOOD_GAME, {**GOOD_GAME, "homeScore": 90.0})

    games = prepare_games(raw, SCHEMA)

    assert games["home_score"].tolist() == [110]


def test_prepare_games_returns_the_schema_columns_and_values() -> None:
    games = prepared_games()

    assert games.dtypes.astype(str).to_dict() == SCHEMA.games
    row = games.iloc[0]
    assert row["game_date"] == pd.Timestamp("2021-10-20")
    assert row["season_start"] == 2021
    assert row["game_id"] == "0022100001"
    assert (row["home_team_id"], row["away_team_id"]) == ("1610612737", "1610612738")


def test_prepare_games_sets_the_date_to_midnight_and_the_season_from_the_game_id() -> None:
    raw = raw_games({**GOOD_GAME, "gameId": "29900001", "gameDateTimeEst": "1999-12-01 23:30:00"})

    games = prepare_games(raw, SCHEMA)

    assert games["game_date"].tolist() == [pd.Timestamp("1999-12-01")]
    assert games["season_start"].tolist() == [1999]


def test_prepare_team_games_keeps_a_good_row_with_the_schema_columns() -> None:
    team_games = prepare_team_games(raw_stats(GOOD_STATS), SCHEMA)

    assert team_games.dtypes.astype(str).to_dict() == SCHEMA.team_games
    assert team_games.iloc[0]["team_id"] == "1610612737"


@pytest.mark.parametrize("changes", BAD_TEAM_GAMES.values(), ids=BAD_TEAM_GAMES.keys())
def test_prepare_team_games_drops_a_row_that_breaks_a_rule(changes: dict) -> None:
    raw = raw_stats({**GOOD_STATS, **changes})

    assert prepare_team_games(raw, SCHEMA).empty


def test_prepare_team_games_keeps_the_first_of_two_rows_for_the_same_team() -> None:
    raw = raw_stats(GOOD_STATS, {**GOOD_STATS, "assists": 99.0})

    team_games = prepare_team_games(raw, SCHEMA)

    assert team_games["assists"].tolist() == [20.0]


def test_build_features_returns_the_schema_columns() -> None:
    away_stats = {**GOOD_STATS, "teamId": "1610612738", "opponentTeamId": "1610612737", "home": "0", "teamScore": 100.0}
    games = prepared_games()
    team_games = prepare_team_games(raw_stats(GOOD_STATS, away_stats), SCHEMA)

    features = build_features(games, team_games, SCHEMA)

    assert features.dtypes.astype(str).to_dict() == SCHEMA.features


def test_the_schema_has_the_45_model_columns_in_the_poc_order() -> None:
    metrics = (
        "win",
        "points_for",
        "points_against",
        "margin",
        "assists",
        "rebounds",
        "turnovers",
        "fg_percentage",
        "three_percentage",
        "ft_percentage",
        "effective_fg_percentage",
        "offensive_rating",
        "defensive_rating",
    )
    context = [
        "home_games_played",
        "away_games_played",
        "home_rest_days",
        "away_rest_days",
        "home_back_to_back",
        "away_back_to_back",
    ]
    expected = [f"diff_{window}_{metric}" for window in ("last5", "last10", "season") for metric in metrics] + context

    assert len(SCHEMA.feature_columns) == 45
    assert SCHEMA.feature_columns == expected


def prepared_player_games(*rows: dict) -> pd.DataFrame:
    return prepare_player_games(raw_players(*rows), prepared_games(), SCHEMA)


@pytest.mark.parametrize("changes", BAD_PLAYER_GAMES.values(), ids=BAD_PLAYER_GAMES.keys())
def test_prepare_player_games_drops_a_row_that_breaks_a_rule(changes: dict) -> None:
    assert prepared_player_games({**GOOD_PLAYER, **changes}).empty


def test_prepare_player_games_keeps_a_good_row_with_the_schema_columns() -> None:
    player_games = prepared_player_games(GOOD_PLAYER)

    assert player_games.dtypes.astype(str).to_dict() == SCHEMA.player_games
    row = player_games.iloc[0]
    assert (row["player_id"], row["team_id"], row["minutes"]) == ("201", "1610612737", 30.5)


def test_prepare_player_games_keeps_the_first_of_two_rows_for_the_same_player() -> None:
    player_games = prepared_player_games(GOOD_PLAYER, {**GOOD_PLAYER, "points": 99.0})

    assert player_games["points"].tolist() == [20.0]


def test_prepare_player_games_reads_the_minutes() -> None:
    minutes = ["0", NAN, "0:30", "12.25"]
    rows = [{**GOOD_PLAYER, "personId": str(index), "numMinutes": value} for index, value in enumerate(minutes)]

    player_games = prepared_player_games(*rows)

    assert player_games["minutes"].iloc[[0, 2, 3]].tolist() == [0.0, 0.5, 12.25]
    assert player_games["minutes"].isna().tolist() == [False, True, False, False]


def test_prepare_player_games_fills_missing_team_ids_from_the_team_name() -> None:
    no_ids = {"playerteamId": NAN, "opponentteamId": NAN}
    rows = [
        {**GOOD_PLAYER, **no_ids, "personId": "1"},
        {**GOOD_PLAYER, **no_ids, "personId": "2", "playerteamName": "Celtics"},
    ]

    player_games = prepared_player_games(*rows)

    teams = player_games[["player_id", "team_id", "opponent_team_id"]].to_numpy().tolist()
    assert teams == [["1", "1610612737", "1610612738"], ["2", "1610612738", "1610612737"]]


def test_prepare_player_games_keeps_a_given_team_id_over_the_team_name() -> None:
    player_games = prepared_player_games({**GOOD_PLAYER, "playerteamName": "Celtics"})

    assert player_games["team_id"].tolist() == ["1610612737"]


def test_parse_minutes_reads_mm_ss_and_decimal_minutes() -> None:
    assert parse_minutes("12:30") == 12.5
    assert parse_minutes("12.25") == 12.25


def player_game_rows(game_count: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return the games and the player games of one player. The games are 2 days apart."""
    games = pd.concat(
        [
            prepared_games().assign(
                game_id=f"002210{index:04d}",
                game_date=pd.Timestamp("2021-10-20") + pd.Timedelta(days=2 * index),
            )
            for index in range(game_count)
        ],
        ignore_index=True,
    )
    player_games = prepare_player_games(
        raw_players(*[{**GOOD_PLAYER, "gameId": game_id} for game_id in games["game_id"]]),
        games,
        SCHEMA,
    )
    return games, player_games


def test_build_player_features_needs_5_earlier_games_and_uses_only_earlier_games() -> None:
    games, player_games = player_game_rows(7)
    player_games["points"] = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0]

    features = build_player_features(player_games, games, SCHEMA)

    assert features["history_count"].tolist() == [5, 6]
    assert features["rest_days"].tolist() == [2, 2]
    assert features["points_last5"].tolist() == [3.0, 4.0]
    assert features["points_last10"].tolist() == [3.0, 3.5]
    assert features["points"].tolist() == [6.0, 7.0]
    assert features["minutes"].tolist() == [30.5, 30.5]
    assert features["minutes_last5"].tolist() == [30.5, 30.5]
    assert list(features.columns) == [*PLAYER_KEYS, *SCHEMA.player_feature_columns, *SCHEMA.player_targets]
    assert len(SCHEMA.player_feature_columns) == 19


def test_build_player_features_skips_a_game_that_the_player_did_not_play() -> None:
    games, player_games = player_game_rows(6)
    player_games.loc[5, "minutes"] = 0.0

    assert build_player_features(player_games, games, SCHEMA).empty


def test_build_player_features_ignores_a_game_on_the_same_day() -> None:
    games, player_games = player_game_rows(7)
    games.loc[5, "game_date"] = games.loc[4, "game_date"]

    features = build_player_features(player_games, games, SCHEMA)

    assert features["history_count"].tolist() == [6]


def two_team_games(*dates: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return one game of the same 2 teams on each date, with the team statistics of both sides."""
    games = pd.concat(
        [
            prepared_games().assign(game_id=f"002210{index:04d}", game_date=pd.Timestamp(date))
            for index, date in enumerate(dates)
        ],
        ignore_index=True,
    )
    away = {"teamId": "1610612738", "opponentTeamId": "1610612737", "home": "0", "teamScore": 100.0}
    stats = [{**GOOD_STATS, **side, "gameId": game_id} for game_id in games["game_id"] for side in ({}, away)]
    return games, prepare_team_games(raw_stats(*stats), SCHEMA)


def test_build_features_leaves_out_a_game_without_the_statistics_of_both_teams() -> None:
    games, team_games = two_team_games("2021-10-20", "2021-10-22")
    team_games = team_games.iloc[[0, 1, 2]]

    features = build_features(games, team_games, SCHEMA)

    assert features["game_id"].tolist() == ["0022100000"]
    assert features["home_win"].tolist() == [1]


def test_build_features_ignores_a_result_on_the_same_day() -> None:
    games, team_games = two_team_games("2021-10-20", "2021-10-20", "2021-10-21")

    features = build_features(games, team_games, SCHEMA)

    assert features["home_games_played"].tolist() == [0, 0, 2]
    assert features["home_rest_days"].isna().tolist() == [True, True, False]


def test_build_features_counts_rest_days_and_back_to_back_from_earlier_days_only() -> None:
    games, team_games = two_team_games("2021-10-20", "2021-10-21", "2021-10-26")

    features = build_features(games, team_games, SCHEMA)

    assert features["home_rest_days"].isna().tolist() == [True, False, False]
    assert features["home_rest_days"].tolist()[1:] == [1, 5]
    assert features["home_back_to_back"].tolist()[1:] == [1, 0]
    assert features["home_games_played"].tolist() == [0, 1, 2]


def league(*games: tuple[str, str, str, int, int]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return the prepared games and team games. A game is (date, home team, away team, home score, away score).

    The season is 2021 for a date before 2022-08-01, and 2022 after it.
    """
    raw_game_rows, raw_stat_rows = [], []
    for index, (date, home, away, home_score, away_score) in enumerate(games):
        season = 2021 if date < "2022-08-01" else 2022
        game_id = f"002{season % 100}{index:05d}"
        raw_game_rows.append(
            {
                **GOOD_GAME,
                "gameId": game_id,
                "gameDateTimeEst": f"{date} 19:00:00",
                "hometeamId": home,
                "awayteamId": away,
                "homeScore": float(home_score),
                "awayScore": float(away_score),
            },
        )
        raw_stat_rows.append(
            {**GOOD_STATS, "gameId": game_id, "teamId": home, "opponentTeamId": away, "teamScore": home_score}
        )
        raw_stat_rows.append(
            {
                **GOOD_STATS,
                "gameId": game_id,
                "teamId": away,
                "opponentTeamId": home,
                "home": "0",
                "teamScore": away_score,
            },
        )
    prepared_games = prepare_games(raw_games(*raw_game_rows), SCHEMA)
    return prepared_games, prepare_team_games(raw_stats(*raw_stat_rows), SCHEMA)


def test_opponent_adjusted_margin_adds_the_margins_of_the_earlier_opponents() -> None:
    games, team_games = league(
        ("2021-10-20", "1", "2", 110, 100),
        ("2021-10-21", "3", "2", 100, 90),
        ("2021-10-22", "1", "3", 100, 98),
    )

    features = build_features(games, team_games, SCHEMA).set_index("game_id")

    # Team 1: margin 10, its opponent 2 has margin (-10 - 10) / 2 = -10, so 0. Team 3: margin 10, opponent 2: 0.
    last = features.iloc[2]
    assert pd.isna(features.iloc[0]["diff_opponent_adjusted_margin"])
    assert last["diff_opponent_adjusted_margin"] == pytest.approx(0)
    assert pd.isna(features.iloc[1]["diff_opponent_adjusted_margin"])


def test_opponent_adjusted_margin_never_reads_the_same_day() -> None:
    day_one = [("2021-10-20", "1", "3", 110, 100), ("2021-10-20", "2", "4", 100, 90)]
    # Team 3, an earlier opponent of team 1, plays team 4 on the day of the game of team 1.
    day_two = ("2021-10-21", "1", "2", 100, 90)
    other_game = ("2021-10-21", "3", "4", 100, 95)
    changed_game = ("2021-10-21", "3", "4", 100, 40)
    day_three = ("2021-10-22", "1", "4", 100, 90)

    base = build_features(*league(*day_one, day_two, other_game, day_three), SCHEMA)
    changed = build_features(*league(*day_one, day_two, changed_game, day_three), SCHEMA)

    column = "diff_opponent_adjusted_margin"
    assert base.iloc[2][column] == changed.iloc[2][column]
    assert pd.notna(base.iloc[2][column])
    # A later day reads the result of the game of team 3.
    assert base.iloc[4][column] != changed.iloc[4][column]


def test_previous_season_strength_is_constant_in_the_season_and_missing_in_the_first_one() -> None:
    games, team_games = league(
        ("2021-10-20", "1", "2", 110, 100),
        ("2021-10-22", "2", "1", 100, 90),
        ("2021-10-24", "1", "2", 100, 99),
        ("2022-10-20", "1", "2", 100, 110),
        ("2022-10-22", "1", "2", 120, 100),
        ("2022-10-24", "2", "1", 100, 99),
    )

    features = build_features(games, team_games, SCHEMA)

    first_season, second_season = features.iloc[:3], features.iloc[3:]
    assert first_season["diff_previous_win"].isna().all()
    assert first_season["diff_previous_margin"].isna().all()
    # Team 1 won 2 of 3 games with the margins 10, -10 and 1. Team 2 won 1 of 3 with the margins -10, 10 and -1.
    assert second_season["diff_previous_win"].iloc[0] == pytest.approx(2 / 3 - 1 / 3)
    assert second_season["diff_previous_margin"].iloc[0] == pytest.approx(1 / 3 - -1 / 3)
    # The sign flips when team 2 is at home.
    assert second_season["diff_previous_win"].iloc[2] == pytest.approx(-(2 / 3 - 1 / 3))
    assert second_season["diff_previous_margin"].iloc[1] == second_season["diff_previous_margin"].iloc[0]


def test_previous_season_strength_never_reads_the_results_of_the_season() -> None:
    first = [("2021-10-20", "1", "2", 110, 100), ("2021-10-22", "2", "1", 100, 90)]
    second = [("2022-10-20", "1", "2", 100, 110), ("2022-10-22", "1", "2", 120, 100)]
    changed = [("2022-10-20", "1", "2", 100, 10), ("2022-10-22", "1", "2", 10, 100)]

    base = build_features(*league(*first, *second), SCHEMA)
    other = build_features(*league(*first, *changed), SCHEMA)

    columns = ["diff_previous_win", "diff_previous_margin"]
    pd.testing.assert_frame_equal(base[columns], other[columns])


def test_the_plan_difference_is_the_weighted_last_10_production_of_the_home_players_minus_the_away_players() -> None:
    features = pd.DataFrame({"game_id": ["1", "2"], "home_team_id": ["H", "H"], "away_team_id": ["A", "A"]})
    players = pd.DataFrame(
        {
            "game_id": ["1", "1", "1", "2"],
            "team_id": ["H", "H", "A", "H"],
            "points_last10": [10.0, 20.0, 15.0, 10.0],
            "assists_last10": [2.0, 0.0, 4.0, 2.0],
            "minutes_last10": [30.0, 25.0, 20.0, 30.0],
        }
    )

    result = add_plan_differences(features, players, {"points": 1.0, "assists": 1.5})

    # Home: (10 + 3) + 20 = 33. Away: 15 + 6 = 21. Game 2 has no away players, so it has no plan difference.
    assert result["diff_plan"].iloc[0] == pytest.approx(12.0)
    assert pd.isna(result["diff_plan"].iloc[1])
