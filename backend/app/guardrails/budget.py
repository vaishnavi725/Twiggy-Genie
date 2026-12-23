"""Hard budget and high-value order threshold checks."""

from dataclasses import dataclass

from app.core.config import get_settings


@dataclass(frozen=True)
class BudgetCheckResult:
    allowed: bool
    reason: str
    total_amount: int
    effective_budget: int | None
    high_value_required: bool


def evaluate_budget(
    *,
    total_amount: int,
    user_budget: int | None = None,
    request_max_budget: int | None = None,
    high_value_threshold: int | None = None,
) -> BudgetCheckResult:
    """Validate order total against the stricter of profile and request budget.

    Also flags orders above `HIGH_VALUE_THRESHOLD_INR` (default ₹2,000) for extra confirmation.
    """
    settings = get_settings()
    threshold = (
        high_value_threshold
        if high_value_threshold is not None
        else settings.high_value_threshold_inr
    )
    high_value_required = total_amount > threshold

    limits = [b for b in (user_budget, request_max_budget) if b is not None and b > 0]
    effective_budget = min(limits) if limits else None

    if effective_budget is not None and total_amount > effective_budget:
        return BudgetCheckResult(
            allowed=False,
            reason=(
                f"Total ₹{total_amount} exceeds your budget limit of ₹{effective_budget} "
                f"(by ₹{total_amount - effective_budget})."
            ),
            total_amount=total_amount,
            effective_budget=effective_budget,
            high_value_required=high_value_required,
        )

    if effective_budget is not None:
        return BudgetCheckResult(
            allowed=True,
            reason=f"Total ₹{total_amount} is within your budget of ₹{effective_budget}.",
            total_amount=total_amount,
            effective_budget=effective_budget,
            high_value_required=high_value_required,
        )

    return BudgetCheckResult(
        allowed=True,
        reason=f"Total ₹{total_amount} (no budget cap set).",
        total_amount=total_amount,
        effective_budget=None,
        high_value_required=high_value_required,
    )
