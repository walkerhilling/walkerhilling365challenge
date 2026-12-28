"""A14: a Grand club stay eats breakfast on the club right (buffet on weekdays, lounge on Sat/Sun/holidays);
base adults at 0, everyone else on the official club extra-person rates."""
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

TESTS = Path(__file__).resolve().parent
VIEWER = TESTS.parent
sys.path[:0] = [str(TESTS), str(VIEWER), str(VIEWER.parent / "experiments" / "persona_live"), str(VIEWER.parent)]

from test_agent_world_choices import actor  # noqa: E402
from operator_choice.autonomy_v1 import autonomous_agent as A, candidate_services as C, hotel_catalog as H  # noqa: E402
from operator_choice.operator_world_v1_1 import turn_candidate as TC  # noqa: E402

THU, SAT, HOLIDAY = '2026-09-10', '2026-09-12', '2026-09-24'   # 9/24 is a weekday public holiday (Chuseok)
ADULT, CHILD = 'HC-CLUB-BREAKFAST-EXTRA-ADULT', 'HC-CLUB-BREAKFAST-EXTRA-CHILD'


def morning(day, adults, bands=(), club=True):
    a, w = actor(minute=480, checkout=False)
    a.sc['date'] = day; w.sc = dict(w.sc, date=day); a.club = club
    a.N = adults + len(bands); a.meals['breakfast'] = False; a.food = []
    a.vs = dict(a.vs, party_composition=dict(adult_count=adults, children=[dict(child_age_band=b) for b in bands]))
    seen = {}
    with C.install(day):
        inner = TC.turn_world
        def spy(*x, **k):
            r = inner(*x, **k)
            if (x[0] if x else k.get('turn')) == 'breakfast':
                seen.update({o['id']: o for o in r[0]['offers']})
            return r
        with patch.object(TC, 'turn_world', spy):
            A.AD.breakfast_step(a, w, a.t)
    return seen, a.log[-1]


def rows(offer):
    c = offer['sku_contract']
    return ([(p['sku_id'], p['billing_quantity'], p['unit_price_krw']) for p in c['components']],
            [p.get('child_age_band') for p in c['unpriced_components']])


def test_new_rates_are_official_additions():
    for sku, price in ((ADULT, 53000), (CHILD, 36000)):
        p = H.BY[sku]
        assert p['unit_price_krw'] == price and p['price_tier'] == 'OFFICIAL' and p['role'] == 'ADDON'
    assert H.BY['HC-MENU-081']['price_tier'] == 'EXISTING_REFERENCE'   # the room extra-person reference stays as it was


@pytest.mark.parametrize("adults,bands,extra,unknown", [
    (2, (), [], []),
    (3, (), [(ADULT, 1, 53000)], []),
    (2, ('elementary',), [(CHILD, 1, 36000)], []),
    (2, ('secondary', 'preschool'), [(ADULT, 1, 53000)], ['preschool']),
])
@pytest.mark.parametrize("day", [SAT, HOLIDAY])
def test_weekend_and_holiday_club_breakfast_is_in_the_lounge(day, adults, bands, extra, unknown):
    offers, _ = morning(day, adults, bands)
    lounge = offers['CLUB_LOUNGE_BREAKFAST']
    assert lounge['venue'] == 'GRAND_CLUB_LOUNGE' and lounge['available'] and lounge['window'] == dict(start='07:00', end='10:00')
    priced, unpriced = rows(lounge)
    assert priced == [('HC-GRAND-LOUNGE-276', 2, 0)] + extra and unpriced == unknown
    assert lounge['hc_included'] is (not extra and not unknown)
    buffet = offers['BREAKFAST_BUFFET']   # the buffet stays a paid choice, nobody covered there
    assert not buffet['in_package'] and all(p['unit_price_krw'] for p in buffet['sku_contract']['components'])


@pytest.mark.parametrize("adults,bands,extra", [
    (3, (), [(ADULT, 1, 53000)]),
    (2, ('elementary',), [(CHILD, 1, 36000)]),
])
def test_weekday_club_breakfast_is_the_buffet_with_club_rates(adults, bands, extra):
    offers, _ = morning(THU, adults, bands)
    assert 'CLUB_LOUNGE_BREAKFAST' not in offers
    priced, _ = rows(offers['BREAKFAST_BUFFET'])
    assert priced == [('HC-MENU-119', 2, 0)] + extra


@pytest.mark.parametrize("adults,bands,covered,extra", [
    (2, ('elementary',), 2, [('CHILD_RATE', 'elementary')]),
    (1, ('elementary',), 2, []),                                         # the child is inside the two base persons
    (1, ('elementary', 'preschool'), 2, [('CHILD_FARE_UNKNOWN', 'preschool')]),
    (1, ('preschool', 'secondary'), 2, [('CHILD_FARE_UNKNOWN', 'preschool')]),   # secondary fills the base first
])
def test_base_persons_are_people_filled_from_the_highest_rate(adults, bands, covered, extra):
    from operator_choice.autonomy_v1 import breakfast_policy as BP
    a, _ = actor(minute=480, checkout=False)
    a.sc['date'] = SAT; a.club = True; a.N = adults + len(bands)
    a.vs = dict(a.vs, party_composition=dict(adult_count=adults, children=[dict(child_age_band=b) for b in bands]))
    club = BP.club_breakfast(a)
    assert club['covered_persons'] == covered and club['extra'] == extra and club['over_limit'] == []


def test_lounge_one_adult_one_child_pays_nothing():
    offers, log = morning(SAT, 1, ('elementary',))
    lounge = offers['CLUB_LOUNGE_BREAKFAST']
    assert rows(lounge) == ([('HC-GRAND-LOUNGE-276', 2, 0)], []) and lounge['hc_included']


def test_weekday_club_pair_is_fully_included():
    offers, log = morning(THU, 2)
    assert offers['BREAKFAST_BUFFET']['in_package'] and log['charge']['krw'] == 0


@pytest.mark.parametrize("day", [THU, SAT])
def test_more_extras_than_the_limit_are_not_served_on_the_club_right(day):
    offers, _ = morning(day, 4, ('elementary',))
    blocked = offers['BREAKFAST_BUFFET' if day == THU else 'CLUB_LOUNGE_BREAKFAST']
    assert not blocked['available'] and blocked['status'] == 'CLUB_BREAKFAST_EXTRA_LIMIT_EXCEEDED'


def test_lounge_breakfast_charges_the_extras_into_the_ledger():
    _, log = morning(SAT, 3)
    assert log['loc'] == 'GRAND_CLUB_LOUNGE' and log['charge']['krw'] == 53000
    parts = log['charge']['sku_contract']['components']
    assert [p['price_tier'] for p in parts if p['sku_id'] == ADULT] == ['OFFICIAL']


@pytest.mark.parametrize("day", [THU, SAT])
def test_non_club_breakfast_is_untouched(day):
    offers, _ = morning(day, 2, ('elementary',), club=False)
    assert 'CLUB_LOUNGE_BREAKFAST' not in offers
    priced, _ = rows(offers['BREAKFAST_BUFFET'])
    assert ADULT not in {s for s, _, _ in priced} and CHILD not in {s for s, _, _ in priced}
