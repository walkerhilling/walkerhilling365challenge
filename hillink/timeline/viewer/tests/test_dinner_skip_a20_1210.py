"""A20(12/10): 저녁 건너뛰기. 저녁이 미해결이고 이번 판단에 저녁 시간대 식사 후보가 있을 때만 후보가 되고,
먹지 않은 대기로 기록된다(원장 행 없음). 점심 건너뛰기 경로는 바뀌지 않는다."""
import pytest

from test_agent_world_choices import A, C, actor, plan


def space(minute=1100, policy=A.POLICY_V18, **meals):
    a, w = actor(minute, False)
    a.sc['hybrid_policy'] = policy
    a.meals.update(meals)
    with C.install(a.sc['date']):
        actions, menus, excluded, world = A.action_space(a, w, a.t)
    return a, w, actions, menus, excluded, world


def dinner_meals(actions):
    return [k for k, x in actions.items() if x['kind'] == 'MEAL' and x.get('period') == 'dinner']


def test_offered_with_an_unresolved_dinner_and_a_dinner_meal_candidate():
    _, _, actions, _, _, _ = space()
    assert dinner_meals(actions) and 'dinner_skip' in actions
    skip = actions['dinner_skip']
    assert (skip['execution'], skip['duration'], skip['items'], skip['order_total_krw']) == ('SKIP_MEAL', 10, [], 0)
    # 점심 건너뛰기와 같은 키만(외부 판단 모델에 넘기는 새 필드 없음)
    assert set(skip) == {'action_id', 'label', 'kind', 'location', 'start', 'duration', 'execution', 'items', 'order_total_krw'}


@pytest.mark.parametrize('kw', [dict(dinner=True), dict(minute=900), dict(policy=A.POLICY)])
def test_not_offered_after_dinner_before_the_dinner_period_or_outside_v18(kw):
    _, _, actions, _, _, _ = space(**kw)
    assert 'dinner_skip' not in actions


def test_not_offered_when_no_dinner_meal_is_a_candidate(monkeypatch):
    real = A.place_reasons
    monkeypatch.setattr(A, 'place_reasons', lambda a, w, loc, start, dur: real(a, w, loc, start, dur) or
                        (['CLOSED_FOR_TEST'] if loc in {A.HR.loc(a, v) for v in A.HR.FOOD} else []))
    _, _, actions, _, _, _ = space()
    assert not dinner_meals(actions) and 'dinner_skip' not in actions


def test_executed_as_a_wait_that_resolves_dinner_without_eating():
    a, w, actions, menus, _, world = space()
    p = plan(actions['dinner_skip'])
    action = A.validate_plan(a, p, actions, menus, [])
    A._execute(a, w, a.t, action, p, dict(attempts=[dict(provider=dict(execution='SYNTHETIC_TEST'))]), world)
    rec = a.log[-1]
    assert (rec['act'], rec['domain']) == ('wait', '대기')
    assert rec['internal']['meal_nonuse'] == 'VOLUNTARY_NONUSE_NOT_INTAKE' and rec['internal']['slot'] == 'dinner'
    assert 'meal_slot' not in rec and not rec.get('charge')
    assert a.meals['dinner'] is True and a.meals['lunch'] is False
    assert a.meal_log[-1] == dict(slot='dinner', size='skip', consumed=False, choice='SKIPPED_BY_AGENT',
                                  t=action['start'], end=a.t)
    assert A.X.is_experience(dict(executed=dict(execution=action['execution']), selected_plan=p)) is False   # A21 평가 대상 아님


def test_today_remaining_counts_it_as_an_activity_option_like_lunch_skip():
    a, _, actions, _, _, _ = space()
    with_skip = A.today_remaining(a, a.t, actions)
    without = A.today_remaining(a, a.t, {k: v for k, v in actions.items() if k != 'dinner_skip'})
    assert with_skip['open_activity_options'] == without['open_activity_options'] + 1
    assert with_skip['open_meal_options'] == without['open_meal_options']


def test_lunch_skip_is_still_recorded_as_before():
    a, w = actor(700, False)
    a.sc['hybrid_policy'] = A.POLICY_V18
    with C.install(a.sc['date']):
        actions, menus, _, world = A.action_space(a, w, a.t)
    assert 'dinner_skip' not in actions
    p = plan(actions['lunch_skip'])
    action = A.validate_plan(a, p, actions, menus, [])
    A._execute(a, w, a.t, action, p, dict(attempts=[dict(provider=dict(execution='SYNTHETIC_TEST'))]), world)
    assert a.log[-1]['act'] == 'lunch_skip' and a.log[-1]['internal']['meal_nonuse'] == 'VOLUNTARY_NONUSE_NOT_INTAKE'
    assert 'slot' not in a.log[-1]['internal'] and a.meals['lunch'] is True and a.meals['dinner'] is False
