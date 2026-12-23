"""Hard dietary compatibility rules: veg, jain, eggetarian, nonveg."""

from dataclasses import dataclass

from app.core.normalization import normalize_diet


@dataclass(frozen=True)
class DietCheckResult:
    allowed: bool
    reason: str
    required_diet: str


def allowed_diets_for_dish(veg_type: str, jain_friendly: bool) -> list[str]:
    """Compute pre-classified dietary labels supported by a dish."""
    vt = veg_type.strip().lower()
    if vt == "veg":
        diets = ["veg", "eggetarian", "nonveg"]
        if jain_friendly:
            diets.insert(0, "jain")
        return diets
    if vt == "egg":
        return ["eggetarian", "nonveg"]
    return ["nonveg"]


def evaluate_diet_safety(
    *,
    dish_name: str,
    veg_type: str,
    jain_friendly: bool,
    user_diet: str,
) -> DietCheckResult:
    """Enforce hard dietary compatibility.

    - veg: `veg_type == 'veg'` only
    - jain: `veg_type == 'veg'` AND `jain_friendly == True` (veg alone is NOT enough)
    - eggetarian: `veg_type in ('veg', 'egg')`
    - nonveg: all dishes allowed
    """
    required = normalize_diet(user_diet)
    vt = veg_type.strip().lower()

    if required == "nonveg":
        return DietCheckResult(True, f"'{dish_name}' ({vt}) matches nonveg diet.", required)
    if required == "eggetarian":
        if vt in ("veg", "egg"):
            return DietCheckResult(True, f"'{dish_name}' ({vt}) matches eggetarian diet.", required)
        return DietCheckResult(False, f"'{dish_name}' is {vt} and excluded for eggetarian diet.", required)
    if required == "veg":
        if vt == "veg":
            return DietCheckResult(True, f"'{dish_name}' is vegetarian.", required)
        return DietCheckResult(False, f"'{dish_name}' is {vt} and excluded for vegetarian diet.", required)
    if required == "jain":
        if vt == "veg" and jain_friendly:
            return DietCheckResult(True, f"'{dish_name}' is Jain-friendly.", required)
        if vt == "veg":
            return DietCheckResult(
                False,
                f"'{dish_name}' is vegetarian but NOT marked Jain-friendly; excluded for Jain diet.",
                required,
            )
        return DietCheckResult(
            False,
            f"'{dish_name}' is {vt} and excluded for Jain diet.",
            required,
        )

    return DietCheckResult(False, f"Unsupported diet '{required}'.", required)
