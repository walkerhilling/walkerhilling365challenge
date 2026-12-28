"""12/7 team decision: day visits have no 19:30/21:30 forced return. The model's leave_visit or a.end - 20 ends
the visit; the rule (non-autonomous) path keeps its fatigue-based early return."""
import os
from unittest.mock import patch
from test_agent_world_choices import actor
from operator_choice.autonomy_v1 import autonomous_agent as A

AD = A.AD


def visitor(minute, dinner=True, fatigue=0.):
    a, w = actor(minute=minute, checkout=False)
    a.stay = False; a.phase = 'visit'; a.checked_in = False; a.room = None; a.loc = 'HOTEL_GATE'
    a.end = AD.hm('23:00'); a.done.append('arrive'); a.meals.update(dinner=dinner); a.fatigue = fatigue; a.steps = 5
    return a, w


def run(a, w, autonomous):
    env = {'HILLINK_AUTONOMOUS_AGENT': '1' if autonomous else '0'}
    with patch.dict(os.environ, env), patch.object(A, 'step', return_value=True) as step:
        AD.decide(a, w)
    return [x for x in a.log if x['act'] == 'leave'], step


def test_autonomous_visit_is_not_sent_home_at_former_cutoffs():
    for minute in ('19:45', '21:30', '22:39'):
        a, w = visitor(AD.hm(minute))
        leaves, step = run(a, w, autonomous=True)
        assert not leaves and step.called and not a.ended, minute


def test_autonomous_visit_ends_at_day_end_cap_even_when_tired():
    a, w = visitor(AD.hm('22:40'))
    leaves, step = run(a, w, autonomous=True)
    assert len(leaves) == 1 and leaves[0]['source'] == 'obligation' and not step.called
    a, w = visitor(AD.hm('20:00'), fatigue=a.rest_limit + 2)   # fatigue return stays off on the autonomous path
    leaves, _ = run(a, w, autonomous=True)
    assert not leaves


def test_rule_path_keeps_fatigue_return_but_not_cutoffs():
    a, w = visitor(AD.hm('20:00'))
    a.fatigue = a.rest_limit + 2
    leaves, _ = run(a, w, autonomous=False)
    assert len(leaves) == 1 and leaves[0]['source'] == 'planner_rules'
    a, w = visitor(AD.hm('21:30'))
    leaves, _ = run(a, w, autonomous=False)
    assert not leaves


def test_model_leave_choice_is_offered_after_dinner():
    a, w = visitor(AD.hm('19:45'))
    from operator_choice.autonomy_v1 import candidate_services as C
    with C.install(a.sc['date']):
        choices, _, _, _ = A.action_space(a, w, a.t)
    assert 'leave_visit' in choices
