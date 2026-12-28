"""12/8 main-run decisions (A1~A3).

A1  Only an order judged MEAL closes meal venues for 90 minutes. A snack or drink still blocks the same venue for
    240 minutes and still lowers hunger; it no longer hides every restaurant.
A2  Going home (leave_visit) closes the rest of the visit like end_day_in_room closes the day, so it gets the same
    remaining-options review: rejected once with the open options named, then free. No dinner branch: a guest who
    goes home eats dinner at home. Tired, or nothing but rest left: it stands at once.
A3  Snack venues get the same wait-then-use plan as restaurants, and both wait at most 90 minutes (was 180; the 12/6
    pilot never chose a wait over 73 minutes). A staying guest on the model path may stay out until 24:00, the bar's
    official close (LUX_BAR 20:00~23:59); day visitors and the rule path keep 23:00.
A4  Profile rules that bypass the model (rest limit, day-2 wake, post-checkout limit) are kept as live-policy behavior and
    recorded on every customer's output, so the analysis can report them; they are not added to the model input.
"""
import pytest
from test_day_end_review_1105 import agent, actions as day_actions, plan as end_plan
from test_agent_world_choices import actor, plan
from operator_choice.autonomy_v1 import autonomous_agent as A, candidate_services as C

SOBORO = 'HC-COL-20261207-LE_PASSAGE-SOBORO'


def run(a, w, key, sku=None, q=1):
    with C.install(a.sc['date']):
        actions, menus, _, world = A.action_space(a, w, a.t)
        chosen = dict(actions[key])
        if sku:
            unit = next(p for p in menus[key] if p['sku_id'] == sku)['unit_price_krw']
            chosen['existing_orders'] = [dict(items=[dict(sku_id=sku, quantity=q)], total_krw=q * unit)]
        p = plan(chosen)
        selected = A.validate_plan(a, p, actions, menus, [])
        A._execute(a, w, a.t, selected, p, dict(attempts=[dict(provider=dict(execution='SYNTHETIC_TEST'))]), world)
    return a.log[-1]


def test_snack_does_not_close_other_restaurants():
    a, w = actor(minute=900, checkout=False)
    a.food = []; a.meals.update(lunch=True)
    rec = run(a, w, 'meal:LE_PASSAGE', SOBORO, 2)
    assert rec['meal_judgment'] == 'SNACK' and 'meal_slot' not in rec
    later = a.t + 30
    assert 'RECENT_MEAL' not in A.AD.meal_revisit_reasons(a, later, 'MOEGI')
    assert A.AD.meal_revisit_reasons(a, later, 'LE_PASSAGE') == ['SAME_VENUE_RECENT_MEAL']


def test_not_judged_order_does_not_close_restaurants_either(monkeypatch):
    monkeypatch.setattr(A.H, 'meal_judgment', lambda contract: 'NOT_JUDGED')   # e.g. a takeaway-only basket
    a, w = actor(minute=900, checkout=False)
    a.food = []; a.meals.update(lunch=True)
    assert run(a, w, 'meal:LE_PASSAGE', SOBORO, 2)['meal_judgment'] == 'NOT_JUDGED'
    assert 'RECENT_MEAL' not in A.AD.meal_revisit_reasons(a, a.t + 30, 'MOEGI')


def test_meal_still_closes_restaurants_for_90_minutes():
    a, w = actor(minute=720, checkout=False)
    a.food = []; a.meals.update(lunch=False)
    rec = run(a, w, 'meal:PIZZA_HILL')
    assert rec['meal_judgment'] == 'MEAL'
    assert 'RECENT_MEAL' in A.AD.meal_revisit_reasons(a, a.t + 30, 'MOEGI')


def leave_actions(meal=True, activity=True):
    out = {k: v for k, v in day_actions(meal, activity).items() if k != 'end_day_in_room'}
    out['leave_visit'] = dict(action_id='leave_visit', execution='LEAVE', location='HOTEL_GATE', start=1115, duration=15,
                              items=[], order_total_krw=0)
    return out


def day_visitor(**over):
    return agent(**dict(dict(stay=False, checked_in=False, room=None, phase='visit', loc='VISTA_LOBBY'), **over))


@pytest.mark.parametrize('case', ['options_left', 'tired', 'only_rest_left'])
def test_leaving_runs_on_the_first_attempt(case):
    # A04: going home is chosen like any other candidate, with no review.
    a = day_visitor(); acts = leave_actions()
    if case == 'tired': a.fatigue = 0.9 * a.rest_limit
    if case == 'only_rest_left': acts = leave_actions(meal=False, activity=False)
    assert A.validate_plan(a, end_plan(action_id='leave_visit'), acts, {}, [])['execution'] == 'LEAVE'


