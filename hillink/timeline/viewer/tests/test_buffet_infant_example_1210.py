"""The Buffet with a child under 36 months: the free infant row is no menu SKU, so the order example leaves it out and says
the infant is free; explicit_order adds the row back, so the example passes validate_plan as shown and the ledger keeps
the infant at 0 KRW."""
import itertools
import sys
from pathlib import Path

import pytest

TESTS = Path(__file__).resolve().parent
VIEWER = TESTS.parent
sys.path[:0] = [str(TESTS), str(VIEWER), str(VIEWER.parent / "experiments" / "persona_live"), str(VIEWER.parent)]

from test_agent_world_choices import plan  # noqa: E402
from operator_choice.autonomy_v1 import autonomous_agent as A, candidate_services as C, party_orders as PO  # noqa: E402

U36 = 'under_36_months'
INFANT_NOTE = '36개월 미만 유아 무료'
# (building, date, minute): dinner on a Saturday, lunch and breakfast on a Thursday
SLOTS = (('VISTA', '2026-09-26', 960), ('GRAND', '2026-09-24', 720), ('GRAND', '2026-09-24', 450))
KIDS = ((U36,), (U36, 'preschool'), (U36, U36), (U36, 'elementary_lower'))


def space(building, day, t, kids, breakfast_plan='room_only'):
    base = dict(building=building, party_size=2 + len(kids), stay=True, nights=1, club=False, kids=bool(kids), rel='family_kids',
                party_composition=dict(adult_count=2, children=[dict(child_age_band=b) for b in kids]), breakfast_plan=breakfast_plan)
    sc = A.AD.scenario(date=day, event=False, seed=0)
    sc.update(catalog_policy=A.H.POLICY, hybrid_policy=A.POLICY_V18, visit_resolution={'SYNTHETIC_PROFILE_0019C3DB': dict(base, phase='checkin')})
    a = A.AD.Agent('SYNTHETIC_PROFILE_0019C3DB', *A.AD.load_inputs(), sc); w = A.AD.World(sc)
    a.t = t; a.checked_in = True; a.checked_out = False; a.room = A.AD.SP.room(a.B); a.loc = a.room
    a.end = 1440; a.hunger_e = 1.; a.fatigue = 0.; a.food = []
    actions, menus, _, _ = A.action_space(a, w, t)
    return a, actions, menus


def submit(a, actions, menus, key, example):
    return A.validate_plan(a, plan(dict(actions[key], existing_orders=[example])), actions, menus, [])['contract']


def rows(contract):
    return sorted((p['sku_id'], p['billing_quantity'], p['unit_price_krw'], p.get('party_cohort')) for p in contract['components'])


@pytest.mark.parametrize('kids', KIDS)
@pytest.mark.parametrize('building,day,t', SLOTS)
def test_the_example_is_orderable_as_shown_and_the_ledger_keeps_the_free_infant(building, day, t, kids):
    with C.install(day):
        a, actions, menus = space(building, day, t, kids)
        action = actions['meal:THE_BUFFET']
        quote, _ = A.H.orders(a, 'THE_BUFFET', action['start'], action['duration'], action['period'])
        assert all(any(p.get('party_cohort') == 'INFANT' for p in c['components']) for c in quote)   # the quote keeps the row
        for example in action['existing_orders']:
            assert not any(i['sku_id'].endswith('-INFANT') for i in example['items'])
            assert INFANT_NOTE in example.get('price_note', '')
            contract = submit(a, actions, menus, 'meal:THE_BUFFET', example)
            infant = [p for p in contract['components'] if p.get('party_cohort') == 'INFANT']
            assert sum(p['billing_quantity'] for p in infant) == kids.count(U36)
            assert all(p['unit_price_krw'] == 0 and p['price_status'] == 'USER_CONFIRMED_INFANT_FREE' for p in infant)
            assert contract['unit_price_krw'] == example['total_krw']
        assert INFANT_NOTE in action.get('price_note', '')


def test_adults_only_is_the_same_order_as_the_example():
    with C.install('2026-09-26'):
        a, actions, menus = space('VISTA', '2026-09-26', 960, (U36,))
        (example,) = actions['meal:THE_BUFFET']['existing_orders']
        adults = dict(items=[dict(sku_id='HC-MENU-128', quantity=2)], total_krw=396000)
        assert example['items'] == adults['items']
        shown, typed = submit(a, actions, menus, 'meal:THE_BUFFET', example), submit(a, actions, menus, 'meal:THE_BUFFET', adults)
        assert rows(shown) == rows(typed) == [('HC-MENU-128', 2, 198000, None), ('HC-MENU-128-INFANT', 1, 0, 'INFANT')]


def test_without_an_infant_no_example_mentions_one():
    with C.install('2026-09-26'):
        for t in (960, 1140):
            _, actions, _ = space('VISTA', '2026-09-26', t, ('preschool',))
            for action in actions.values():
                assert INFANT_NOTE not in action.get('price_note', '')
                assert all(INFANT_NOTE not in x.get('price_note', '') for x in action.get('existing_orders') or [])


def test_an_unknown_fare_and_a_free_infant_are_both_said_in_that_order():
    with C.install('2026-09-26'):
        _, actions, _ = space('VISTA', '2026-09-26', 960, (U36, 'unknown'))
        for note in [actions['meal:THE_BUFFET']['price_note']] + [x['price_note'] for x in actions['meal:THE_BUFFET']['existing_orders']]:
            assert note.index(A.CHILD_FARE_NOTE) < note.index(INFANT_NOTE), note


EXHAUSTIVE_KIDS = [(b,) for b in PO.BANDS] + [(U36, 'preschool'), (U36, U36), (U36, 'elementary')]


def test_exhaustive_every_meal_example_passes_validate_plan_as_shown():
    """Every meal candidate's example, every band and three mixed parties, three buildings, a weekday and a Saturday,
    a time in each Buffet seating and the evening: submitted as shown, each one passes."""
    failed, checked = [], 0
    for day in ('2026-09-24', '2026-09-26'):
        with C.install(day):
            for building, kids, bp, t in itertools.product(('GRAND', 'VISTA', 'DOUGLAS'), EXHAUSTIVE_KIDS,
                                                         ('room_only', 'breakfast_included'), (450, 720, 960, 1140, 1320)):
                if building == 'DOUGLAS' and bp == 'breakfast_included':
                    continue
                a, actions, menus = space(building, day, t, kids, bp)
                for key, action in actions.items():
                    for example in action.get('existing_orders') or []:
                        checked += 1
                        try:
                            submit(a, actions, menus, key, example)
                        except ValueError as e:
                            failed.append((day, building, kids, bp, t, key, example['items'], str(e)))
    assert checked > 10000 and failed == [], failed[:5]
