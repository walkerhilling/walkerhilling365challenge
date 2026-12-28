"""A31: V18 판단 입력의 프로필에는 팀 분석 칸과 팀이 붙인 유형 이름이 없다. V16은 그대로다."""
from test_agent_world_choices import actor
from operator_choice.autonomy_v1 import autonomous_agent as A


def test_v16_profile_keeps_team_analysis_and_type():
    a, _ = actor(minute=700, checkout=False)
    a.sc['hybrid_policy'] = A.POLICY
    assert {'customer_type', 'profile_inference'} <= set(A.persona(a)['profile'])
    a.sc['hybrid_policy'] = A.POLICY_V18
    assert not {'customer_type', 'profile_inference'} & set(A.persona(a)['profile'])
