"""Which night should each key player rest? The cost of each night, and the best nights together."""

from dataclasses import dataclass, replace
from itertools import combinations

from ai.decision.effort_plans import later_players
from ai.decision.next_games_service import following_games
from ai.decision.plan_score_service import PlanChange, plan_change, plan_win_chance
from ai.decision.plan_service import PlanService
from ai.decision.planning import Lock, PlanRequest, joining_players
from ai.decision.request_cache import RequestCache
from ai.decision.rest_nights import (
    KEY_PLAYERS,
    MOST_ON_A_NIGHT,
    NOBODY,
    RestChoice,
    RestGame,
    Resting,
    RestPlan,
    RestPlayer,
    RestRequest,
    allowed_nights,
    rest_choice,
)
from ai.parallel import in_parallel
from ai.prediction.game_players_service import GamePlayersService
from ai.prediction.horizon_chance_service import HorizonChanceService
from ai.prediction.lineup_service import LineupService
from ai.prediction.prediction import GamePlayer, GamePlayers
from ai.training.model_repository import ModelRepository
from config import DataViewSettings
from data.season import SeasonGame
from data.season_service import SeasonService
from errors import InvalidDataError


@dataclass(frozen=True)
class Night:
    """The players as they come to a game, and the locks of the coach on it."""

    players: GamePlayers
    locks: dict[str, Lock]

    @property
    def key(self) -> tuple:
        """2 games with the same tired players and the same locks are the same planning problem."""
        tired = tuple(player.player_id for player in self.players.players if player.days_since_last_game == 1)
        return tired, tuple(sorted(self.locks.items()))


@dataclass(frozen=True)
class RestTable:
    """The win chance of each game for each group of resting players, or None when there is no plan."""

    games: list[SeasonGame]
    back_to_back: list[bool]
    key_players: list[GamePlayer]
    chances: list[dict[Resting, float | None]]


def key_players(players: list[GamePlayer], locks: dict[str, Lock]) -> list[GamePlayer]:
    """Return the available players with the most predicted minutes, without the ones who are out tonight."""
    listed = [
        player
        for player in players
        if player.availability and player.value_per_minute is not None and locks.get(player.player_id) != "out"
    ]
    return sorted(listed, key=lambda player: -(player.predicted_minutes or 0.0))[:KEY_PLAYERS]


def named_choices(
    scored: list[tuple[tuple[int, ...], RestChoice]], resting: tuple[str, ...], table: RestTable
) -> tuple[RestChoice, ...]:
    """Return the best nights, the second game of the first back-to-back for everybody, and the worst nights."""
    if not scored:
        return ()
    by_nights = dict(scored)
    habit = by_nights.get((table.back_to_back.index(True),) * len(resting)) if any(table.back_to_back) else None
    named = {"best": scored[0][1], "back_to_back": habit, "worst": scored[-1][1]}
    return tuple(replace(choice, name=name) for name, choice in named.items() if choice)


