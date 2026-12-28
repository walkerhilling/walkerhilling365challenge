"""12/8 V7~V9: a room/package benefit that covers only part of the party.

V7  the included share is not a discounted sale (no discount, no scenario price label), the unknown-fare child
    survives the split, and existing_orders shows what validate_plan accepts (one row per SKU, pre-benefit total).
V8  an unknown-fare child is added only where the per-person order has not already seated the whole party.
V9  a fully included order carries no '금액 미확인' child row or note.
"""
from test_agent_world_choices import actor, plan
from operator_choice.autonomy_v1 import autonomous_agent as A, candidate_services as C, hotel_runtime as HR

H = A.H
DINNER = 'HC-MENU-127'   # buffet adult dinner; room HC-MENU-026 includes two adults on check-in day


def dinner_guest(discount=0, band=None, kids=False, n=3):
    a, w = actor(minute=1050, checkout=False)
    a.food = []; a.N = n
    if band:
        a.C['kids'] = True
        a.vs = dict(a.vs, party_composition=dict(adult_count=2, children=[dict(child_age_band=band)]))
    if kids:
        a.C['kids'] = True
    o = a.sc.setdefault('catalog_options', {})
    o.setdefault('room_products', {})[a.pid] = 'HC-MENU-026'
    if discount:
        o['discount_percent'] = {DINNER: discount}
    return a, w


def space(a, w):
    with C.install(a.sc['date']):
        return A.action_space(a, w, a.t)


def checked(a, choices, menus, action):
    with C.install(a.sc['date']):
        return A.validate_plan(a, plan(action), choices, menus, [])['contract']


def test_discounted_dinner_with_partial_room_benefit_stays_a_candidate():
    a, w = dinner_guest(discount=20)
    choices, menus, _, _ = space(a, w)
    buffet = choices['meal:THE_BUFFET']
    unit = next(p for p in menus['meal:THE_BUFFET'] if p['sku_id'] == DINNER)['unit_price_krw']
    regular = H.BY[DINNER]['unit_price_krw']
    assert unit == round(regular * .8)
    # One row per SKU and the total the plan must quote (validate_plan rejects duplicate SKUs).
    assert buffet['existing_orders'] == [dict(items=[dict(sku_id=DINNER, quantity=3)], total_krw=3 * unit,
                                              included_benefit=dict(covered_people=2, payable_krw=unit, basis=A.INCLUDED_BENEFIT_BASIS))]
    c = checked(a, choices, menus, buffet)
    free = [p for p in c['components'] if p['unit_price_krw'] == 0]
    paid = [p for p in c['components'] if p['unit_price_krw']]
    assert sum(p['billing_quantity'] for p in free) == 2 and sum(p['billing_quantity'] for p in paid) == 1
    assert c['unit_price_krw'] == unit
    assert c['hotel_entitlement_key'] == 'HC_ROOM_DINNER_' + a.sc['date'] and c['benefit_coverage_people'] == 2
    assert c['discount_krw'] == regular - unit   # only the sold seat carries the discount
    for p in free:
        assert p['discount_krw'] == 0 and 'price_trace' not in p
        assert (p['price_tier'], p['price_status']) == (H.BY[DINNER]['price_tier'], H.BY[DINNER]['price_status'])
        assert p['original_list_unit_price_krw'] == unit
    assert paid[0]['price_status'] == 'OPERATOR_DISCOUNT_SCENARIO_NOT_CONFIRMED'


def test_unknown_child_survives_the_partial_benefit():
    a, w = dinner_guest(band='unknown')
    choices, menus, _, _ = space(a, w)
    buffet = choices['meal:THE_BUFFET']
    unit = H.BY[DINNER]['unit_price_krw']
    assert buffet['price_note'] == A.CHILD_FARE_NOTE
    assert buffet['existing_orders'][0]['items'] == [dict(sku_id=DINNER, quantity=2)]
    assert buffet['existing_orders'][0]['total_krw'] == 2 * unit
    assert buffet['existing_orders'][0]['price_note'] == A.CHILD_FARE_NOTE
    c = checked(a, choices, menus, buffet)
    assert c['unit_price_krw'] == 0 and c['price_complete'] is False
    assert c['hotel_entitlement_key'] == 'HC_ROOM_DINNER_' + a.sc['date'] and c['benefit_coverage_people'] == 2
    [child] = c['unpriced_components']
    assert child['unit_price_krw'] is None


def test_unknown_child_is_not_added_beyond_the_party():
    a, w = dinner_guest(kids=True)          # no party_composition: legacy split 2 adults + 1 unknown child
    a.sc['catalog_options']['room_products'] = {}
    choices, menus, _, _ = space(a, w)
    buffet = dict(choices['meal:THE_BUFFET'])
    unit = H.BY[DINNER]['unit_price_krw']
    three = dict(buffet, existing_orders=[dict(items=[dict(sku_id=DINNER, quantity=3)], total_krw=3 * unit)])
    c = checked(a, choices, menus, three)
    assert c['unpriced_components'] == [] and c['price_complete'] is True
    two = dict(buffet, existing_orders=[dict(items=[dict(sku_id=DINNER, quantity=2)], total_krw=2 * unit)])
    c = checked(a, choices, menus, two)
    assert sum(p['billing_quantity'] for p in c['unpriced_components']) == 1


