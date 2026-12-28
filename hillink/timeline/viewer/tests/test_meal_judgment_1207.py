"""12/7 team decision: an order is a meal, a snack or not judged by its component roles, never by the clock
or the venue. The judgment fills meal slots and, since V3 (12/7), sets the intake (meal_fraction)."""
import pytest
from test_agent_world_choices import actor, plan
from operator_choice.autonomy_v1 import autonomous_agent as A, candidate_services as C, hotel_catalog as H, ledger as LG


def judge(*parts):
    return H.meal_judgment(dict(components=[dict(sku_id=s, role=r) for s, r in parts]))


def test_roles_decide_meal_snack_or_not_judged():
    assert judge(('X', 'MAIN')) == 'MEAL'
    assert judge(('X', 'MAIN'), ('Y', 'DRINK')) == 'MEAL'            # a drink with a meal stays a meal
    assert judge(('X', 'GROUP_RESERVATION')) == 'MEAL'
    assert judge(('X', 'DRINK')) == judge(('X', 'SNACK'), ('Y', 'ADDON')) == 'SNACK'
    for sku in ('HC-MENU-199', 'HC-MENU-206', 'HC-MENU-207'):         # role MAIN, but not a meal
        assert judge((sku, 'MAIN'), ('Y', 'DRINK')) == 'SNACK'
    assert judge(('X', 'TAKEAWAY')) == judge(('X', 'LEGACY_BASKET')) == 'NOT_JUDGED'   # nothing left to decide
    assert judge(('X', 'LEGACY_BASKET'), ('Y', 'SNACK')) == judge(('X', 'TAKEAWAY'), ('Y', 'DRINK')) == 'SNACK'   # 12/7 option B
    assert judge(('X', 'TAKEAWAY'), ('Y', 'MAIN')) == 'MEAL'
    for role in ('SHARED_DISH', 'COURSE', 'SET'):                       # meal roles, alone and mixed
        assert judge(('X', role)) == judge(('X', role), ('Y', 'DRINK')) == judge(('X', role), ('Y', 'SNACK')) == 'MEAL'
    assert judge(('X', 'SIDE')) == judge(('X', 'CHILD_COMPONENT')) == 'NOT_JUDGED'   # a dependent part alone
    assert judge(('X', 'SIDE'), ('Y', 'DRINK')) == 'SNACK' and judge(('X', 'SIDE'), ('Y', 'SHARED_DISH')) == 'MEAL'
    with pytest.raises(ValueError, match='MEAL_JUDGMENT_ROLE_UNKNOWN'):
        judge(('X', 'ROOM'))


def test_record_meal_fills_a_slot_only_for_a_meal():
    a, _ = actor(minute=720, checkout=False)
    a.meals['lunch'] = False; a.meal_log = []
    assert LG.record_meal(a, 'X', 'meal', '식사', 720, .3, 'SNACK') is None and not a.meals['lunch']
    assert LG.record_meal(a, 'X', 'meal', '식사', 720, .3, 'NOT_JUDGED') is None and not a.meals['lunch']
    assert LG.record_meal(a, 'X', 'meal', '식사', 720, 1, 'MEAL') == 'lunch' and a.meals['lunch']


def test_order_without_a_contract_keeps_the_clock_slot():
    a, _ = actor(minute=1080, checkout=False)
    a.meals['dinner'] = False; a.meal_log = []
    assert LG.record_meal(a, 'X', 'meal', '식사', 1080, .3) == 'dinner' and a.meals['dinner']


def m4_slot(service_period, t, *parts):
    from operator_choice.autonomy_v1.m4_meal import catalog_intake_slot
    c = dict(sku_id='ORDER', service_period=service_period, components=[dict(sku_id=s, role=r) for s, r in parts])
    return catalog_intake_slot(dict(hc_contract=True, sku_contract=c, food=dict(meal_fraction=1)),
                               dict(t=t, charge=dict(status='유료', sku_contract=c)))


