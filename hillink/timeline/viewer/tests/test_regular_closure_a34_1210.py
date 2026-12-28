"""A34: indoor pool, sauna and fitness read one regular-closure function (notice list in a listed year, notice rule otherwise)."""
import sys
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace
HERE = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(HERE))
import visit_run  # noqa: F401  (sets up operator_choice import path)
from operator_choice.autonomy_v1 import facility_rules as FR, sauna_policy as SA
import walkerhill_timeline_validator as V

W = V.WALKERHILL_VENUE_WINDOWS


def actor(b, day):
    return SimpleNamespace(B=b, N=2, pid='P1', sc={'date': day.isoformat(), 'catalog_options': {}},
                           visit_history={'hotel_entitlement_usage': {}}, vs={})


def closed_window(venue, day):
    return not W[venue][0].on_day_rule(day)


def sauna_closed(facility, b, day):
    return facility + '_REGULAR_CLOSURE' in SA.reasons({'facility_id': facility}, actor(b, day), None, 60)


def days(year):
    d = date(year, 1, 1)
    while d.year == year:
        yield d; d += timedelta(1)


def test_every_facility_agrees_on_the_same_closure_days_2026():
    # WELLNESS_SAUNA is one node for both buildings, so its window never closes; FR.block and SA.reasons close it per building.
    grand, vista = set(), set()
    for d in days(2026):
        g, v = V.regular_closure('GRAND', d), V.regular_closure('VISTA', d)
        assert closed_window('GRAND_POOL', d) == (g or d in {date(2026, 11, 18), date(2026, 11, 19)}), d
        assert (FR.block(actor('GRAND', d), 'fitness') is not None) == g, d
        assert (FR.block(actor('GRAND', d), 'sauna') is not None) == g, d
        assert sauna_closed('GRAND_SAUNA', 'GRAND', d) == g, d
        assert closed_window('VISTA_POOL', d) == v, d
        assert closed_window('VISTA_FITNESS', d) == v, d
        assert sauna_closed('VISTA_SAUNA', 'VISTA', d) == v, d
        grand |= {d} if g else set(); vista |= {d} if v else set()
    # 2026 reads the notice list only: Grand 2/24 not 2/17, no August for either building
    assert date(2026, 2, 24) in grand and date(2026, 2, 17) not in grand and date(2026, 8, 18) not in grand
    assert date(2026, 8, 12) not in vista
    assert len(grand) == len(vista) == 11


def test_years_without_a_list_use_the_notice_rule():
    for year in (2024, 2025, 2027):
        for d in days(year):
            nth = (d.day - 1) // 7 + 1
            assert V.regular_closure('GRAND', d) == (d.weekday() == 1 and nth == 3), d
            assert V.regular_closure('VISTA', d) == (d.weekday() == 2 and nth == 2), d
    assert closed_window('GRAND_POOL', date(2025, 10, 21)) and closed_window('VISTA_POOL', date(2025, 10, 8))
    assert sauna_closed('GRAND_SAUNA', 'GRAND', date(2025, 10, 21))


def test_pool_water_change_closes_only_the_grand_pool():
    for d in (date(2026, 11, 18), date(2026, 11, 19)):
        assert closed_window('GRAND_POOL', d)
        assert FR.block(actor('GRAND', d), 'fitness') is None and FR.block(actor('GRAND', d), 'sauna') is None
        assert not sauna_closed('GRAND_SAUNA', 'GRAND', d)
    assert closed_window('GRAND_POOL', date(2026, 11, 17))        # regular closure, same day
    assert not closed_window('GRAND_POOL', date(2026, 11, 20))
