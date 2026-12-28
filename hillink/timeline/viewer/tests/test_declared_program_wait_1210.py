"""예약을 선언한 프로그램(virtual_reservations)은 식사 영업 시작 대기처럼, 도착 뒤 MEAL_WAIT_MAX_MIN 안에 시작하는 첫 회차까지
기다리는 후보가 된다. 선언이 없거나 V16이면, 또는 기다릴 회차가 없으면 판단 시각에 견적하는 기존 경로 그대로다."""
import pytest

from test_agent_world_choices import actor, plan
from agent_evaluation import audit
from operator_choice.autonomy_v1 import autonomous_agent as A, agent_experience as X, candidate_services as C, judgment_view as JV

ART, FOREST = 'HC-WALKEE-KIDS-ART', 'HC-MENU-251'   # 키즈 아트(금토일 11:30~12:10, 만 6~10세), 해설이 있는 숲 체험(토일 09:30~10:40, 만 6세 이상)
CODE = {p['sku_id']: k for k, p in A.HR.PROGRAMS.items()}
# 프로그램마다 회차가 열리는 날과 이용할 수 있는 일행(아동 연령대, 없으면 성인 2인)
CASES = {'hc_program_248': ('2026-11-23', None), 'hc_program_249': ('2026-10-14', None),
         'hc_program_250': ('2026-11-28', None), 'hc_program_251': ('2026-11-28', None),
         'hc_program_252': ('2026-11-28', None), 'hc_program_253': ('2026-11-28', 'elementary_lower'),
         'hc_program_HC-WALKEE-KIDS-ART': ('2026-12-12', 'elementary_lower')}


def guest(day, minute, sku, band=None, declared=True, policy=A.POLICY_V18, end=1380):
    sc = A.AD.scenario(date=day, event=False, seed=0)
    sc.update(catalog_policy=A.H.POLICY, hybrid_policy=policy)
    if declared:
        sc['catalog_options'] = {'virtual_reservations': {'SYNTHETIC_PROFILE_0019C3DB': [sku]}}
    a = A.AD.Agent('SYNTHETIC_PROFILE_0019C3DB', *A.AD.load_inputs(), sc)
    a.B = 'GRAND'; a.stay = True; a.phase = 'checkin'; a.N = 2; a.checked_in = True; a.checked_out = False
    a.room = a.loc = 'GRAND_ROOM'; a.t = minute; a.end = end; a.hunger_e = 1.; a.meals.update(breakfast=True)
    a.vs['party_composition'] = dict(adult_count=1, children=[dict(child_age_band=band)]) if band else dict(adult_count=2, children=[])
    return a, A.AD.World(sc)


def space(*args, **kw):
    a, w = guest(*args, **kw)
    with C.install(a.sc['date']):
        actions, menus, excluded, world = A.action_space(a, w, a.t)
    return a, w, actions, menus, excluded, world


def before(monkeypatch, *args, **kw):
    # 선언 회차가 없으면 기존 경로(판단 시각에 견적)와 한 줄도 다르지 않다: 회차 찾기를 끈 결과가 수정 전 결과다.
    with monkeypatch.context() as m:
        m.setattr(A, 'declared_session', lambda *_: None)
        return space(*args, **kw)


def same_as_before(monkeypatch, *args, **kw):
    _, _, actions, _, excluded, _ = space(*args, **kw)
    _, _, old_actions, _, old_excluded, _ = before(monkeypatch, *args, **kw)
    assert actions == old_actions and excluded == old_excluded
    assert not any(x.get('wait') for x in actions.values() if x['kind'] == 'ACTIVITY')


def program(actions, sku):
    return [x for k, x in actions.items() if k.startswith('activity:hc_program_') and x['contract']['components'][0]['sku_id'] == sku]


def target(sku):
    return A.HR.loc(None, 'WALKEE', A.HR.PROGRAMS[CODE[sku]])


def leave_for(lo, sku):
    """객실에서 출발해 정확히 lo에 도착하는 판단 시각."""
    return lo - A.AD.SP.travel_min('GRAND_ROOM', target(sku))


def test_every_program_has_a_case():
    assert set(CASES) == set(A.HR.PROGRAMS)


@pytest.mark.parametrize('code', sorted(CASES))
def test_program_destination_is_where_the_session_wait_leads(code):
    # 출발 시각은 HR.loc로 계산하고 도착지는 plan_ok가 돌려주는 SP.ACT 장소다: 둘이 다르면 도착이 회차 시작과 어긋난다.
    with C.install(CASES[code][0]):
        for building in ('GRAND', 'VISTA'):
            assert A.AD.SP.ACT[code][1](building) == A.HR.loc(None, 'WALKEE', A.HR.PROGRAMS[code])


@pytest.mark.parametrize('code', sorted(CASES))
def test_every_declared_program_wait_arrives_at_its_session_start(code):
    day, band = CASES[code]
    p = A.HR.PROGRAMS[code]
    with C.install(day):
        [(lo, _)] = A.H.sessions(p)
    a, _, actions, *_ = space(day, leave_for(lo, p['sku_id']) - 30, p['sku_id'], band)
    [x] = program(actions, p['sku_id'])
    assert x['start'] == lo and x['location'] == target(p['sku_id'])
    assert x['wait']['end'] + A.AD.SP.travel_min(x['wait']['location'], x['location']) == lo


def test_arrival_at_session_start_needs_no_wait(monkeypatch):
    args = ('2026-11-28', leave_for(570, FOREST), FOREST)
    _, _, actions, *_ = space(*args)
    [x] = program(actions, FOREST)
    assert x['start'] == 570 and 'wait' not in x
    same_as_before(monkeypatch, *args)


