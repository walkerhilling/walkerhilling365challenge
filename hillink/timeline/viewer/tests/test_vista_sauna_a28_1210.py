"""A28: Grand and Douglas guests may choose the Vista sauna as well as the Grand sauna (V18 model path only)."""
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

TESTS = Path(__file__).resolve().parent
VIEWER = TESTS.parent
sys.path[:0] = [str(TESTS), str(VIEWER), str(VIEWER.parent / "experiments" / "persona_live"), str(VIEWER.parent)]

from test_agent_world_choices import actor  # noqa: E402
from operator_choice.autonomy_v1 import autonomous_agent as A, candidate_services as C, facility_rules as F, hotel_catalog as H, hotel_runtime as HR, judgment_view as JV, sauna_policy as SA  # noqa: E402

V = F.V
DAY = '2026-09-10'
SKU = {'GRAND_SAUNA': 'HC-MENU-231', 'VISTA_SAUNA': 'HC-MENU-232'}


def guest(building='GRAND', day=DAY, policy=A.POLICY_V18, stay=True, bands=()):
    a, w = actor(900, checkout=False)
    a.sc.update(date=day, hybrid_policy=policy)
    a.B = building; a.stay = stay; a.room = a.loc = building + '_ROOM'
    a.vs['party_composition'] = dict(adult_count=2, children=[dict(child_age_band=b) for b in bands])
    a.N = 2 + len(bands)
    return a, w


def first_day(closed, open_):
    d = date(2026, 9, 1)
    while not (closed(d) and not open_(d)):d += timedelta(days=1)
    return d.isoformat()


@pytest.fixture
def model(monkeypatch):
    monkeypatch.setenv('HILLINK_AUTONOMOUS_AGENT', '1')


def sauna(a, w):
    with C.install(a.sc['date']):
        choices, _, excluded, _ = A.action_space(a, w, a.t)
    return {k: v for k, v in choices.items() if k.startswith('activity:sauna:')}, excluded


@pytest.mark.parametrize('building', ['GRAND', 'DOUGLAS'])
def test_grand_and_douglas_guests_see_both_saunas_with_their_own_place_and_rate(model, building):
    a, w = guest(building)
    assert SA.facilities(a) == ['GRAND_SAUNA', 'VISTA_SAUNA']
    got, _ = sauna(a, w)
    rows = {v['contract']['components'][0]['facility_id']: v for v in got.values()}
    assert set(rows) == {'GRAND_SAUNA', 'VISTA_SAUNA'}
    assert rows['GRAND_SAUNA']['location'] == 'FITNESS' and rows['VISTA_SAUNA']['location'] == 'WELLNESS_SAUNA'
    assert rows['GRAND_SAUNA']['order_total_krw'] == 2 * 20000 and rows['VISTA_SAUNA']['order_total_krw'] == 2 * 66000
    # the judge tells them apart by the customer-facing name; no facility code goes out
    labels = {f: JV.label(v['label']) for f, v in rows.items()}
    assert labels['GRAND_SAUNA'] != labels['VISTA_SAUNA'] and '비스타' in labels['VISTA_SAUNA']
    assert not any('SAUNA' in str(v) for v in labels.values())


def test_vista_guests_keep_only_the_vista_sauna(model):
    a, w = guest('VISTA')
    assert SA.facilities(a) == ['VISTA_SAUNA']
    got, _ = sauna(a, w)
    assert [v['contract']['components'][0]['facility_id'] for v in got.values()] == ['VISTA_SAUNA']
    assert [v['location'] for v in got.values()] == ['WELLNESS_SAUNA']


@pytest.mark.parametrize('case', ['rules', 'v16', 'day_visitor', 'vista_contract'])
def test_one_facility_where_it_was_one_before(monkeypatch, case):
    if case != 'rules':monkeypatch.setenv('HILLINK_AUTONOMOUS_AGENT', '1')
    a, _ = guest(policy=A.POLICY if case == 'v16' else A.POLICY_V18, stay=case != 'day_visitor')
    if case == 'vista_contract':   # a room benefit names the Vista sauna: that facility only, as before
        a.sc['date'] = '2026-10-26'; a.sc['catalog_options'] = dict(a.sc.get('catalog_options') or {}, room_products={a.pid: 'HC-MENU-007'})
    assert SA.facilities(a) == [SA.facility(a)]


