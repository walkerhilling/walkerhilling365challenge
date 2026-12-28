"""A12: 일행이 운영자 값이 아니라 엔진 가정(PARTY_COMPOSITION_WHEN_OPERATOR_UNDECLARED)일 때만 판단 기록에 party_basis를 남긴다.
판단 입력에는 넣지 않는다."""
import json
from unittest.mock import patch

import pytest

from test_agent_world_choices import actor
from operator_choice.autonomy_v1 import autonomous_agent as A, candidate_services as C


def breakfast(party, policy=A.POLICY_V18):
    a, w = actor(minute=480, checkout=False)
    a.sc['hybrid_policy'] = policy; a.meals['breakfast'] = False; a.food = []
    a.vs = {k: v for k, v in a.vs.items() if k != 'party_composition'}
    if party:
        a.vs['party_composition'] = dict(adult_count=a.N, children=[])
    sent = []
    def request(**kw):
        sent.append(kw['context'])
        raise A.P.ProviderUnavailable('TEST_STOP')
    with C.install(a.sc['date']), patch.object(A, 'active', lambda _: True), patch.object(A.P, 'request', request):
        A.AD.breakfast_step(a, w, a.t)
    return [d for d in a._autonomous_decisions if d.get('phase') == 'breakfast'][-1], sent


@pytest.mark.parametrize("party,expected", [(False, 'PARTY_COMPOSITION_WHEN_OPERATOR_UNDECLARED'), (True, None)])
def test_party_basis_only_when_the_party_was_assumed(party, expected):
    record, sent = breakfast(party)
    assert record.get('party_basis') == expected
    assert sent and 'party_basis' not in json.dumps(sent, ensure_ascii=False)
    assert sent[0]['visit']['party']['adult_count'] >= 1   # 가정 일행도 visit.party로는 보인다(A07)


def test_v16_record_has_no_party_basis():
    record, _ = breakfast(False, A.POLICY)
    assert 'party_basis' not in record