def test_m4_fallback_uses_the_common_judgment_at_the_ledger_gap():
    # 16:00-16:29 has no ledger meal slot, so M4 falls back on the order itself.
    for role in ('SHARED_DISH', 'COURSE', 'SET', 'GROUP_RESERVATION', 'MAIN'):
        assert m4_slot('dinner', '16:10', ('X', role)) == 'dinner', role
    assert m4_slot('snack', '16:10', ('HC-LP-SANDWICH', 'MAIN')) == 'dinner'     # a meal from a snack menu is never 'snack'
    assert m4_slot('dinner', '16:10', ('HC-MENU-199', 'MAIN')) == 'snack'
    assert m4_slot('dinner', '16:10', ('X', 'DRINK')) == 'snack'
    assert m4_slot('dinner', '16:10', ('X', 'TAKEAWAY')) is None


def test_m4_never_names_a_snack_a_meal():
    from operator_choice.autonomy_v1.m4_meal import meal_role, absolute_minute
    first = dict(event_id='a', date='2026-10-24', meal_slot='snack', fraction=.3, start_minute=900, end_absolute=absolute_minute('2026-10-24', 930))
    second = dict(first, event_id='b', fraction=1, start_minute=960)
    assert meal_role([first], first) == meal_role([first, second], second) == 'SNACK'


def test_pavilion_coffee_at_lunch_is_a_snack_that_still_lowers_hunger():
    a, w = actor(minute=720, checkout=False)
    a.food = []; a.meals['lunch'] = False; a.meal_log = []; a.hunger_e = 1.0
    with C.install(a.sc['date']):
        choices, menus, _, offers = A.action_space(a, w, a.t)
        action = choices['meal:THE_PAVILION']
        drink = next(p for p in menus['meal:THE_PAVILION'] if p['role'] == 'DRINK')
        order = dict(items=[dict(sku_id=drink['sku_id'], quantity=a.N)], total_krw=drink['unit_price_krw'] * a.N)
        checked = A.validate_plan(a, plan(dict(action, existing_orders=[order])), choices, menus, [])
        assert action['period'] == 'lunch' and H.meal_judgment(checked['contract']) == 'SNACK'
        o = A.HR.offer(a, checked['contract'], checked['start'], checked['duration'], offers)
        A.AD.engine_do(a, dict(chosen=o['id'], starts=A.AD.mh(checked['start']), ends=A.AD.mh(checked['start'] + checked['duration']),
                               reasons=[], terms=[], rejected=[], score=0, total=None, stage='EXECUTE'), dict(offers, offers=[o]), a.t)
        A.settle_meal(a, checked['start'], 'lunch', o['food']['meal_fraction'], 1.0)
    rec = next(x for x in reversed(a.log) if x.get('domain') == '식사')
    assert rec['meal_judgment'] == 'SNACK' and 'meal_slot' not in rec
    assert not a.meals['lunch'] and a.meal_log == []
    assert a.hunger_e == pytest.approx(1.0 - o['food']['meal_fraction']) and o['food']['meal_fraction'] > 0


def offer_fraction(*items, n=2):
    # Same steps as validate_plan: compose, then the basket metadata, then the executable offer.
    from types import SimpleNamespace as NS
    from unittest.mock import patch
    from operator_choice.autonomy_v1 import meal_basket as MB
    a = NS(N=n, C={}, sc={'date': '2026-09-10'}, hunger_e=1, meal_log=[])
    c = MB.metadata(H.compose([H.component(H.BY[s], q, a) for s, q in items], a, 'dinner'), a)
    with patch.dict(A.HR.AD.ENGINE_LOC, {}), patch.dict(A.HR.AD.ENGINE_DOMAIN, {}), patch.dict(A.HR.AD.VENUE_KO, {}):
        return A.HR.offer(a, c, 1080, 60, {'offers': []})['food']['meal_fraction']


