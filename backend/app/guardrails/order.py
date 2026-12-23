"""Order lifecycle state machine and cancellation guardrails."""

ORDER_STATUSES: tuple[str, ...] = (
    "PLACED",
    "ACCEPTED",
    "PREPARING",
    "OUT_FOR_DELIVERY",
    "DELIVERED",
    "CANCELLED",
)

# Strictly enforced allowed transitions
ALLOWED_TRANSITIONS: dict[str, frozenset[str]] = {
    "PLACED": frozenset({"ACCEPTED", "CANCELLED"}),
    "ACCEPTED": frozenset({"PREPARING", "CANCELLED"}),
    "PREPARING": frozenset({"OUT_FOR_DELIVERY"}),
    "OUT_FOR_DELIVERY": frozenset({"DELIVERED"}),
    "DELIVERED": frozenset(),
    "CANCELLED": frozenset(),
}

SIMULATOR_NEXT_STATUS: dict[str, str] = {
    "PLACED": "ACCEPTED",
    "ACCEPTED": "PREPARING",
    "PREPARING": "OUT_FOR_DELIVERY",
    "OUT_FOR_DELIVERY": "DELIVERED",
}

CANCELLABLE_STATUSES: frozenset[str] = frozenset({"PLACED", "ACCEPTED"})


def can_transition(from_status: str, to_status: str) -> bool:
    """Return True iff `from_status -> to_status` is a valid lifecycle transition."""
    return to_status in ALLOWED_TRANSITIONS.get(from_status, frozenset())


def can_cancel(current_status: str) -> tuple[bool, str]:
    """Return `(allowed, reason)` for user cancellation requests."""
    if current_status in CANCELLABLE_STATUSES:
        return True, f"Order in status {current_status} can be cancelled."
    if current_status == "CANCELLED":
        return False, "Order is already cancelled."
    return (
        False,
        f"Order cannot be cancelled once it is {current_status}. Cancellation is only allowed in PLACED or ACCEPTED state.",
    )
