"""조식 버페 offer가 막힐 때 status에 quote가 준 실제 사유가 남는다(업장 단위는 그 코드, 상품 단위는 HC_NO_ELIGIBLE_PRODUCT: + 사유)."""
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

TESTS = Path(__file__).resolve().parent
VIEWER = TESTS.parent
sys.path[:0] = [str(TESTS), str(VIEWER), str(VIEWER.parent / "experiments" / "persona_live"), str(VIEWER.parent)]

from test_agent_world_choices import actor  # noqa: E402
from test_club_breakfast_a14_1210 import THU  # noqa: E402
from operator_choice.autonomy_v1 import autonomous_agent as A, candidate_services as C, judgment_view as JV  # noqa: E402


def morning(minute, policy=A.POLICY_V18):
    """성인 2 일행의 조식 판단 한 번: (기록의 BREAKFAST_BUFFET 원 사유, 보낸 표시 사유)."""
    a, w = actor(minute=minute, checkout=False)
    a.sc.update(date=THU, hybrid_policy=policy); w.sc = dict(w.sc, date=THU)
    a.meals['breakfast'] = False; a.food = []
    sent = []
    def request(**kw):
        sent.append(kw['context'])
        raise A.P.ProviderUnavailable('TEST_STOP')
    with C.install(THU), patch.object(A, 'active', lambda _: True), patch.object(A.P, 'request', request):
        A.AD.breakfast_step(a, w, a.t)
    record = [d for d in a._autonomous_decisions if d.get('phase') == 'breakfast'][-1]
    raw = {e['action_id']: e['reasons'] for e in record['excluded']}['BREAKFAST_BUFFET']
    shown = [e['reason'] for e in sent[0]['excluded'] if e['action_id'] == 'BREAKFAST_BUFFET'] if sent and policy == A.POLICY_V18 else None
    return raw, shown


def test_venue_level_block_keeps_service_check_code():
    # 10:00 조식 종료 뒤: THE_BUFFET 업장 검사(service_check)가 막는다. 그 blocked_reason 하나가 그대로 남는다
    raw, shown = morning(600)
    assert raw[0] == 'SERVICE_NOT_OPEN_YET'
    assert shown == ['운영 시간이 아님']


def test_product_level_block_reads_as_plan_ok_format():
    # 11:40: 업장은 열려 있지만(점심) 살 수 있는 조식 SKU가 없다. 상품 행 사유가 plan_ok와 같은 형식으로 남는다
    raw, shown = morning(700)
    assert raw[0].startswith('HC_NO_ELIGIBLE_PRODUCT:')
    assert 'MEAL_PERIOD' in raw[0].split(':', 1)[1].split(',')
    assert shown == ['운영 시간이 아님']


@pytest.mark.parametrize("minute", [600, 700])
def test_codes_are_classified_for_the_judgment_view(minute):
    JV.UNCLASSIFIED.clear()
    morning(minute)
    assert not JV.UNCLASSIFIED


def test_v16_reasons_are_unchanged():
    raw, _ = morning(600, A.POLICY)
    assert raw[0] == '운영하지 않음'
