"""Judge a trade for both teams, and find the trades that both teams can accept. The rules are in docs/TRADES.md."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from time import perf_counter

from ai.decision.plan_score_service import production_weight
from ai.decision.plan_service import PlanService
from ai.decision.planning import PlanRequest, PlanResult
from ai.decision.request_cache import RequestCache
from ai.decision.trade import (
    MIN_GAIN,
    FoundTrade,
    Swap,
    TradeResult,
    TradeSearch,
    TradeSide,
    all_swaps,
    best_swaps,
    trade_verdict,
)
from ai.prediction.game_players_service import GamePlayersService
from ai.prediction.horizon_chance_service import HorizonChanceService
from ai.prediction.prediction import GamePlayers
from ai.prediction.win_chance_service import margin_win_chance
from ai.training.model_repository import ModelRepository
from ai.training.training import ModelVersion
from errors import InvalidDataError

# The planner judges the 5 best swaps of the quick screen.
CHECKED_SWAPS = 5
# The number of plans that we ask for at the same time.
WORKERS = 4
RESTED_DAYS = 2


@dataclass(frozen=True)
class TradeTeams:
    """The players of the 2 teams, their plans with no trade, and their predicted margins in the games left."""

    model: ModelVersion
    ours: GamePlayers
    theirs: GamePlayers
    our_plan: PlanResult
    their_plan: PlanResult
    margins: dict[str, tuple[float, ...]]


def rested(team: GamePlayers) -> GamePlayers:
    """Return the players with at least 2 days since their last game: a trade is for the season, not for tonight."""
    players = [
        player
        if player.days_since_last_game is None
        else replace(player, days_since_last_game=max(player.days_since_last_game, RESTED_DAYS))
        for player in team.players
    ]
    return replace(team, players=players)


def without(team: GamePlayers, player_ids: tuple[str, ...]) -> GamePlayers:
    return replace(team, players=[player for player in team.players if player.player_id not in player_ids])


def swapped(team: GamePlayers, send: tuple[str, ...], other: GamePlayers, receive: tuple[str, ...]) -> GamePlayers:
    """Return the players of a team after it sends some and receives others."""
    received = [player for player in other.players if player.player_id in receive]
    return replace(team, players=without(team, send).players + received)


def plan_production(result: PlanResult) -> float | None:
    """Return the production of a plan, or None without a plan."""
    if result.plan is None:
        return None
    values = {player.player_id: player.value_per_minute for player in result.players}
    return sum(values[item.player_id] * item.minutes for item in result.plan.minutes)


def wins_gained(model: ModelVersion, margins: tuple[float, ...], change: float) -> float:
    """Return the expected wins that a change of the margin adds over these games.

    The search ranks the trades by the product of 2 of these gains, so they keep 4 decimals. With 2 decimals, a small
    gain near the end of the season became 0, and all such trades had the same product.
    """
    return round(
        sum(margin_win_chance(model, margin + change) - margin_win_chance(model, margin) for margin in margins), 4
    )


class TradeService:
    def __init__(
        self,
        plan_service: PlanService,
        game_players_service: GamePlayersService,
        horizon_chance_service: HorizonChanceService,
        model_repository: ModelRepository,
        cache: RequestCache[TradeTeams],
        searches: RequestCache[TradeSearch],
    ) -> None:
        self._plans = plan_service
        self._game_players = game_players_service
        self._chances = horizon_chance_service
        self._models = model_repository
        self._teams = cache
        self._searches = searches

    def players(self, team_id: str, game_id: str, roster_team_id: str) -> GamePlayers:
        """Return the players of any team on the day of our game, rested."""
        model = self._models.active_model("player_performance")
        team = rested(self._game_players.trade_players(model, roster_team_id, team_id, game_id))
        if not team.players:
            raise InvalidDataError(f"Team {roster_team_id} has no players on this day.")
        return team

    def trade(self, team_id: str, game_id: str, partner_id: str, send: list[str], receive: list[str]) -> TradeResult:
        """Judge a trade for both teams."""
        if not send and not receive:
            raise InvalidDataError("Choose at least 1 player to send or to receive.")
        teams = self._read_teams(team_id, game_id, partner_id)
        for player_ids, roster, team in ((send, teams.ours, "your team"), (receive, teams.theirs, "the other team")):
            unknown = sorted(set(player_ids) - {player.player_id for player in roster.players})
            if unknown:
                raise InvalidDataError(f"Players not in {team}: {', '.join(unknown)}.")
        our_after = self._plan(swapped(teams.ours, tuple(send), teams.theirs, tuple(receive)))
        their_after = self._plan(swapped(teams.theirs, tuple(receive), teams.ours, tuple(send)))
        return self._result(teams, tuple(send), tuple(receive), our_after, their_after)

    def find(
        self, team_id: str, game_id: str, partner_id: str, untouchable: list[str], wanted: list[str]
    ) -> TradeSearch:
        """Search the swaps of 1 or 2 players of each team, and return the ones that help both teams.

        A quick sum screens every swap. The planner then judges the best ones. The order is the Nash bargaining
        solution: the largest product of the 2 gains in expected wins, where no trade is a gain of 0.
        """
        # A new model version gives new numbers, so the versions are a part of the key of the cache.
        versions = tuple(sorted((model.name, model.version) for model in self._models.active_models()))
        key = (team_id, game_id, partner_id, versions, tuple(sorted(untouchable)), tuple(sorted(wanted)))
        return self._searches.get(key, lambda: self._search(team_id, game_id, partner_id, untouchable, wanted))

    def _search(
        self, team_id: str, game_id: str, partner_id: str, untouchable: list[str], wanted: list[str]
    ) -> TradeSearch:
        started = perf_counter()
        teams = self._read_teams(team_id, game_id, partner_id)
        swaps = list(all_swaps(tuple(teams.ours.players), tuple(teams.theirs.players), set(untouchable), set(wanted)))
        promising = [swap for swap in swaps if swap.our_gain > 0 and swap.their_gain > 0]
        checked = best_swaps(promising, CHECKED_SWAPS)
        with ThreadPoolExecutor(WORKERS) as pool:
            results = list(pool.map(lambda swap: self._judge_swap(teams, swap), checked))
        trades = [
            FoundTrade(swap.send, swap.receive, result)
            for swap, result in zip(checked, results, strict=True)
            if result and result.verdict == "both_gain"
        ]
        trades.sort(
            key=lambda trade: (trade.result.ours.wins_change or 0) * (trade.result.theirs.wins_change or 0),
            reverse=True,
        )
        return TradeSearch(tuple(trades), len(swaps), len(promising), len(checked), MIN_GAIN, perf_counter() - started)

    def _read_teams(self, team_id: str, game_id: str, partner_id: str) -> TradeTeams:
        if partner_id == team_id:
            raise InvalidDataError("Choose another team for the trade.")
        model = self._models.active_model("game_result")
        player_version = self._models.active_model("player_performance").version
        key = (team_id, game_id, partner_id, model.version, player_version)
        return self._teams.get(key, lambda: self._load_teams(model, team_id, game_id, partner_id))

    def _load_teams(self, model: ModelVersion, team_id: str, game_id: str, partner_id: str) -> TradeTeams:
        ours = self.players(team_id, game_id, team_id)
        # A player who just changed team can still be on the injury report of the old one.
        our_ids = tuple(player.player_id for player in ours.players)
        theirs = without(self.players(team_id, game_id, partner_id), our_ids)
        with ThreadPoolExecutor(WORKERS) as pool:
            margins = pool.submit(self._chances.margins_to_the_end, model, (team_id, partner_id), ours.date)
            our_plan, their_plan = pool.map(self._plan, (ours, theirs))
            return TradeTeams(model, ours, theirs, our_plan, their_plan, margins.result())

    def _plan(self, team: GamePlayers) -> PlanResult:
        return self._plans.plan_with(team, PlanRequest(), average_game=True)

    def _judge_swap(self, teams: TradeTeams, swap: Swap) -> TradeResult | None:
        """Judge a swap of the finder, or return None as soon as 1 team does not gain, to save plans."""
        our_after = self._plan(swapped(teams.ours, swap.send, teams.theirs, swap.receive))
        if not self._gains(teams, teams.our_plan, our_after):
            return None
        their_after = self._plan(swapped(teams.theirs, swap.receive, teams.ours, swap.send))
        if not self._gains(teams, teams.their_plan, their_after):
            return None
        return self._result(teams, swap.send, swap.receive, our_after, their_after)

    def _gains(self, teams: TradeTeams, before: PlanResult, after: PlanResult) -> bool:
        """Return whether the plan after the trade beats the plan of today by the smallest gain that counts."""
        now, then = plan_production(before), plan_production(after)
        return now is not None and then is not None and production_weight(teams.model) * (then - now) >= MIN_GAIN

    def _result(
        self,
        teams: TradeTeams,
        send: tuple[str, ...],
        receive: tuple[str, ...],
        our_after: PlanResult,
        their_after: PlanResult,
    ) -> TradeResult:
        ours = self._side(teams, teams.ours, teams.our_plan, our_after, send)
        theirs = self._side(teams, teams.theirs, teams.their_plan, their_after, receive)
        return TradeResult(trade_verdict(ours.margin_change, theirs.margin_change), MIN_GAIN, ours, theirs)

    def _side(
        self, teams: TradeTeams, team: GamePlayers, before: PlanResult, after: PlanResult, send: tuple[str, ...]
    ) -> TradeSide:
        margins = teams.margins[team.team_id]
        wins = sum(margin_win_chance(teams.model, margin) for margin in margins)
        now, then = plan_production(before), plan_production(after)
        if now is None or then is None or before.plan is None or after.plan is None:
            return TradeSide(team.team_id, None, len(margins), round(wins, 1), None, False, before, after, None)
        # The team can leave the players on the bench without a trade, so a trade must beat that too.
        benched = plan_production(self._plan(without(team, send))) if send else None
        alone = now if benched is None else max(now, benched)
        change = production_weight(teams.model) * (then - alone)
        return TradeSide(
            team_id=team.team_id,
            margin_change=round(change, 2),
            games_left=len(margins),
            wins_left=round(wins, 1),
            wins_change=wins_gained(teams.model, margins, change),
            bench_instead=alone > now,
            before=before,
            after=after,
            value_change=round(after.plan.objective - before.plan.objective, 2),
        )
