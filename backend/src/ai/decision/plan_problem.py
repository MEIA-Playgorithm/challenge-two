"""The basketball rules of the plan, written as the items and limits of the genetic algorithm.

The options, the values and the limits are described in docs/DECISIONS_SERVICE.md and docs/GAME_PLAN.md.
"""

from dataclasses import replace

from ai.decision.planning import (
    DecisionSettings,
    Lock,
    MinutesSettings,
    PlanPlayer,
    PlanRequest,
    PlayerMinutes,
    Starter,
)
from ai.prediction.prediction import GamePlayer
from ai.prediction.production import weighted_production
from features.usual_rotation import TEAM_MINUTES

# Starting five: 2 guards, 2 forwards and 1 center.
STARTER_SLOTS = {"G": 2, "F": 2, "C": 1}
LINEUP_PLAYERS = sum(STARTER_SLOTS.values())
BENCH = "bench"
OUT = "out"
STARTER = "starter"


def build_player(
    player: GamePlayer, lock: str | None, weights: dict[str, float], coefficient: float | None = None
) -> PlanPlayer | None:
    """Return the planning data of a player, or None for a player with no prediction, earlier game or minutes.

    weights are the production weights under the priorities of the coach. coefficient is his starting-five coefficient.
    """
    predicted = player.predicted_minutes
    if player.prediction is None or player.days_since_last_game is None or not predicted or predicted <= 0:
        return None
    production = weighted_production(player.prediction, weights)
    return PlanPlayer(
        player_id=player.player_id,
        name=player.name,
        position=player.position,
        production=round(production, 2),
        availability=player.availability,
        predicted_minutes=predicted,
        value_per_minute=production / predicted,
        tired=player.days_since_last_game == 1,
        can_start=lock != OUT,
        lineup_coefficient=coefficient,
        margin_value=player.margin_value or 0.0,
    )


def with_margin_edge(players: list[PlanPlayer], locks: dict[str, Lock]) -> list[PlanPlayer]:
    """Return the players with their margin_edge: how much better each one is than the usual minutes of the team.

    Every plan has the same total of minutes, so the mean moves the score of each plan by the same number. Without it, the
    score of a weak team is below 0, and a distance in percent means nothing.
    """
    able = [player for player in players if locks.get(player.player_id) != OUT]
    total = sum(player.predicted_minutes for player in able)
    if not total:
        return players
    usual = sum(player.predicted_minutes * player.margin_value for player in able) / total
    return [replace(player, margin_edge=player.margin_value - usual) for player in players]


def player_cap(player: PlanPlayer, caps: dict[str, int], minutes: MinutesSettings) -> int:
    """Return the most minutes of a player, a whole number of steps."""
    rule = minutes.max_tired if player.tired else minutes.max_player
    return min(rule, caps.get(player.player_id, rule)) // minutes.step * minutes.step


def slot_fit(position: str, slot: str, off_position_fit: float) -> float:
    """Return 1 for a player in a slot of his own position, and off_position_fit for any other slot."""
    return 1.0 if position == slot else off_position_fit


def minutes_value(player: PlanPlayer, played: int, fit: float, decision: DecisionSettings) -> float:
    """Return the value of the minutes of a player, minus the cost of moving him away from his predicted minutes.

    The value is his production, plus margin_weight times the points of margin that he adds in these minutes over the
    usual minutes of the team.
    """
    margin = decision.margin_weight * player.margin_edge * played / TEAM_MINUTES
    cost = decision.minutes_change_cost * (played - player.predicted_minutes) ** 2
    return player.value_per_minute * played * fit + margin - cost


def starter_value(player: PlanPlayer, played: int, slot: str, decision: DecisionSettings) -> float:
    """Return the value of the minutes of a starter, plus what he adds to the starting five.

    His position fit counts, and so does starting a better player. A player with no coefficient adds 0.
    """
    fit = slot_fit(player.position, slot, decision.off_position_fit)
    bonus = decision.starter_bonus * player.production + decision.lineup_weight * (player.lineup_coefficient or 0.0)
    return minutes_value(player, played, fit, decision) + bonus