def test_skipping_lunch_or_eating_outside_is_not_left_to_do():
    a = day_visitor(); acts = leave_actions(meal=False, activity=False)
    for key in ('lunch_skip', 'lunch_outside'):   # written out: an emptied constant must fail here
        acts[key] = dict(action_id=key, execution='PLAN', location='HOTEL_GATE', start=1115, duration=30, items=[], order_total_krw=0)
    assert A.validate_plan(a, end_plan(action_id='leave_visit'), acts, {}, [])['execution'] == 'LEAVE'


def test_leaving_after_checkout_runs_on_the_first_attempt():
    a = agent(checked_out=True, phase='checkout', room=None, loc='VISTA_LOBBY', meal_log=[dict(slot='dinner', size='full')])
    assert A.validate_plan(a, end_plan(action_id='leave_visit'), leave_actions(), {}, [])['execution'] == 'LEAVE'


def offered(minute, food=(), loc=None):
    a, w = actor(minute=minute, checkout=False)
    a.food = list(food); a.meals.update(lunch=True)
    if loc: a.loc = loc
    with C.install(a.sc['date']):
        actions, _, excluded, _ = A.action_space(a, w, a.t)
    return a, actions, excluded


def test_bar_can_be_planned_with_a_wait_before_it_opens():
    a, actions, _ = offered(1150, [(1110, 'MYONGWOLGWAN')])        # dinner ended 18:30, now 19:10
    bar = actions['meal:LUX_BAR']
    assert bar['period'] == 'snack' and bar['wait']['location'] == a.room
    assert A.AD.mh(bar['start']) == '20:00'


def test_wait_cap_is_90_minutes_for_restaurants_and_the_bar():
    for minute in range(900, 1200, 10):
        a, actions, excluded = offered(minute)
        for key in ('meal:LUX_BAR', 'meal:MOEGI'):
            row = actions.get(key)
            if row and row.get('wait'):
                assert row['wait']['end'] - row['wait']['start'] <= A.MEAL_WAIT_MAX_MIN == 90, (minute, key)
        far = [x for x in excluded if x['action_id'] == 'meal:LUX_BAR' and 'SERVICE_NOT_OPEN_YET' in x['reasons']]
        if 1020 <= minute < 1200 - 90 - 15:
            assert far and 'meal:LUX_BAR' not in actions, minute


def end_cap(monkeypatch, stay, autonomous):
    if autonomous: monkeypatch.setenv('HILLINK_AUTONOMOUS_AGENT', '1')
    else: monkeypatch.delenv('HILLINK_AUTONOMOUS_AGENT', raising=False)
    sc = A.AD.scenario(date='2026-09-10', event=False, seed=0)
    sc.update(catalog_policy=A.H.POLICY, hybrid_policy=A.POLICY_V18,
              visit_override={'SYNTHETIC_PROFILE_0019C3DB': dict(stay=True, building='GRAND', phase='checkin', party_size=2) if stay else dict(stay=False, party_size=2)})
    a = A.AD.Agent('SYNTHETIC_PROFILE_0019C3DB', *A.AD.load_inputs(), sc)
    return a.stay, A.AD.mh(a.end), a.visit_e['end']


def test_staying_guest_on_the_model_path_may_stay_out_until_midnight(monkeypatch):
    assert end_cap(monkeypatch, True, True) == (True, '24:00', '24:00')
    assert end_cap(monkeypatch, False, True) == (False, '23:00', '23:00')
    assert end_cap(monkeypatch, True, False) == (True, '23:00', '23:00')     # rule path: M4 research reference


def test_profile_rules_are_recorded_on_the_output():
    a, _ = actor(minute=900, checkout=False)
    hits = a.P['fact_hits']
    a.P['fact_hits'] = {h: ids for h, ids in hits.items() if h not in A.AD.PROFILE_RULE_HITS}   # real shape: {code: [fact ids]}
    rules = A.AD.finish(a)['profile_rules']
    assert {k: rules[k] for k in ('rest_limit', 'day2_wake', 'post_checkout_end', 'fact_hits')} == dict(
        rest_limit=a.rest_limit, day2_wake='07:30', post_checkout_end='14:00', fact_hits=[])
    a.P['fact_hits'] = dict(a.P['fact_hits'], late=['F-LATE'], linger=['F-LINGER'])
    rules = A.AD.finish(a)['profile_rules']
    assert (rules['day2_wake'], rules['post_checkout_end'], rules['fact_hits']) == ('08:30', '15:30', ['late', 'linger'])
    assert rules['fact_ids'] == {'late': ['F-LATE'], 'linger': ['F-LINGER']}


def test_wake_and_checkout_rules_are_not_recorded_for_a_day_visit():
    a, _ = actor(minute=900, checkout=False)
    a.stay = False
    rules = A.AD.finish(a)['profile_rules']
    assert rules['day2_wake'] is None and rules['post_checkout_end'] is None and rules['rest_limit'] == a.rest_limit
