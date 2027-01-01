"""When the starters can rest in the last quarter: an MDP over the lead and the time, solved by the decisions service.

Every 2 minutes the coach plays his usual lineups or rests all the starters. The reward is the win at the end, minus a
price for each minute of a starter. See docs/CLOSING.md.
"""

from pathlib import Path

import numpy as np
from pydantic import TypeAdapter

from ai.decision.closing import (
    ClosingModel,
    ClosingMoment,
    ClosingPlan,
    ClosingStep,
    PastQuarter,
    RealQuarter,
    RestLimits,
    Risk,
)
from ai.decisions_client import DecisionsClient
from ai.prediction.win_chance_service import WinChanceService
from data.season_service import SeasonService
from errors import EvaluationNotFoundError

MODEL = TypeAdapter(ClosingModel)
# The real last quarters of each team by game.
GAMES = TypeAdapter(dict[str, dict[str, RealQuarter]])
STEP_MINUTES = 2
# A larger lead counts as this one. The page shows the leads up to SHOWN.
MOST_LEAD, SHOWN = 60, 30
LEADS = np.arange(-MOST_LEAD, MOST_LEAD + 1)
PLAY, REST = "play", "rest"
# A smaller chance makes no difference and only makes the request larger.
SMALLEST_CHANCE = 1e-9


def lead_moves(step: ClosingStep, push: float) -> np.ndarray:
    """Return the chance of each next lead (column) from each lead (row). push is what the lineups add, in points."""
    chances = np.zeros((len(LEADS), len(LEADS)))
    rows = np.arange(len(LEADS))
    mean = LEADS * (1 + step.lead_change) + push
    for size, share in step.noise.items():
        for move in {size, -size}:
            target = np.clip(mean + move, -MOST_LEAD, MOST_LEAD)
            low = np.floor(target).astype(int)
            chance = share / 2 if size else share
            # A target between 2 whole leads shares its chance between them.
            np.add.at(chances, (rows, low + MOST_LEAD), chance * (1 - target + low))
            np.add.at(chances, (rows, np.minimum(low + 1, MOST_LEAD) + MOST_LEAD), chance * (target - low))
    return chances


def closing_moves(model: ClosingModel, margin: float) -> list[dict[str, np.ndarray]]:
    """Return the moves of the lead in each step when the starters play and when they rest."""
    moves = []
    for step in model.steps:
        strength = step.strength_change * margin
        rested = strength - model.starter_points * step.usual_starters
        moves.append({PLAY: lead_moves(step, strength), REST: lead_moves(step, rested)})
    return moves


def state_name(step: int, lead: int) -> str:
    return f"{step}|{lead}"


def closing_states(model: ClosingModel, moves: list[dict[str, np.ndarray]], price: float) -> dict[str, dict]:
    """Return the states of the MDP. Playing comes first, so it wins a tie."""
    won = final_chances()
    states = {}
    for index, step in enumerate(model.steps):
        cost = {PLAY: price * STEP_MINUTES * step.usual_starters, REST: 0.0}
        last = index == len(model.steps) - 1
        for row, lead in enumerate(LEADS.tolist()):
            states[state_name(index, lead)] = {
                action: {
                    "reward": float(chances[row] @ won if last else 0.0) - cost[action],
                    "next": {} if last else next_leads(index + 1, chances[row]),
                }
                for action, chances in moves[index].items()
            }
    # The quarter can start with any lead, and each one has the same share: the policy does not depend on it.
    share = 1 / len(LEADS)
    states["start"] = {"begin": {"reward": 0.0, "next": {state_name(0, lead): share for lead in LEADS.tolist()}}}
    return states


def next_leads(step: int, chances: np.ndarray) -> dict[str, float]:
    kept = np.flatnonzero(chances > SMALLEST_CHANCE)
    total = chances[kept].sum()
    return {state_name(step, int(LEADS[i])): float(chances[i] / total) for i in kept}


