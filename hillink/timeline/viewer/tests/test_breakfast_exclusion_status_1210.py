"""운영 불가 조식 offer의 사유: V18은 엔진의 '운영하지 않음' 대신 offer 자신의 status를 보낸다(클럽 조식 인원 한도 등)."""
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

TESTS = Path(__file__).resolve().parent
VIEWER = TESTS.parent
sys.path[:0] = [str(TESTS), str(VIEWER), str(VIEWER.parent / "experiments" / "persona_live"), str(VIEWER.parent)]

from test_agent_world_choices import actor  # noqa: E402
from test_club_breakfast_a14_1210 import THU, SAT  # noqa: E402
from operator_choice.autonomy_v1 import autonomous_agent as A, candidate_services as C  # noqa: E402


def club_morning(day, policy, sent):
    """성인 4 + 초등 1 클럽 일행의 조식 판단 한 번."""
    a, w = actor(minute=480, checkout=False)
    a.sc.update(date=day, hybrid_policy=policy); w.sc = dict(w.sc, date=day); a.club = True
    a.N = 5; a.meals['breakfast'] = False; a.food = []
    a.vs = dict(a.vs, party_composition=dict(adult_count=4, children=[dict(child_age_band='elementary')]))
    def request(**kw):
        sent.append(kw['context'])
        raise A.P.ProviderUnavailable('TEST_STOP')
    with C.install(day), patch.object(A, 'active', lambda _: True), patch.object(A.P, 'request', request):
        A.AD.breakfast_step(a, w, a.t)
    return [d for d in a._autonomous_decisions if d.get('phase') == 'breakfast'][-1]


@pytest.mark.parametrize("day,offer", [(THU, "BREAKFAST_BUFFET"), (SAT, "CLUB_LOUNGE_BREAKFAST")])
def test_club_limit_is_sent_and_recorded_as_its_own_reason(day, offer):
    sent = []
    record = club_morning(day, A.POLICY_V18, sent)
    raw = {e['action_id']: e['reasons'] for e in record['excluded']}
    assert raw[offer] == ['CLUB_BREAKFAST_EXTRA_LIMIT_EXCEEDED']
    shown = {e['action_id']: e['reason'] for e in sent[0]['excluded']}
    assert shown[offer] == '클럽 조식 인원 한도 초과'
    assert 'excluded' not in record['input_context']   # 기록 투영(decision_context)은 제외 사유를 담지 않는다. 원 코드는 record['excluded']에 남는다


def test_v16_breakfast_reasons_are_unchanged():
    sent = []
    record = club_morning(THU, A.POLICY, sent)
    assert {e['action_id']: e['reasons'] for e in record['excluded']}['BREAKFAST_BUFFET'] == ['운영하지 않음']