def player_options(
    player: PlanPlayer, lock: str | None, cap: int, minutes: MinutesSettings, decision: DecisionSettings
) -> list[dict]:
    """Return the options of a player: bench, play_<m> and start_<slot>_<m>.

    A player who is out only has bench, with no cost. A player locked as a starter only has start options. A starter
    plays at least min_starter minutes.
    """
    if lock == OUT:
        return [{"name": BENCH, "value": 0.0, "uses": {}}]
    bench = {"name": BENCH, "value": minutes_value(player, 0, 1.0, decision), "uses": {}}
    options = []
    if lock != STARTER:
        options.append(bench)
        for played in range(minutes.min_player, cap + 1, minutes.step):
            uses = {"minutes": played, "players": 1}
            options.append(
                {"name": f"play_{played}", "value": minutes_value(player, played, 1.0, decision), "uses": uses}
            )
    for played in range(minutes.min_starter, cap + 1, minutes.step):
        for slot in STARTER_SLOTS:
            value = starter_value(player, played, slot, decision)
            uses = {"minutes": played, "players": 1, f"start_{slot}": 1}
            options.append({"name": f"start_{slot}_{played}", "value": value, "uses": uses})
    return options


def plan_items(
    players: list[PlanPlayer],
    locks: dict[str, Lock],
    caps: dict[str, int],
    minutes: MinutesSettings,
    decision: DecisionSettings,
) -> list[dict]:
    """Return the item of each player for the genetic algorithm, with his options."""
    return [
        {
            "name": player.player_id,
            "options": player_options(
                player, locks.get(player.player_id), player_cap(player, caps, minutes), minutes, decision
            ),
        }
        for player in players
    ]


def build_limits(max_rotation: int, minutes: MinutesSettings) -> list[dict]:
    """Return the limits: the total minutes, the size of the rotation and the slots of the starting five."""
    limits = [
        {"resource": "minutes", "lower": minutes.total, "upper": minutes.total},
        {"resource": "players", "lower": minutes.min_rotation, "upper": max_rotation},
    ]
    limits.extend(
        {"resource": f"start_{slot}", "lower": count, "upper": count} for slot, count in STARTER_SLOTS.items()
    )
    return limits


def read_choices(players: list[PlanPlayer], choices: dict[str, str]) -> tuple[list[Starter], list[PlayerMinutes]]:
    """Return the starters with their slots, and the minutes of the players who play."""
    starters = []
    minutes = []
    for player in players:
        parts = choices[player.player_id].split("_")
        if parts[0] == BENCH:
            continue
        if parts[0] == "start":
            starters.append(Starter(player.player_id, parts[1]))
        minutes.append(PlayerMinutes(player.player_id, int(parts[-1])))
    return starters, minutes


def smallest_rotation(players: list[PlanPlayer], request: PlanRequest, minutes: MinutesSettings) -> int | None:
    """Return the fewest players whose most minutes fill the total, at least min_rotation. None when none do."""
    caps = sorted(
        (player_cap(player, request.caps, minutes) for player in players if request.locks.get(player.player_id) != OUT),
        reverse=True,
    )
    for count in range(minutes.min_rotation, len(caps) + 1):
        if sum(caps[:count]) >= minutes.total:
            return count
    return None


def lock_problem(players: list[PlanPlayer], request: PlanRequest, minutes: MinutesSettings) -> str | None:
    """Return a message when the locks, the caps or the players make a plan impossible, or None."""
    ids = {player.player_id for player in players}
    for player_id, lock in request.locks.items():
        if lock == STARTER and player_id not in ids:
            return f"Player {player_id} is locked but has no prediction for this game."
    locked = [player for player in players if request.locks.get(player.player_id) == STARTER]
    if len(locked) > LINEUP_PLAYERS:
        return f"Too many starters locked: {len(locked)}. The starting five has {LINEUP_PLAYERS}."
    for player in locked:
        if player_cap(player, request.caps, minutes) < minutes.min_starter:
            return f"{player.name} is locked as a starter but cannot play {minutes.min_starter} minutes."
    available = sum(1 for player in players if request.locks.get(player.player_id) != OUT)
    if available < minutes.min_rotation:
        return f"Only {available} players are available. The rotation needs at least {minutes.min_rotation}."
    smallest = smallest_rotation(players, request, minutes)
    if smallest and smallest <= request.max_rotation:
        return None
    if smallest:
        few, remedy = f"At most {request.max_rotation} players", f"It needs at least {smallest} players."
    else:
        few, remedy = f"Only {available} available players", "Set a player who is out to Can play."
    return f"{few} cannot fill {minutes.total} minutes. {remedy}"
