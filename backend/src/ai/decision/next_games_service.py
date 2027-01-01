"""The plan of the next games: how hard to play each one, to win at least a number of them."""

from math import ceil

from ai.decision.effort_plans import EffortPlan, plan_efforts
from ai.decision.effort_states import (
    Choice,
    allowed_plans,
    effort_budget,
    effort_states,
    forward_pass,
    most_effort,
    state_name,
)
from ai.decision.next_games import (
    HorizonGame,
    HorizonPlan,
    HorizonPlayer,
    HorizonRequest,
    HorizonStrategy,
    NextGamesSettings,
    PolicyStep,
    StrategyGame,
)
from ai.decision.plan_score_service import plan_win_chance
from ai.decision.plan_service import PlanService
from ai.decision.planning import MinutesSettings, joining_players
from ai.decisions_client import DecisionsClient
from ai.prediction.expected_wins import exact_distribution
from ai.prediction.game_players_service import GamePlayersService
from ai.prediction.horizon_chance_service import HorizonChanceService
from ai.prediction.prediction import GamePlayer
from ai.prediction.win_chance_service import margin_win_chance
from ai.training.model_repository import ModelRepository
from config import DataViewSettings
from data.season import SeasonGame
from data.season_service import SeasonService
from errors import GameNotFoundError, InvalidDataError

# The predicted minutes of a resting player who is worth showing.
RESTING_MINUTES = 20


def resting_players(players: list[GamePlayer], sitting: list[str]) -> tuple[str, ...]:
    """Return the players who sit out for load management and have many predicted minutes."""
    return tuple(
        player.player_id
        for player in players
        if player.player_id in sitting and player.availability and (player.predicted_minutes or 0) >= RESTING_MINUTES
    )


def load_managed_players(players: list[GamePlayer], age: int, fewest: int) -> list[str]:
    """Return the players of this age or more who sit out the second game of a back-to-back, the oldest first.

    The youngest of them play when fewer than fewest players are left, so the team can fill the game.
    """
    available = [player for player in players if player.availability]
    veterans = sorted(
        (player for player in players if player.age is not None and player.age >= age),
        key=lambda player: (-(player.age or 0), player.player_id),
    )
    spare = max(0, len(available) - fewest)
    resting = [player.player_id for player in veterans if player.availability][:spare]
    return [player.player_id for player in veterans if not player.availability or player.player_id in resting]


def following_games(
    season: list[SeasonGame], team_id: str, game_id: str, count: int, last_season: int
) -> tuple[list[SeasonGame], list[bool]]:
    """Return the games from game_id on, and for each one if the team played the day before."""
    first = next((i for i, game in enumerate(season) if game.game_id == game_id), None)
    if first is None:
        raise GameNotFoundError(team_id, game_id, last_season)
    games = season[first : first + count]
    back_to_back = [
        index > 0 and (season[index].date - season[index - 1].date).days == 1
        for index in range(first, first + len(games))
    ]
    return games, back_to_back