def test_fully_included_order_has_no_unknown_child_row_or_note(monkeypatch):
    # 12/8 B1: '성인 2인' no longer covers a child, so a benefit worded without an age ('2인') stands in here.
    monkeypatch.setitem(H.BY, 'HC-MENU-026', dict(H.BY['HC-MENU-026'], source_unit='1박 · 2인'))
    a, w = dinner_guest(band='unknown', n=2)   # room covers two; the party is two (adult + child)
    a.vs['party_composition'] = dict(adult_count=1, children=[dict(child_age_band='unknown')])
    choices, menus, _, _ = space(a, w)
    buffet = choices['meal:THE_BUFFET']
    assert 'price_note' not in buffet and 'price_note' not in buffet['existing_orders'][0]
    c = checked(a, choices, menus, buffet)
    assert c.get('hc_included') is True and c['unpriced_components']
    out = H.charge(c, included=True)
    assert out['krw'] == 0 and out['price_complete'] is True
    assert out['sku_contract']['unpriced_components'] == [] and out['sku_contract']['price_complete'] is True
    assert '미확인' not in out['basis']


def test_included_share_is_the_one_split_rule():
    a, _ = dinner_guest(discount=20)
    p = H.component(H.BY[DINNER], 3, a)
    assert p['price_trace'] and p['discount_krw']
    free = H.included_share(p, 2, 'KEY', price_status='ROOM_CONTRACT_INCLUDED_NOT_NEW_SALE')
    assert free['billing_quantity'] == 2 and free['unit_price_krw'] == 0 and free['included_benefit'] == 'KEY'
    assert free['discount_krw'] == 0 and 'price_trace' not in free and free['original_list_unit_price_krw'] == p['unit_price_krw']
    assert free['price_tier'] == H.BY[DINNER]['price_tier'] and free['price_status'] == 'ROOM_CONTRACT_INCLUDED_NOT_NEW_SALE'
    assert p['price_trace'] and p['billing_quantity'] == 3          # the source part is untouched
    plain = H.component(H.BY[DINNER], 3, dinner_guest()[0])
    assert H.included_share(plain, 1, 'KEY') == dict(plain, billing_quantity=1, original_list_unit_price_krw=plain['unit_price_krw'],
                                                     unit_price_krw=0, included_benefit='KEY')


def test_free_share_of_a_scenario_product_stays_orderable(monkeypatch):
    sku = 'HC-SCN-TEST'
    base = dict(H.BY[DINNER], sku_id=sku, price_tier='SIMULATION_ASSUMPTION', price_status='SCENARIO_ASSUMED_PRODUCT')
    monkeypatch.setitem(H.BY, sku, base)
    monkeypatch.setattr(H, 'SCENARIO_SKUS', H.SCENARIO_SKUS | {sku})
    sold = dict(base, billing_quantity=1)
    assert A.price_contract_reasons(dict(components=[sold])) == []
    assert A.price_contract_reasons(dict(components=[H.included_share(sold, 1, 'KEY'), sold])) == []
    assert A.price_contract_reasons(dict(components=[dict(sold, unit_price_krw=0)])) == ['SCENARIO_PRODUCT_UNREGISTERED_OR_PRICE_CHANGED']


def test_infant_takes_no_seat_at_a_per_person_venue():
    a, w = actor(minute=720, checkout=False)
    a.food = []; a.N = 4; a.C['kids'] = True
    a.vs = dict(a.vs, party_composition=dict(adult_count=2, children=[dict(child_age_band='under_36_months'), dict(child_age_band='unknown')]))
    choices, menus, _, _ = space(a, w)
    unit = next(p for p in menus['meal:ONDAL'] if p['sku_id'] == 'HC-MENU-147')['unit_price_krw']
    def order(q):
        return checked(a, choices, menus, dict(choices['meal:ONDAL'], existing_orders=[dict(items=[dict(sku_id='HC-MENU-147', quantity=q)], total_krw=q * unit)]))
    assert order(3)['unpriced_components'] == []          # two adults + the child already seated; the infant shares
    assert sum(p['billing_quantity'] for p in order(2)['unpriced_components']) == 1


def breakfast(adults, n):
    a, w = actor(minute=480, checkout=False)
    a.N = n; a.meals['breakfast'] = False; a.food = []; a.C['kids'] = True
    a.vs = dict(a.vs, party_composition=dict(adult_count=adults, children=[dict(child_age_band='unknown')]), breakfast_plan='breakfast_included')
    with C.install(a.sc['date']):
        A.AD.breakfast_step(a, w, a.t)
    return a.log[-1]['charge']


def test_breakfast_covering_the_adults_only_keeps_the_child_fare_open():
    # Breakfast contracts cover adults only (breakfast_policy.covered_adults), so a child's unknown fare stays open
    # even though nothing is sold and the offer is marked in_package.
    ch = breakfast(adults=2, n=3)
    assert ch['krw'] == 0 and ch['price_complete'] is False and '미확인' in ch['basis']
    assert len(ch['sku_contract']['unpriced_components']) == 1


def test_breakfast_split_keeps_the_unknown_child():
    ch = breakfast(adults=3, n=4)          # covered_breakfast: two adults free, one adult sold, child unknown
    adult = [p for p in ch['sku_contract']['components'] if p['unit_price_krw']]
    assert ch['krw'] == sum(p['unit_price_krw'] * p['billing_quantity'] for p in adult) > 0
    assert sum(p['billing_quantity'] for p in adult) == 1
    assert ch['price_complete'] is False and len(ch['sku_contract']['unpriced_components']) == 1