def final_chances() -> np.ndarray:
    """Return the win chance at the end of the quarter. A tie goes to overtime and counts as half."""
    return np.where(LEADS > 0, 1.0, np.where(LEADS == 0, 0.5, 0.0))


def rest_limits(rests: np.ndarray) -> RestLimits:
    """Return the smallest lead and the smallest deficit from which the starters always rest."""
    leads = LEADS.tolist()
    ahead = [lead for row, lead in enumerate(leads) if lead > 0 and rests[row:].all()]
    behind = [-lead for row, lead in enumerate(leads) if lead < 0 and rests[: row + 1].all()]
    return RestLimits(min(ahead, default=None), min(behind, default=None))


def past_quarter(game_id: str, quarter: RealQuarter, limits: tuple[RestLimits, ...]) -> PastQuarter:
    """Follow the rule for 2 equal teams in a real last quarter."""
    rest_step = next((step for step, limit in enumerate(limits) if limit.rests(quarter.leads[step])), None)
    return PastQuarter(
        game_id=game_id,
        leads=quarter.leads,
        starters=quarter.starters,
        won=quarter.won,
        rest_step=rest_step,
        starter_minutes_after=0 if rest_step is None else STEP_MINUTES * sum(quarter.starters[rest_step:]),
        turned=rest_step is not None and quarter.won != (quarter.leads[rest_step] > 0),
    )


class ClosingService:
    """folder holds closing_model.json and closing_games.json. scripts/study_closing.py writes them."""

    def __init__(
        self,
        folder: Path,
        season_service: SeasonService,
        win_chance_service: WinChanceService,
        decisions_client: DecisionsClient,
    ) -> None:
        self._folder = folder
        self._season = season_service
        self._win_chance = win_chance_service
        self._decisions = decisions_client

    def closing(self, team_id: str, game_id: str, risk: Risk) -> ClosingPlan:
        """Return the advice for each lead and each 2 minutes of the last quarter of a game."""
        model_file, games_file = self._folder / "closing_model.json", self._folder / "closing_games.json"
        if not model_file.exists() or not games_file.exists():
            raise EvaluationNotFoundError
        model = MODEL.validate_json(model_file.read_bytes())
        margin = self._win_chance.win_chance(team_id, game_id).margin
        moves = closing_moves(model, margin)
        states = closing_states(model, moves, model.prices[risk])
        policy = self._decisions.mdp("start", states)["policy"]

        shown = np.abs(LEADS) <= SHOWN
        chances = final_chances()
        moments = []
        for index in reversed(range(len(model.steps))):
            play, rest = moves[index][PLAY] @ chances, moves[index][REST] @ chances
            rests = np.array([policy[state_name(index, lead)] == REST for lead in LEADS.tolist()])
            chances = np.where(rests, rest, play)
            moments.append(
                ClosingMoment(
                    minutes_left=STEP_MINUTES * (len(model.steps) - index),
                    usual_starters=model.steps[index].usual_starters,
                    limits=rest_limits(rests),
                    rests=tuple(rests[shown].tolist()),
                    play=tuple(play[shown].round(4).tolist()),
                    rest=tuple(rest[shown].round(4).tolist()),
                    coach=tuple(np.array(model.coach_starters[index])[shown].tolist()),
                )
            )
        # Only the games before this one, so the page never shows the future.
        real = GAMES.validate_json(games_file.read_bytes()).get(team_id, {})
        season = [game.game_id for game in self._season.team_season(team_id).games]
        before = season[: season.index(game_id)]
        return ClosingPlan(
            risk=risk,
            price=model.prices[risk],
            margin=margin,
            leads=tuple(LEADS[shown].tolist()),
            moments=tuple(reversed(moments)),
            past=tuple(past_quarter(past, real[past], model.limits[risk]) for past in before if past in real),
            proof=model.proof.rules[risk],
            season=model.proof.season,
            calibration_error=model.proof.calibration_error,
            states=len(states),
        )
