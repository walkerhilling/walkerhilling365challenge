"""Replan budget: a decision allows two failed attempts; ending the day is never rejected as such (A04)."""
import os
from unittest.mock import patch

from test_agent_world_choices import actor, plan
from operator_choice.autonomy_v1 import autonomous_agent as A, candidate_services as C


def run(script):
    """script: one entry per call, 'end' (end_day_in_room), 'bad' (an invented action) or 'rest'."""
    a, w = actor(1000, False)
    a.sc['hybrid_policy'] = A.POLICY_V18
    a.food = []; a.fatigue = 0.; a.meals.update(lunch=True, dinner=True)
    calls = []

    def answer(**kw):
        c = kw['context']; calls.append(dict(c.get('previous_rejection') or {}))
        step = script[min(len(calls), len(script)) - 1]
        key = dict(end='end_day_in_room', bad='end_day_in_room', rest='room_rest')[step]
        p = plan(next(x for x in c['actions'] if x['action_id'] == key))
        p['current_need_assessment'] = dict(state='COMFORTABLE', reason='합성')
        if step == 'bad': p['action_id'] = 'INVENTED_LOUNGE'
        if step == 'end': p['why_not_other_plans'] = '남은 후보와 비교함'
        return dict(plans=[p], selected_index=0), dict(execution='SYNTHETIC_TEST')
    with C.install(a.sc['date']), patch.dict(os.environ, {'HILLINK_AUTONOMOUS_AGENT': '1'}), patch.object(A.P, 'request', answer):
        assert A.step(a, w, a.t)
    return a._autonomous_decisions[-1], calls


def reasons(d):
    return [x.get('validation_rejection', '') for x in d['attempts']]


def test_ending_the_day_runs_on_the_first_attempt():
    d, calls = run(['end'])
    assert reasons(d) == [''] and len(calls) == 1 and d['execution_state'] == 'EXECUTED' and 'day_end_review' not in d


def test_one_rejection_then_ending_the_day_still_executes():
    d, calls = run(['bad', 'end'])
    assert reasons(d) == ['ACTION_NOT_IN_VALIDATED_WORLD', ''] and d['selected_plan']['action_id'] == 'end_day_in_room'
    assert set(calls[1]) == {'plan', 'reason'}        # the model input gains no field


def test_two_failed_attempts_still_exhaust():
    d, seen = run(['bad'])
    assert len(seen) == 2 and d['execution_state'] != 'EXECUTED'
    assert 'REPLAN_VALIDATION_EXHAUSTED' in str(d)