def test_one_closed_facility_leaves_the_other(model):
    a, w = guest(day=first_day(V.grand_closed, V.vista_closed))
    assert F.block(a, 'sauna') is None
    got, excluded = sauna(a, w)
    assert [v['contract']['components'][0]['facility_id'] for v in got.values()] == ['VISTA_SAUNA']
    rows = [x for x in excluded if x.get('sku_id') == SKU['GRAND_SAUNA']]
    assert rows and all('GRAND_SAUNA_REGULAR_CLOSURE' in x['reasons'] for x in rows)
    # product rows are not sent, and the planner code is not closed as a whole: nothing about the sauna in world_exclusions
    assert not [x for x in JV.exclusions(excluded, set(got)) if 'sauna' in x['action_id'].lower()]
    # the rule path keeps the old building closure
    a.sc['hybrid_policy'] = A.POLICY
    assert F.block(a, 'sauna') == 'GRAND_FITNESS_REGULAR_CLOSURE_3RD_TUESDAY'


def test_both_closed_is_still_one_closure(model, monkeypatch):
    a, _ = guest()
    monkeypatch.setattr(V, 'vista_closed', lambda d: True)
    monkeypatch.setattr(V, 'grand_closed', lambda d: True)
    assert F.block(a, 'sauna') == 'GRAND_FITNESS_REGULAR_CLOSURE_3RD_TUESDAY'


def test_a_party_with_a_child_gets_neither(model):
    a, w = guest(bands=('elementary',))
    got, excluded = sauna(a, w)
    assert not got and {'action_id': 'sauna', 'reasons': ['성인 전용']} in excluded   # A16: the planner keeps the party out first
    with C.install(DAY):
        choices, rows = HR.quote(a, 'SAUNA', a.t, 55, 'activity', C)
    assert not choices   # and each facility's product keeps its own age rule
    assert {x['sku_id']: x['reasons'] for x in rows if x.get('sku_id') in SKU.values()} == {s: ['AGE_QUALIFICATION_UNKNOWN_OR_INELIGIBLE'] for s in SKU.values()}


def test_participants_are_the_17_plus_people_at_both_facilities(model):
    a, _ = guest()
    with C.install(DAY):
        choices, _ = HR.quote(a, 'SAUNA', a.t, 55, 'activity', C)
    assert {c['components'][0]['facility_id']: c['components'][0]['sauna_eligible_people'] for c in choices} == {'GRAND_SAUNA': 2, 'VISTA_SAUNA': 2}


@pytest.mark.parametrize('facility', ['GRAND_SAUNA', 'VISTA_SAUNA'])
def test_price_tier_reaches_the_ledger(model, facility):
    a, w = guest()
    got, _ = sauna(a, w)
    action = next(v for v in got.values() if v['contract']['components'][0]['facility_id'] == facility)
    with C.install(DAY):
        o = HR.offer(a, action['contract'], action['start'], action['duration'], A.AD.engine_world_for(a, w, a.t))
        assert A.AD.ENGINE_LOC[o['id']] == action['location']   # executed where the judge was told
    charge = H.charge(o['sku_contract'])
    assert [p['price_tier'] for p in charge['sku_contract']['components']] == ['SIMULATION_ASSUMPTION']


def test_contract_loc_leaves_other_orders_alone():
    assert HR.contract_loc(None, dict(venue_id='POOL', components=[{}]), 'GRAND_POOL') == 'GRAND_POOL'


def test_judge_sees_both_and_the_vista_choice_runs_at_the_vista_sauna(model):
    import copy
    from unittest.mock import patch
    from test_agent_world_choices import plan
    a, w = guest()
    sent = []

    def answer(**kw):
        sent.append(copy.deepcopy(kw['context']))
        row = next(x for x in kw['context']['actions'] if x.get('items') == [dict(sku_id=SKU['VISTA_SAUNA'], quantity=2)])
        return dict(plans=[plan(row)], selected_index=0), dict(execution='SYNTHETIC_TEST')

    with C.install(DAY), patch.object(A.P, 'request', answer):
        assert A.step(a, w, a.t)
    rows = {x['items'][0]['sku_id']: x for x in sent[0]['actions'] if x['action_id'].startswith('activity:sauna:')}
    grand, vista = rows[SKU['GRAND_SAUNA']], rows[SKU['VISTA_SAUNA']]
    assert (grand['label'], grand['location']) == ('그랜드 사우나', 'FITNESS')
    assert (vista['label'], vista['location']) == ('비스타 웰니스 사우나', 'WELLNESS_SAUNA')
    assert (vista['order_total_krw'], vista['schedule']['travel_minutes']) == (132000, A.AD.SP.travel_min('GRAND_ROOM', 'WELLNESS_SAUNA'))
    assert not any(k in str(vista) for k in ('VISTA_SAUNA', 'GRAND_SAUNA', 'facility_id', 'price_tier'))
    assert a._autonomous_decisions[-1]['execution_state'] == 'EXECUTED'
    done = next(x for x in reversed(a.log) if x.get('act') == 'sauna' or 'SAUNA' in str(x.get('loc')))
    assert done['loc'] == 'WELLNESS_SAUNA'