@pytest.mark.parametrize('early', [1, 30, 90])
def test_wait_within_the_meal_wait_limit(early):
    _, _, actions, *_ = space('2026-11-28', leave_for(570, FOREST) - early, FOREST)
    [x] = program(actions, FOREST)
    assert A.MEAL_WAIT_MAX_MIN == 90
    assert x['start'] == 570 and x['wait']['end'] + A.AD.SP.travel_min(x['wait']['location'], x['location']) == 570


def test_session_beyond_the_limit_keeps_the_old_exclusion(monkeypatch):
    same_as_before(monkeypatch, '2026-11-28', leave_for(570, FOREST) - 91, FOREST)


def test_arrival_mid_session_without_a_later_session_keeps_the_old_exclusion(monkeypatch):
    same_as_before(monkeypatch, '2026-11-28', leave_for(600, FOREST), FOREST)


def test_arrival_mid_session_waits_for_the_next_session_within_the_limit(monkeypatch):
    monkeypatch.setitem(A.HR.PROGRAMS[CODE[FOREST]], 'source_service_windows', '09:30-10:40,11:00-12:10')
    _, _, actions, *_ = space('2026-11-28', leave_for(600, FOREST), FOREST)
    [x] = program(actions, FOREST)
    assert x['start'] == 660 and x['wait']


def test_later_session_shorter_than_the_program_keeps_the_old_exclusion(monkeypatch):
    # 프로그램 길이는 첫 회차 길이(70분)라, 30분짜리 다음 회차에는 들어가지 않는다.
    monkeypatch.setitem(A.HR.PROGRAMS[CODE[FOREST]], 'source_service_windows', '09:30-10:40,11:00-11:30')
    same_as_before(monkeypatch, '2026-11-28', leave_for(600, FOREST), FOREST)


def test_session_ending_after_the_visit_keeps_the_old_exclusion(monkeypatch):
    same_as_before(monkeypatch, '2026-11-28', leave_for(570, FOREST) - 30, FOREST, end=600)


@pytest.mark.parametrize('kw', [dict(declared=False), dict(policy=A.POLICY)])
def test_undeclared_or_v16_is_unchanged(monkeypatch, kw):
    a, *_ = space('2026-11-28', leave_for(570, FOREST) - 30, FOREST, **kw)
    with C.install(a.sc['date']):
        assert A.declared_session(a, CODE[FOREST], a.t) is None
    same_as_before(monkeypatch, '2026-11-28', leave_for(570, FOREST) - 30, FOREST, **kw)


def test_judgment_input_shows_the_wait_without_its_basis():
    a, _, actions, *_ = space('2026-11-28', leave_for(570, FOREST) - 30, FOREST)
    [x] = program(actions, FOREST)
    row = JV.view(dict(actions=[A.model_action(a, a.t, x)]))['actions'][0]
    assert row['wait'] == dict(location=x['wait']['location'], start_time=X.clock(x['wait']['start']), end_time=X.clock(x['wait']['end']))


@pytest.mark.parametrize('sku,day,band,lo', [(FOREST, '2026-11-28', None, 570), (ART, '2026-12-12', 'elementary_lower', 690)])
def test_chosen_program_waits_then_runs_and_audits_clean(sku, day, band, lo):
    minute = leave_for(lo, sku) - 30
    a, w, actions, menus, _, world = space(day, minute, sku, band)
    [x] = program(actions, sku)
    p = plan(x)
    with C.install(a.sc['date']):
        selected = A.validate_plan(a, p, actions, menus, [])
        A._execute(a, w, a.t, selected, p, dict(attempts=[dict(provider=dict(execution='SYNTHETIC_TEST'))]), world)
    [wait] = [r for r in a.log if r['act'] == 'idle']
    assert wait['label'] == '예약한 프로그램 시작까지 쉬며 대기' and wait['why'] == '예약한 프로그램의 시작 시각과 이동을 맞춥니다.'
    run = next(r for r in reversed(a.log) if (r.get('charge') or {}).get('sku_contract', {}).get('components', [{}])[0].get('sku_id') == sku)
    assert A.AD.hm(run['t']) == lo
    sent = dict(personal=dict(evidence_records=[]), actions=[A.model_action(a, minute, x)])
    record = dict(policy=A.POLICY_V18, selected_plan=p, input_context=X.decision_context(sent, [p], {}))
    scene = dict(visit_date=day, t0=lo, t1=lo + 40, loc=run['loc'], label='프로그램', basis=dict(charge=run['charge'], autonomous_decision=record))
    flow = dict(plans={'X': dict(scenes=[scene])}, ledger=dict(checks={k: True for k in (
        'receipts_equal_L4_L3_L2_L1', 'day_totals_equal_visit_total', 'room_nights_equal_duration', 'date_rows_unique')}))
    assert [f['code'] for f in audit(flow, 'X')['findings'] if f['code'].startswith('PLANNED')] == []


def test_meal_wait_keeps_its_wording():
    a, w = actor()
    with C.install(a.sc['date']):
        choices, menus, _, world = A.action_space(a, w, a.t)
        row = next(v for v in choices.values() if v['kind'] == 'MEAL' and v.get('wait'))
        p = plan(row)
        A._execute(a, w, a.t, A.validate_plan(a, p, choices, menus, []), p, dict(attempts=[dict(provider=dict(execution='SYNTHETIC_TEST'))]), world)
    [wait] = [r for r in a.log if r['act'] == 'idle']
    assert wait['label'] == '식사 영업 시작까지 쉬며 대기' and wait['why'] == '선택한 식사의 영업시간과 이동을 맞춥니다.'
