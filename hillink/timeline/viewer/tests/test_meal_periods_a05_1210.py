"""A05: one meal-period table; the executed meal's slot from the judge's meal_assessment.kind and the day's resolved meals."""
import sys
from pathlib import Path

import pytest

VIEWER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(VIEWER))
sys.path.insert(0, str(VIEWER.parent / "experiments" / "persona_live"))
sys.path.insert(0, str(VIEWER.parent))

from operator_choice.autonomy_v1 import hotel_catalog as H, hotel_runtime as HR, ledger as LG  # noqa: E402

# minute -> period every caller must agree on
BOUNDARIES = {0: "snack", 359: "snack", 360: "breakfast", 599: "breakfast", 600: "lunch", 899: "lunch", 900: "lunch",
              959: "lunch", 960: "dinner", 989: "dinner", 990: "dinner", 1049: "dinner", 1050: "dinner", 1319: "dinner",
              1320: "dinner", 1439: "dinner"}


@pytest.mark.parametrize("t,period", sorted(BOUNDARIES.items()))
def test_every_caller_reads_the_same_table(t, period):
    assert H.clock_period(t) == LG.clock_period(t) == period
    assert LG.meal_slot(t) == (None if period == "snack" else period)
    # hotel_runtime keeps its code-based periods; for a plain activity only dinner comes from the clock.
    assert HR.period("pool", t) == ("dinner" if period == "dinner" else "activity")


@pytest.mark.parametrize("t,resolved,kind,slot", [
    (16 * 60 + 21, set(), "FULL_MEAL", "lunch"),          # first meal of a 15:00 arrival, lunch still open
    (16 * 60 + 21, {"lunch"}, "FULL_MEAL", "dinner"),
    (17 * 60 + 29, set(), "LIGHT_MEAL", "lunch"),
    (17 * 60 + 30, set(), "FULL_MEAL", "dinner"),
    (12 * 60, set(), "FULL_MEAL", "lunch"),
    (8 * 60, set(), "FULL_MEAL", "breakfast"),
    (23 * 60, {"lunch"}, "FULL_MEAL", "dinner"),           # room service / bar late meal
    (3 * 60, set(), "FULL_MEAL", None),
    (16 * 60 + 21, set(), "SNACK", None),
    (12 * 60, set(), "BEVERAGE", None),
])
def test_meal_slot(t, resolved, kind, slot):
    assert H.meal_slot(t, resolved, kind) == slot
