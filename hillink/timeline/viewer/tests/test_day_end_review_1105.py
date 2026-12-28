"""Ending the day is chosen like any other candidate: no review, no clock ban (A04).

Synthetic agents and plans; nothing here is model-quality evidence.
"""
from pathlib import Path
import sys
from types import SimpleNamespace as NS

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import hotel_ledger  # noqa: F401  (registers the experiments package path)
from operator_choice.autonomy_v1 import autonomous_agent as A


def agent(**over):
    base=dict(N=3,C={'kids':False},sc={'date':'2026-12-18','catalog_policy':A.H.POLICY},hunger_e=0.0,fatigue=0.6,rest_limit=2.6,
        meal_log=[],meals={'breakfast':False,'lunch':True,'dinner':False},B='VISTA',stay=True,checked_in=True,checked_out=False,
        club=False,pid='TEST',vs={'nights':1},phase='mid',visit_history={},room='VISTA_ROOM',end=1380,loc='VISTA_ROOM')
    base.update(over);return NS(**base)


def actions(meal=True,activity=True):
    out={'end_day_in_room':dict(action_id='end_day_in_room',execution='END_DAY',location='VISTA_ROOM',start=1115,duration=265,items=[],order_total_krw=0),
         'room_rest':dict(action_id='room_rest',execution='ENGINE',location='VISTA_ROOM',start=1115,duration=60,items=[],order_total_krw=0),
         'public_rest':dict(action_id='public_rest',execution='REST',location='VISTA_LOBBY',start=1118,duration=30,items=[],order_total_krw=0)}
    if meal:out['meal:PIZZA_HILL']=dict(action_id='meal:PIZZA_HILL',execution='MEAL',venue='PIZZA_HILL',location='PIZZA_HILL',period='dinner',start=1130,duration=90)
    if activity:out['night_walk']=dict(action_id='night_walk',execution='PLAN',location='AG_GARDEN',start=1120,duration=40,items=[],order_total_krw=0)
    return out


def plan(**over):
    p=dict(action_id='end_day_in_room',items=[],order_total_krw=0,supporting_fact_ids=[],counterevidence_fact_ids=[],
        decision_summary='테스트',sharing_plan='해당 없음',schedule_impact='',why_not_other_plans='',pending_intentions=[],assumptions=[],
        current_need_assessment={'state':'COMFORTABLE','reason':'테스트'},meal_assessment=None)
    p.update(over);return p


@pytest.mark.parametrize('ratio',[0.5,0.9])
@pytest.mark.parametrize('dinner',[False,True])
def test_day_end_runs_on_the_first_attempt_whatever_the_fatigue_or_dinner(ratio,dinner):
    # A04: no day-end review; fatigue 50% and 90% behave the same, with or without dinner.
    a=agent(fatigue=ratio*2.6,meal_log=[dict(slot='dinner',size='full')] if dinner else [])
    acts=actions()
    assert A.validate_plan(a,plan(),acts,{},[])['execution']=='END_DAY'
    assert A.validate_plan(a,plan(action_id='room_rest'),acts,{},[])['action_id']=='room_rest'


def test_no_policy_carries_a_day_end_review():
    assert not hasattr(A,'early_day_end_reasons') and not hasattr(A,'DAY_END_POLICY')
    assert all('day_end_review' not in v for v in A.POLICIES.values())
    cfg=A.configuration()
    assert cfg['live_policy']==A.POLICY_V18 and all('day_end_review' not in v for v in cfg['policy_versions'].values())
    src=Path(A.__file__).read_text(encoding='utf-8')
    assert "'day_end':'MODEL_DAY_END_IN_ROOM_NOT_OBSERVED_SLEEP'" in src


def test_v18_tells_the_model_fatigue_may_end_the_day():
    system=A.POLICIES[A.POLICY_V18]['system']
    assert "level이 '피곤'이 아니어도 피로를 하루를 마치는 이유로 쓸 수 있습니다." in system
    assert "level이 '피곤'이 아니면 피로를 하루를 마치는 이유로 쓰지 마세요." not in system


def test_policies_differ_only_in_their_own_fields():
    a16=agent(sc={'hybrid_policy':A.POLICY,'date':'2026-12-18','catalog_policy':A.H.POLICY});a17=agent(sc={'hybrid_policy':A.POLICY_V18,'date':'2026-12-18','catalog_policy':A.H.POLICY})
    assert A.policy_of(a16)==A.POLICY and A.policy_of(a17)==A.POLICY_V18 and A.LIVE_POLICY==A.POLICY_V18
    assert A.POLICIES[A.POLICY]['stable_prefix'] is False
    assert A.POLICIES[A.POLICY]['system']!=A.POLICIES[A.POLICY_V18]['system'] and 'fatigue_scale' in A.POLICIES[A.POLICY_V18]['system']
    assert A.POLICIES[A.POLICY_V18]['schema']['properties']['plans']['maxItems']==3


def test_v17_context_leads_with_stable_blocks_and_explains_fatigue_and_what_is_left():
    from operator_choice.autonomy_v1 import agent_provider as P
    a=agent(fatigue=0.78,rest_limit=2.89);acts=actions()
    base=dict(state=dict(time='19:39',fatigue=0.78),actions=[dict(action_id=k,execution=v['execution']) for k,v in acts.items()],
              personal=dict(citable_fact_ids=[]),visit=dict(date='2026-12-18'),menus={},world_exclusions=[])
    ctx=A.context_v17(a,1179,base,acts)
    assert list(ctx)[:2]==['personal','visit'] and list(ctx)[-3:]==['actions','menus','world_exclusions']
    scale=ctx['state']['fatigue_scale'];assert scale['ratio_percent']==27 and scale['level']=='여유' and scale['rest_limit']==2.89
    left=ctx['state']['today_remaining'];assert left['dinner_resolved'] is False and left['open_meal_options']==1 and left['open_activity_options']==1 and left['day_end_option']=='end_day_in_room'
    scopes={r['action_id']:r.get('scope') for r in ctx['actions']}
    # A19: every candidate carries scope; only the day-closing action reads as closing
    assert scopes['end_day_in_room']==A.SCOPE['END_DAY'] and scopes['room_rest']==scopes['night_walk']==A.SCOPE_REVISIT
    wire=P.serialize_context(ctx,stable_prefix=True)
    assert wire.startswith('{"personal":') and '"visit":' in wire[:200]
    assert P.serialize_context(ctx,stable_prefix=False).startswith('{"actions":')
    assert P.serialize_context(ctx,stable_prefix=True)!=P.serialize_context(ctx,stable_prefix=False)
