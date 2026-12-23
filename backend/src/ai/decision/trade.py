"""The answer of a trade."""

from dataclasses import dataclass

from ai.decision.planning import PlanResult


@dataclass(frozen=True)
class TradeResult:
    """value_change is the plan score after the trade minus the one before, or None without both plans."""

    before: PlanResult
    after: PlanResult
    value_change: float | None