def test_meal_fraction_follows_the_judgment_not_the_first_item():
    # 12/7 (V3): MEAL = basket fraction (1 when unknown), SNACK = .3, NOT_JUDGED = 0, whatever the item order.
    burger, coffee = 'HC-PDF-THE_PAVILION-BURGER', 'HC-MENU-205'
    assert offer_fraction((coffee, 2), (burger, 2)) == offer_fraction((burger, 2), (coffee, 2)) == 1
    assert offer_fraction((coffee, 2)) == .3
    assert offer_fraction((burger, 1)) == offer_fraction((coffee, 1), (burger, 1)) == .5   # the basket value, not a default 1
    assert offer_fraction(('HC-PKG-FIRE-FAIR', 1)) == 0                                     # decision 2: pickup, nothing eaten
    assert offer_fraction(('HC-GRAND-LOUNGE-278', 2)) == offer_fraction(('HC-DOUGLAS-274', 2)) == .3   # lounge snacks: roles, not venue
    for sku in ('HC-MENU-199', 'HC-MENU-206', 'HC-MENU-207', 'HC-MENU-216'):   # role MAIN in the catalogue, not a meal
        assert offer_fraction((sku, 1)) == offer_fraction((sku, 1), (coffee, 1) if sku != 'HC-MENU-216' else ('HC-MENU-209', 1)) == .3, sku


def test_catalogue_main_that_is_not_a_main_dish():
    from operator_choice.autonomy_v1 import meal_basket as MB
    assert judge(('HC-PKG-FIRE-FAIR', 'MAIN')) == 'NOT_JUDGED'                 # takeaway pickup: eating it is not modelled
    assert judge(('HC-PKG-FIRE-FAIR', 'MAIN'), ('Y', 'SNACK')) == 'SNACK'
    assert judge(('HC-MENU-216', 'MAIN')) == 'SNACK'                           # bottle set is a drink order
    for sku in ('HC-MENU-199', 'HC-MENU-206', 'HC-MENU-207', 'HC-MENU-216', 'HC-PKG-FIRE-FAIR'):
        assert MB.servings(H.BY[sku]) == 0, sku                                 # the model's menu shows no meal portion


def test_low_hunger_never_reports_dinner_already_eaten_to_the_model():
    # V4: the model path does not drop food by the numeric hunger; delivery is excluded as not connected.
    a, w = actor(minute=1080, checkout=False)      # 18:00 on the check-in day, dinner not eaten
    a.food = []; a.meals['lunch'] = False; a.meal_log = []; a.hunger_e = .1
    with C.install(a.sc['date']):
        _, _, excluded, _ = A.action_space(a, w, a.t)
    assert [e['reasons'] for e in excluded if e['action_id'] == 'EXTERNAL_DELIVERY'] == [['NONCATALOG_PURCHASE_QUOTE_NOT_CONNECTED']]


def test_checkout_day_shows_the_real_end_before_checkout():
    # V6 (12/7): before checkout the model sees the post-checkout limit and the checkout time, not the 23:00 cap.
    a, _ = actor(minute=480, checkout=True)
    a.checked_out = False; a.room = 'GRAND_ROOM'; a.end = 1380
    end = A.AD.post_checkout_end(a)
    assert end in (840, 930) and a.end == 1380                       # the executor's cap is unchanged
    shown = A.today_remaining(a, a.t, {})
    assert (shown['day_end'], shown['minutes_left']) == (A.AD.mh(end), end - a.t)
    assert A.visible_end(a) == dict(day_end=A.AD.mh(end), checkout_by='11:00')
    a.checked_out = True; a.end = end
    assert A.visible_end(a) == dict(day_end=A.AD.mh(end))


def test_no_fixed_bedtime_on_the_model_path(monkeypatch):
    # P1 (12/7): at 22:40 a staying guest on the model path still chooses; the rule path keeps its 22:30 bedtime.
    for active in (True, False):
        a, w = actor(minute=1360, checkout=False)
        calls = []
        monkeypatch.setattr(A, 'active', lambda _a, active=active: active)
        monkeypatch.setattr(A, 'step', lambda *args: calls.append(args) or True)
        A.AD.decide(a, w)
        slept = any(x['act'] == 'sleep' for x in a.log)
        assert (bool(calls), slept) == ((True, False) if active else (False, True))
