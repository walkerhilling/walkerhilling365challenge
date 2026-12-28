"""B05: menu.py reads the validator's 2026 holiday calendar instead of keeping its own copy."""
import sys
from datetime import date
from pathlib import Path

TIMELINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(TIMELINE))

import menu  # noqa: E402
import walkerhill_timeline_validator as V  # noqa: E402

# menu.py's own literal set before the merge.
BEFORE_2026 = {
    date(2026, 1, 1), date(2026, 2, 16), date(2026, 2, 17), date(2026, 2, 18), date(2026, 3, 1), date(2026, 3, 2),
    date(2026, 5, 1), date(2026, 5, 5), date(2026, 5, 24), date(2026, 5, 25), date(2026, 6, 3), date(2026, 6, 6),
    date(2026, 7, 17), date(2026, 8, 15), date(2026, 8, 17), date(2026, 9, 24), date(2026, 9, 25), date(2026, 9, 26),
    date(2026, 10, 3), date(2026, 10, 5), date(2026, 10, 9), date(2026, 12, 25),
}


def test_menu_reads_the_validator_calendar():
    assert menu.HOLIDAYS_2026 is V.PUBLIC_HOLIDAYS[2026]


def test_2026_values_are_unchanged():
    assert set(menu.HOLIDAYS_2026) == BEFORE_2026


def test_menu_is_holiday_still_only_sees_2026():
    assert menu.Menu.is_holiday(date(2026, 9, 24))
    assert not menu.Menu.is_holiday(date(2026, 9, 23))
    # A 2025 holiday in the validator stays a non-holiday for menu sale days.
    assert V.is_public_holiday(date(2025, 10, 6))
    assert not menu.Menu.is_holiday(date(2025, 10, 6))