class RestService:
    def __init__(
        self,
        data_view_settings: DataViewSettings,
        season_service: SeasonService,
        horizon_chance_service: HorizonChanceService,
        game_players_service: GamePlayersService,
        plan_service: PlanService,
        lineup_service: LineupService,
        model_repository: ModelRepository,
        plan_cache: RequestCache[PlanChange | None],
        margin_cache: RequestCache[tuple[float, ...]],
    ) -> None:
        self._view = data_view_settings
        self._season = season_service
        self._chances = horizon_chance_service
        self._game_players = game_players_service
        self._plans = plan_service
        self._lineups = lineup_service
        self._models = model_repository
        self._plan_cache = plan_cache
        self._margin_cache = margin_cache

    def rest(self, team_id: str, game_id: str, request: RestRequest) -> RestPlan:
        """Return the cost of each night and the best nights. Only what is known before the first game counts."""
        resting = tuple(dict.fromkeys(request.resting))
        table = self.table(team_id, game_id, request)
        games, chances = table.games, table.chances
        if request.target > len(games):
            raise InvalidDataError(f"The goal is {request.target} wins, but the plan holds {len(games)} games.")
        game_ids = [game.game_id for game in games]
        nobody = rest_choice("nobody", (), (), chances, game_ids, request.target)
        if nobody is None:
            raise InvalidDataError("1 of these games has too few players who can play, even when nobody rests.")
        scored = self.choices(table, resting, request.target) if resting else []
        return RestPlan(
            games=tuple(
                RestGame(game.game_id, game.date, game.opponent_id, game.home, tired, chance)
                for game, tired, chance in zip(games, table.back_to_back, nobody.win_chances, strict=True)
            ),
            players=tuple(self._player(player, chances) for player in table.key_players),
            target=request.target,
            most_on_a_night=MOST_ON_A_NIGHT,
            nobody=nobody,
            choices=named_choices(scored, resting, table),
            compared=len(scored),
        )

    def table(self, team_id: str, game_id: str, request: RestRequest) -> RestTable:
        """Plan each game with everybody, without each key player and without each pair of the resting players."""
        games, back_to_back = following_games(
            self._season.team_season(team_id).games, team_id, game_id, request.games, self._view.last_season
        )
        listed = self._game_players.players(team_id, game_id, joining_players(request.locks))
        stars = key_players(listed.players, request.locks)
        ids = [player.player_id for player in stars]
        if not set(request.resting) <= set(ids):
            raise InvalidDataError("Only the key players of the table can get a night off.")
        nights = [Night(listed, request.locks)]
        nights += [Night(later_players(listed, back_to_back=tired), {}) for tired in back_to_back[1:]]
        groups = [NOBODY, *(frozenset([player]) for player in ids)]
        groups += [frozenset(pair) for pair in combinations(dict.fromkeys(request.resting), MOST_ON_A_NIGHT)]

        # Games with the same tired players are the same problem, so the app plans it once.
        problems = {(night.key, group): (night, group) for night in nights for group in groups}
        # A new model version gives new numbers, so the versions are a part of the key of the cache.
        coefficients = tuple(sorted(self._lineups.coefficients(team_id, game_id).items()))
        joined = tuple(player.player_id for player in listed.players if player.joined)
        version = (team_id, game_id, tuple(sorted(listed.model_versions.items())), coefficients, joined)
        solved = in_parallel(lambda item: self._plan_change(*item, request, version), problems.values())
        changes = dict(zip(problems, solved, strict=True))
        model = self._models.active_model("game_result")
        game_ids = [game.game_id for game in games]
        margins = self._margin_cache.get(
            (model.version, team_id, *game_ids), lambda: self._chances.horizon_margins(model, team_id, game_ids)
        )
        chances = [
            {
                group: None
                if (change := changes[(night.key, group)]) is None
                else plan_win_chance(model, margin, change)
                for group in groups
            }
            for night, margin in zip(nights, margins, strict=True)
        ]
        return RestTable(games, back_to_back, stars, chances)

    def choices(
        self, table: RestTable, resting: tuple[str, ...], target: int
    ) -> list[tuple[tuple[int, ...], RestChoice]]:
        """Score every allowed choice of nights, from the best to the worst."""
        game_ids = [game.game_id for game in table.games]
        scored = [
            (nights, choice)
            for nights in allowed_nights(len(resting), len(game_ids))
            if (choice := rest_choice("", resting, nights, table.chances, game_ids, target))
        ]
        return sorted(scored, key=lambda item: (-item[1].target_probability, -item[1].expected_wins, item[0]))

    def _plan_change(self, night: Night, group: Resting, request: RestRequest, version: tuple) -> PlanChange | None:
        """Return what the best plan without the group adds to the usual rotation, from the cache when it is known."""
        # A player who must start in this game cannot rest in it.
        if any(night.locks.get(player) == "starter" for player in group):
            return None
        out: dict[str, Lock] = dict.fromkeys(group, "out")
        plan_request = PlanRequest({**night.locks, **out}, request.profile, request.max_rotation)
        key = (version, night.key, tuple(sorted(group)), str(request.profile), request.max_rotation)
        return self._plan_cache.get(
            key, lambda: plan_change(night.players, self._plans.plan_with(night.players, plan_request))
        )

    def _player(self, player: GamePlayer, chances: list[dict[Resting, float | None]]) -> RestPlayer:
        alone = frozenset([player.player_id])
        costs = []
        for by_resting in chances:
            everybody, without = by_resting[NOBODY], by_resting[alone]
            costs.append(None if everybody is None or without is None else everybody - without)
        known = [(cost, game) for game, cost in enumerate(costs) if cost is not None]
        return RestPlayer(
            player_id=player.player_id,
            name=player.name,
            predicted_minutes=player.predicted_minutes or 0.0,
            costs=tuple(costs),
            cheapest=min(known)[1] if known else None,
        )
