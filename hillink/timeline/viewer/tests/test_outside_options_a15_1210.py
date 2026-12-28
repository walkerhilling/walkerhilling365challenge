"""A15: options outside the hotel (outside dinner, Hangang walk, Achasan walk) - engine feasibility, execution and ledger rows."""
import copy
import sys
from pathlib import Path

import pytest

TESTS = Path(__file__).resolve().parent
VIEWER = TESTS.parent
sys.path[:0] = [str(TESTS), str(VIEWER), str(VIEWER.parent / "experiments" / "persona_live"), str(VIEWER.parent)]

from test_agent_world_choices import actor, plan  # noqa: E402
from operator_choice.autonomy_v1 import autonomous_agent as A  # noqa: E402
from operator_choice.operator_world_v1_1 import declared_assumptions as DA  # noqa: E402

AD, LG, SP = A.AD, A.AD.LG, A.AD.SP
TRAVEL = SP.travel_min('GRAND_ROOM', 'HOTEL_GATE')   # 10: the guest leaves the gate at t + TRAVEL


def guest(minute):
    a, w = actor(minute, checkout=False)
    a.end = 1440
    return a, w


def check(minute, code):
    a, w = guest(minute)
    p = copy.copy(a); p._world_contract_only = True   # as action_space asks
    why = {}
    return AD.plan_ok(p, code, minute, w, why), why.get(code)


def test_declared_options_are_the_planner_activities():
    out = DA.value('OUTSIDE_OPTIONS')
    assert SP.OUTSIDE == ['outside_dinner', 'outside_walk_hangang', 'outside_walk_achasan'] == list(out)
    for code, v in out.items():
        name, locf, kind, dur, adult, spend = SP.ACT[code]
        assert locf('VISTA') == locf('GRAND') == 'HOTEL_GATE' and dur == v['minutes'] + v['gate_round_trip_min']
        assert not adult and not spend
    assert SP.ACT['outside_dinner'][2] in AD.FOOD_KINDS and AD.PLAN_DOMAIN[SP.ACT['outside_dinner'][2]] == '식사'
    assert AD.PLAN_DOMAIN[SP.ACT['outside_walk_achasan'][2]] == '산책'


@pytest.mark.parametrize("code,first,last", [
    ('outside_dinner', 1020, 1440 - 110),        # 17:00 at the gate .. back by 24:00
    ('outside_walk_hangang', 300, 1440 - 75),    # 05:00 .. back by 24:00
    ('outside_walk_achasan', 360, 1080 - 135),   # 06:00 .. back at the gate by 18:00
])
def test_window_bounds_where_the_guest_leaves_and_returns_to_the_gate(code, first, last):
    for leave_at, ok in ((first - 1, False), (first, True), (last, True), (last + 1, False)):
        loc, why = check(leave_at - TRAVEL, code)
        assert (loc == 'HOTEL_GATE') is ok, (code, leave_at, why)
        if not ok:
            # the option's own window answers first, also past 24:00 where the gate's 00:00~24:00 window would
            assert why == 'OUTSIDE_OPTION_TIME_WINDOW'


@pytest.mark.parametrize("code", ['lunch_outside', *SP.OUTSIDE])
def test_ledger_row_is_no_hotel_purchase_with_unknown_outside_spend(code):
    a, _ = guest(700)
    ch = LG.charge(a, code, SP.ACT[code][2], 'HOTEL_GATE')
    assert ch['status'] == '구매 없음' and ch['krw'] == 0
    assert ch['external_spend'] == dict(amount_krw=None, status='EXTERNAL_AMOUNT_UNKNOWN', hotel_revenue_krw=0)
    assert 'lunch_outside' not in LG.PLAN_PRICE   # no price is borrowed for an outside meal


def execute(minute, code):
    a, w = guest(minute)
    loc, why = check(minute, code)
    assert loc, why
    action = dict(action_id=code, label=SP.ACT[code][0], kind='ACTIVITY', location=loc, start=minute + TRAVEL,
                  duration=SP.ACT[code][3], execution='PLAN', items=[], order_total_krw=0)
    spent, hunger = a.spent, a.hunger_e
    A._execute(a, w, minute, action, plan(action), dict(attempts=[dict(provider=dict(execution='SYNTHETIC_TEST'))]), w)
    rec = next(x for x in reversed(a.log) if x['act'] == code)
    move = a.log[a.log.index(rec) - 1]
    return a, rec, move, spent, hunger


def test_outside_dinner_trajectory_and_ledger():
    a, rec, move, spent, hunger = execute(1010, 'outside_dinner')
    assert (move['act'], move['loc_from'], move['loc'], move['t'], move['e']) == ('move', 'GRAND_ROOM', 'HOTEL_GATE', '16:50', '17:00')
    assert (rec['loc'], rec['t'], rec['e'], rec['domain']) == ('HOTEL_GATE', '17:00', '18:50', '식사')
    assert rec['meal_slot'] == 'dinner' and a.meals['dinner']
    assert rec['charge']['status'] == '구매 없음' and rec['charge']['external_spend']['amount_krw'] is None
    assert a.spent == spent and a.hunger_e == hunger   # hunger handled as for lunch_outside on the PLAN path
    assert a.charges[-1]['act'] == 'outside_dinner' and a.charges[-1]['krw'] == 0


def test_achasan_walk_trajectory_and_ledger():
    a, rec, move, spent, _ = execute(600, 'outside_walk_achasan')
    assert (move['loc'], move['t'], move['e']) == ('HOTEL_GATE', '10:00', '10:10')
    assert (rec['loc'], rec['t'], rec['e'], rec['domain']) == ('HOTEL_GATE', '10:10', '12:25', '산책')
    assert 'meal_slot' not in rec and not a.meals['lunch']
    assert rec['charge']['status'] == '구매 없음' and rec['charge']['external_spend']['status'] == 'EXTERNAL_AMOUNT_UNKNOWN'
    assert a.spent == spent and a.t == 745
