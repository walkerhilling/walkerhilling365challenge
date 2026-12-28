"""운영 불가 offer(available=False)의 사유: V18 하루 후보는 엔진의 '운영하지 않음' 대신 offer 자신의 status를 쓴다.
status가 없거나 출처 표시(official·virtual)뿐이면 '운영하지 않음'은 그날 열리지 않는다는 날짜 단위 표시로 본다."""
import pytest

from test_agent_world_choices import actor
from operator_choice.autonomy_v1 import autonomous_agent as A, candidate_services as C, judgment_view as JV
from operator_choice.autonomy_v1 import operational_environment as E


def shown(policy=A.POLICY_V18, minute=653, **sc):
    a, _ = actor(minute=minute, checkout=False)
    a.sc.update(hybrid_policy=policy, **sc)
    w = A.AD.World(a.sc)
    with C.install(a.sc['date']), E.install():
        _, _, excluded, _ = A.action_space(a, w, a.t)
    raw = {e['action_id']: e['reasons'] for e in excluded if not e.get('sku_id')}
    return raw, {e['action_id']: e['reason'] for e in JV.exclusions(excluded)}


def test_forest_walk_on_a_rainy_day_is_closed_today():
    raw, text = shown(operational_environment={'weather': 'rain'})
    assert 'OPERATOR_RAIN_OUTDOOR_WALK_HOLD' in raw['FOREST_WALK'] and text['FOREST_WALK'] == JV.CLOSED


def test_v16_keeps_the_engine_reason():
    raw, _ = shown(policy=A.POLICY, operational_environment={'weather': 'rain'})
    assert raw['FOREST_WALK'][0] == '운영하지 않음' and 'OPERATOR_RAIN_OUTDOOR_WALK_HOLD' not in raw['FOREST_WALK']


def test_joined_status_becomes_one_reason_each_and_source_tags_are_not_reasons():
    a, _ = actor(checkout=False)
    a.sc['hybrid_policy'] = A.POLICY_V18
    joined = dict(available=False, status='SERVICE_NOT_OPEN_YET; CURRENT_CHECKED_IN_GUEST_REQUIRED')
    assert A.offer_reasons(a, joined, ['운영하지 않음', '아직 시작 전(15:30)']) == [
        'SERVICE_NOT_OPEN_YET', 'CURRENT_CHECKED_IN_GUEST_REQUIRED', '아직 시작 전(15:30)']
    for tag in A.SOURCE_STATUS:
        assert A.offer_reasons(a, dict(available=False, status=tag), ['운영하지 않음']) == ['운영하지 않음']


def test_closed_today_hides_the_hours_line():
    rows = [dict(action_id='X', reasons=['운영하지 않음', '아직 시작 전(15:30)']), dict(action_id='Y', reasons=['아직 시작 전(15:30)'])]
    assert JV.exclusions(rows) == [dict(action_id='X', reason=JV.CLOSED), dict(action_id='Y', reason=JV.OPEN)]


def test_rain_cancelled_semibuffet_is_closed_today():
    a, _ = actor(checkout=False)
    a.sc['hybrid_policy'] = A.POLICY_V18
    why = A.offer_reasons(a, dict(available=False, status='D2_FORECAST_SEMIBUFFET_CANCELLED; POOL_NOT_AUTOMATICALLY_CLOSED'), ['운영하지 않음'])
    JV.UNCLASSIFIED.clear()
    assert JV.exclusions([dict(action_id='CARD_X', reasons=why)]) == [dict(action_id='CARD_X', reason=JV.CLOSED)] and not JV.UNCLASSIFIED
