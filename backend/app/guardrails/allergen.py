"""Single-source-of-truth allergen safety policy.

CRITICAL POLICY (non-negotiable):
- Blank / missing allergen data on a dish is treated as UNKNOWN.
- If a user has ANY declared allergen, dishes with UNKNOWN allergen data are EXCLUDED
  with an explicit explanation of why.
- If a user has NO declared allergens, UNKNOWN dishes are allowed with a non-blocking notice.
"""

from dataclasses import dataclass

from app.core.normalization import normalize_allergens


@dataclass(frozen=True)
class AllergenCheckResult:
    allowed: bool
    reason: str
    conflicts: tuple[str, ...] = ()
    unknown_allergens: bool = False


def evaluate_allergen_safety(
    *,
    dish_name: str,
    dish_allergens_known: bool,
    dish_allergens: list[str] | set[str] | tuple[str, ...],
    user_allergens: list[str] | set[str] | tuple[str, ...],
) -> AllergenCheckResult:
    """Evaluate whether a dish is safe for a user's declared allergens.

    This is the ONLY place in the codebase that encodes the blank-allergen policy.
    """
    norm_user = normalize_allergens(user_allergens)
    if not norm_user:
        if not dish_allergens_known:
            return AllergenCheckResult(
                allowed=True,
                reason=f"'{dish_name}' has no allergen list provided; allowed because you have no declared allergies.",
                unknown_allergens=True,
            )
        return AllergenCheckResult(
            allowed=True,
            reason=f"'{dish_name}' allowed (no declared allergies).",
            unknown_allergens=False,
        )

    # User has at least one declared allergy — UNKNOWN allergen data must be excluded.
    if not dish_allergens_known:
        listed = ", ".join(norm_user)
        return AllergenCheckResult(
            allowed=False,
            reason=(
                f"'{dish_name}' excluded because allergen information is UNKNOWN "
                f"(blank in dataset), and you declared allergy to: {listed}."
            ),
            unknown_allergens=True,
        )

    norm_dish = set(normalize_allergens(dish_allergens))
    conflicts = tuple(a for a in norm_user if a in norm_dish)
    if conflicts:
        return AllergenCheckResult(
            allowed=False,
            reason=(
                f"'{dish_name}' contains declared allergen(s): {', '.join(conflicts)}."
            ),
            conflicts=conflicts,
            unknown_allergens=False,
        )

    return AllergenCheckResult(
        allowed=True,
        reason=(
            f"'{dish_name}' has known allergens ({', '.join(sorted(norm_dish)) or 'none'}) "
            f"and does not contain: {', '.join(norm_user)}."
        ),
        unknown_allergens=False,
    )
