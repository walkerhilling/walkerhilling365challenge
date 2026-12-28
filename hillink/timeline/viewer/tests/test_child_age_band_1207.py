"""12/7 team decision: a child's fare follows child_age_band; when the band cannot fix it, the venue stays a
candidate, the model sees '아동 요금 미확인', and the order records the child as unpriced (never 0, never adult rate)."""
from test_agent_world_choices import actor, plan
from operator_choice.autonomy_v1 import autonomous_agent as A, candidate_services as C


def family(band, minute=1050):
    a,w=actor(minute=minute,checkout=False)
    a.food=[];a.N=3;a.C['kids']=True
    a.vs=dict(a.vs,party_composition=dict(adult_count=2,children=[dict(child_age_band=band)]))
    with C.install(a.sc['date']):
        return a,w,A.action_space(a,w,a.t)


def test_unknown_band_keeps_buffet_and_marks_the_child_fare_unknown():
    a,w,(choices,menus,_,_)=family('unknown')
    buffet=choices['meal:THE_BUFFET']
    assert buffet['price_note']==A.CHILD_FARE_NOTE
    adult=next(p for p in menus['meal:THE_BUFFET'] if p['role']=='MAIN')
    order=dict(items=[dict(sku_id=adult['sku_id'],quantity=2)],total_krw=2*adult['unit_price_krw'])
    with C.install(a.sc['date']):
        checked=A.validate_plan(a,plan(dict(buffet,existing_orders=[order])),choices,menus,[])
    c=checked['contract']
    assert c['unit_price_krw']==2*adult['unit_price_krw'] and c['price_complete'] is False
    [child]=c['unpriced_components']
    assert child['unit_price_krw'] is None and child['price_status']=='CHILD_FARE_UNKNOWN'
    assert child['price_tier']=='CHILD_FARE_UNKNOWN'   # 12/8 S7: scenario summaries group components by tier


def test_known_band_is_priced_and_complete():
    a,w,(choices,menus,_,_)=family('elementary')
    assert 'price_note' not in choices['meal:THE_BUFFET']
    assert any(p['role']=='CHILD_COMPONENT' for p in menus['meal:THE_BUFFET'])
