"""A05: an executed meal fills the slot H.meal_slot gives from the judge's meal kind and the day's resolved meals."""
import pytest
from test_agent_world_choices import actor, plan
from operator_choice.autonomy_v1 import autonomous_agent as A, candidate_services as C

SANDWICH = 'HC-LP-SANDWICH'   # a MEAL contract by its component roles


def eat(minute, lunch_done, kind):
    a, w = actor(minute, False); a.end = 1440; a.food = []; a.meals.update(lunch=lunch_done, dinner=False)
    with C.install(a.sc['date']):
        actions, menus, _, world = A.action_space(a, w, a.t)
        chosen = dict(actions['meal:LE_PASSAGE'])
        unit = next(p for p in menus['meal:LE_PASSAGE'] if p['sku_id'] == SANDWICH)['unit_price_krw']
        chosen['existing_orders'] = [dict(items=[dict(sku_id=SANDWICH, quantity=1)], total_krw=unit)]
        p = plan(chosen); p['meal_assessment']['kind'] = kind
        A._execute(a, w, a.t, A.validate_plan(a, p, actions, menus, []), p, dict(attempts=[dict(provider=dict(execution='SYNTHETIC_TEST'))]), world)
    return a, a.log[-1]


@pytest.mark.parametrize('lunch_done,slot', [(False, 'lunch'), (True, 'dinner')])
def test_a_1621_meal_is_lunch_only_while_lunch_is_open(lunch_done, slot):
    a, rec = eat(16 * 60 + 21, lunch_done, 'FULL_MEAL')
    assert rec['meal_judgment'] == 'MEAL' and rec['meal_slot'] == slot and a.meals[slot]
    assert [x['slot'] for x in a.meal_log if x.get('size') != 'skip'] == [slot]
    assert a.meals['dinner'] is (slot == 'dinner')


@pytest.mark.parametrize('kind', ['SNACK', 'BEVERAGE'])
def test_a_snack_kind_takes_back_the_engine_clock_slot(kind):
    a, rec = eat(12 * 60, False, kind)
    assert rec['meal_judgment'] == 'MEAL' and 'meal_slot' not in rec
    assert not a.meals['lunch'] and not [x for x in a.meal_log if x.get('size') != 'skip']