class NextGamesService:
    def __init__(
        self,
        settings: NextGamesSettings,
        minutes_settings: MinutesSettings,
        data_view_settings: DataViewSettings,
        season_service: SeasonService,
        horizon_chance_service: HorizonChanceService,
        game_players_service: GamePlayersService,
        plan_service: PlanService,
        model_repository: ModelRepository,
        decisions_client: DecisionsClient,
    ) -> None:
        self._settings = settings
        # The fewest players who fill a game on the second of 2 days in a row.
        self._fewest = ceil(minutes_settings.total / minutes_settings.max_tired)
        self._view = data_view_settings
        self._season = season_service
        self._chances = horizon_chance_service
        self._game_players = game_players_service
        self._plans = plan_service
        self._models = model_repository
        self._decisions = decisions_client

    def horizon(self, team_id: str, game_id: str, request: HorizonRequest) -> HorizonPlan:
        """Return the plan of the games from game_id on. Only what is known before the first game counts."""
        games, back_to_back = following_games(
            self._season.team_season(team_id).games, team_id, game_id, request.games, self._view.last_season
        )
        if request.target > len(games):
            raise InvalidDataError(f"The goal is {request.target} wins, but the plan holds {len(games)} games.")
        model = self._models.active_model("game_result")
        margins = self._chances.horizon_margins(model, team_id, [game.game_id for game in games])
        game_players = self._game_players.players(team_id, game_id, joining_players(request.locks))
        load_managed = load_managed_players(game_players.players, self._settings.load_management_age, self._fewest)
        sitting = [load_managed if tired else [] for tired in back_to_back]
        # The locks of the coach on the first game win over load management.
        sitting[0] = [player_id for player_id in sitting[0] if player_id not in request.locks]

        plans = plan_efforts(self._plans, self._settings, game_players, back_to_back, sitting, request)
        chances = [
            {effort: plan_win_chance(model, margin, plan.change) for effort, plan in efforts.items()}
            for margin, efforts in zip(margins, plans, strict=True)
        ]
        allowed = allowed_plans([list(efforts) for efforts in plans], back_to_back, self._settings)
        if not allowed:
            raise InvalidDataError("No plan keeps the players inside their minutes over these games.")

        states = effort_states(allowed, chances, request.target, self._settings)
        budget = effort_budget(len(games), self._settings)
        policy = self._decisions.mdp(state_name(0, 0, budget, ""), states)["policy"]
        win_chances = [margin_win_chance(model, margin) for margin in margins]
        closest = sorted(range(len(games)), key=lambda game: abs(win_chances[game] - 0.5))
        # A fixed plan chooses the same effort whatever the results are.
        closest_plan = most_effort(allowed, closest, self._settings)
        in_order_plan = most_effort(allowed, list(range(len(games))), self._settings)
        choices: dict[str, Choice] = {
            "mdp": lambda game, wins, left, previous: policy[state_name(game, wins, left, previous)],
            "closest_game": lambda game, *_: closest_plan[game],
            "game_by_game": lambda game, *_: in_order_plan[game],
        }
        resting = [resting_players(game_players.players, players) for players in sitting]
        strategies = [
            self._strategy(name, choose, games, plans, chances, resting, request.target)
            for name, choose in choices.items()
        ]

        path = [game.win_probability for game in strategies[0].games]
        horizon_games = tuple(
            HorizonGame(
                game_id=game.game_id,
                date=game.date,
                opponent_id=game.opponent_id,
                home=game.home,
                back_to_back=back_to_back[index],
                win_chance=win_chances[index],
                effort_chances={effort: chances[index].get(effort) for effort in self._settings.efforts},
                # Winning a game matters when the other games give 1 win less than the goal.
                swing=exact_distribution(path[:index] + path[index + 1 :])[request.target - 1],
            )
            for index, game in enumerate(games)
        )
        players = tuple(
            HorizonPlayer(
                player.player_id,
                player.name,
                f"age {int(player.age)}" if player.age is not None and player.player_id in load_managed else None,
            )
            for player in game_players.players
        )
        most_minutes = self._settings.efforts[strategies[0].games[0].effort]
        return HorizonPlan(
            games=horizon_games,
            players=players,
            budget=budget,
            back_to_back_budget=self._settings.back_to_back_budget,
            target=request.target,
            strategies=tuple(strategies),
            caps={
                player.player_id: 0 if player.player_id in sitting[0] else most_minutes
                for player in game_players.players
            },
            states=len(states),
        )

    def _strategy(
        self,
        name: str,
        choose: Choice,
        games: list[SeasonGame],
        plans: list[dict[str, EffortPlan]],
        chances: list[dict[str, float]],
        resting: list[tuple[str, ...]],
        target: int,
    ) -> HorizonStrategy:
        """Return a way to choose the efforts, with the games of the most likely results."""
        wins, left, previous = 0, effort_budget(len(games), self._settings), ""
        strategy_games = []
        for index, game in enumerate(games):
            effort = choose(index, wins, left, previous)
            chance = chances[index][effort]
            strategy_games.append(
                StrategyGame(game.game_id, effort, chance, plans[index][effort].minutes, resting[index])
            )
            wins, left, previous = wins + (chance >= 0.5), left - self._settings.efforts[effort], effort

        decisions, totals = forward_pass(choose, chances, self._settings)
        policy = {}
        if name == "mdp":
            # 2 ways to the same wins can leave different minutes. The policy shows the effort of the more likely way.
            for index, wins_before, effort in sorted(decisions, key=decisions.__getitem__):
                policy[(index, wins_before)] = effort
        return HorizonStrategy(
            name=name,
            games=tuple(strategy_games),
            expected_wins=sum(number * chance for number, chance in totals.items()),
            target_probability=min(1.0, sum(chance for number, chance in totals.items() if number >= target)),
            policy=tuple(
                PolicyStep(games[index].game_id, wins_before, effort)
                for (index, wins_before), effort in sorted(policy.items())
            ),
        )
