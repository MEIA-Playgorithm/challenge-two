"""The game read: the predictions of both teams, the needs of the game and a plan for each priority."""

from ai.decision.game_read import GameAvailability, GameRead, PlanOption, TeamLine
from ai.decision.game_reasons import game_reasons, reason_pairs, team_line
from ai.decision.plan_problem import smallest_rotation
from ai.decision.plan_score_service import PlanScoreService, production_weight
from ai.decision.planning import MinutesSettings, PlanRequest
from ai.decision.priorities import PROFILES, ahp
from ai.parallel import in_parallel
from ai.prediction.game_players_service import GamePlayersService
from ai.prediction.win_chance_service import WinChanceService
from ai.training.model_repository import ModelRepository


class GameReadService:
    def __init__(
        self,
        plan_score_service: PlanScoreService,
        game_players_service: GamePlayersService,
        win_chance_service: WinChanceService,
        model_repository: ModelRepository,
        minutes_settings: MinutesSettings,
    ) -> None:
        self._scores = plan_score_service
        self._game_players = game_players_service
        self._win_chance = win_chance_service
        self._models = model_repository
        self._minutes = minutes_settings

    def game_read(self, team_id: str, game_id: str) -> GameRead:
        model = self._models.active_model("game_result")
        win = self._win_chance.win_chance_with(model, team_id, game_id)
        ours = self._game_players.players(team_id, game_id)
        theirs = self._game_players.players(self._game_players.opponent_id(team_id, game_id), game_id)

        reasons = game_reasons(ours.players, theirs.players, win.win_probability)
        pairs = reason_pairs(reasons)
        priorities = ahp(pairs, "matchup")
        # The plan of the matchup weights first, then the fixed profiles.
        profiles = [("matchup", priorities.weights), *((name, name) for name in PROFILES)]
        options = in_parallel(
            lambda option: PlanOption(
                option[0], self._scores.score_with(model, win, ours, PlanRequest(profile=option[1]))
            ),
            profiles,
        )
        return GameRead(
            game_id=game_id,
            win=win,
            availability=GameAvailability(
                likely=sum(1 for p in ours.players if p.prediction and p.availability),
                listed=len(ours.players),
                out=tuple(p.name for p in ours.players if not p.availability),
            ),
            team_line=TeamLine(team_line(ours.players), team_line(theirs.players)),
            reasons=tuple(reasons),
            pairs=tuple(pairs),
            priorities=priorities,
            options=tuple(options),
            smallest_rotation=smallest_rotation(
                list(options[0].score.result.players),
                PlanRequest(locks={p.player_id: "out" for p in ours.players if not p.availability}),
                self._minutes,
            ),
            production_weight=production_weight(model),
        )
