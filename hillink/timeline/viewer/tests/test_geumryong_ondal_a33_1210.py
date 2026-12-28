"""A33: Geumryong weekend/holiday dinner is course-only; Ondal reads public holidays from the calendar and takes
the official last order of the session (weekday values on a weekday public holiday)."""
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

TESTS = Path(__file__).resolve().parent
VIEWER = TESTS.parent
sys.path[:0] = [str(TESTS), str(VIEWER), str(VIEWER.parent / "experiments" / "persona_live"), str(VIEWER.parent)]

from operator_choice.autonomy_v1 import candidate_services as C, hotel_catalog as H  # noqa: E402

THU, SAT, SUN, HOLIDAY = '2026-09-10', '2026-09-12', '2026-09-13', '2026-09-24'   # 9/24: weekday public holiday


def geumryong(day, minute, n):
    from test_agent_world_choices import actor
    from operator_choice.autonomy_v1 import autonomous_agent as A
    a, w = actor(minute, checkout=False); a.food = []; a.N = n; a.sc['date'] = day; w.sc = dict(w.sc, date=day)
    a.vs = dict(a.vs, party_composition=dict(adult_count=n, children=[]))
    with C.install(day):
        choices, menus, _, _ = A.action_space(a, w, a.t)
    return {p['sku_id'] for p in menus['meal:GEUMRYONG']} if 'meal:GEUMRYONG' in choices else set()


def test_course_list_is_every_two_person_main():
    from operator_choice.operator_world_v1_1 import declared_assumptions as DA
    two = {p['sku_id'] for p in H.DATA['products'] if p['venue_id'] == 'GEUMRYONG' and p['role'] == 'MAIN' and p['minimum_quantity'] >= 2}
    assert set(DA.value('GEUMRYONG_COURSE_SKUS')) == two


SINGLES = {'HC-MENU-142', 'HC-MENU-144', 'HC-PDF-GEUMRYONG-SEAFOOD-JJAMPPONG', 'HC-PDF-20261102-GEUMRYONG-47'}


@pytest.mark.parametrize("day", [SAT, SUN, HOLIDAY])
def test_weekend_and_holiday_dinner_sells_courses_only(day):
    from operator_choice.operator_world_v1_1 import declared_assumptions as DA
    assert geumryong(day, 1110, 1) == set()                        # courses need two
    sold = geumryong(day, 1110, 2)
    assert sold and not sold & SINGLES
    assert {s for s in sold if H.BY[s]['role'] in ('MAIN', 'SHARED_DISH')} <= set(DA.value('GEUMRYONG_COURSE_SKUS'))


@pytest.mark.parametrize("day,minute", [(THU, 1110), (SAT, 750), (SUN, 750), (HOLIDAY, 750)])
def test_weekday_dinner_and_any_lunch_keep_single_dishes(day, minute):
    sold = geumryong(day, minute, 1)
    assert 'HC-PDF-GEUMRYONG-SEAFOOD-JJAMPPONG' in sold
    assert ('HC-MENU-142' in sold) is (minute == 1110) and ('HC-MENU-141' in sold) is (minute == 750)


@pytest.mark.parametrize("day,period,blocked", [(THU, 'dinner', False), (SAT, 'dinner', True), (SUN, 'dinner', True),
                                                 (HOLIDAY, 'dinner', True), (SAT, 'lunch', False)])
def test_shared_dishes_follow_the_same_rule(day, period, blocked):
    # SHARED_DISH rows are not offered as menus on their own; the rule still guards an explicit order.
    from test_agent_world_choices import actor
    a, _ = actor(1110, checkout=False); a.sc['date'] = day
    for sku in ('HC-PDF-20261102-GEUMRYONG-47', 'HC-MENU-146', 'HC-MENU-134'):
        why = H.eligible(H.BY[sku], a, 1110 if period == 'dinner' else 750, 60, period, True)
        assert ('GEUMRYONG_DINNER_COURSE_ONLY' in why) is (blocked and sku.endswith('-47')), sku


@pytest.mark.parametrize("sku", ['HC-MENU-142', 'HC-MENU-144'])
def test_evening_single_dishes_keep_their_catalog_row(sku):
    p = H.BY[sku]
    base = next(x for x in H.BASE_DATA['products'] if x['sku_id'] == sku)
    assert (p['label'], p['unit_price_krw'], p['source_day_rule']) == (base['label'], base['unit_price_krw'], base['source_day_rule'])


@pytest.mark.parametrize("day,minute,n,blocked", [
    (THU, 1110, 1, False),
    (SAT, 1110, 1, True),
    (SUN, 1110, 1, True),        # Sunday used to pass: only weekday()==5 was checked
    (HOLIDAY, 1110, 1, True),
    (SAT, 750, 1, False),        # Saturday lunch sells single dishes
    (SAT, 1110, 2, False),
])
def test_solo_geumryong_course_only_dinner(day, minute, n, blocked):
    a = SimpleNamespace(sc=dict(date=day), N=n, B='GRAND', stay=True, checked_in=True, checked_out=False, pid='P')
    why = C.eligibility_reasons(a, dict(id='GEUMRYONG'), minute, None)
    assert ('COURSE_ONLY_MINIMUM_ORDER_REQUIRES_EXPLICIT_QUANTITY' in why) is blocked


@pytest.mark.parametrize("day,minute,eligible", [
    (THU, 845, True), (SAT, 845, False), (HOLIDAY, 845, True),       # lunch last order 14:30 / weekend 14:00
    (THU, 1205, True), (SAT, 1205, False), (HOLIDAY, 1205, True),    # dinner last order 20:30 / weekend 20:00
])
def test_ondal_last_order_by_session_and_day(day, minute, eligible):
    assert C.service_check('ONDAL', day, minute, 0)['eligible'] is eligible


def test_ondal_last_order_values():
    from datetime import date
    assert [C.ondal_last_order(date.fromisoformat(d), s) for d in (THU, SAT, HOLIDAY) for s in (720, 1080)] == \
        [870, 1230, 840, 1200, 870, 1230]
