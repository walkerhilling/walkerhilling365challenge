"""12/7 team decisions: LUX_BAR and LE_PASSAGE are one snack-menu candidate each; the bar is exempt
from the 90-minute recent-meal block (the bakery too since 12/8, PR #14 B5; since 12/8 decision 1 only for orders not
judged MEAL); the bar admits no minors, whatever the child's age band."""
from test_agent_world_choices import actor, plan
from operator_choice.autonomy_v1 import autonomous_agent as A, candidate_services as C


def space(minute, food, children=None):
    a,w=actor(minute=minute,checkout=False)
    a.food=food
    if children is not None:
        a.N=2+len(children);a.C['kids']=True
        a.vs=dict(a.vs,party_composition=dict(adult_count=2,children=children))
    with C.install(a.sc['date']):
        return a,A.action_space(a,w,a.t)


def test_bar_is_one_snack_menu_right_after_dinner():
    a,(choices,menus,excluded,_)=space(1230,[(1170,'MYONGWOLGWAN')])   # dinner ended 19:30, now 20:30
    bar=[k for k,v in choices.items() if v.get('venue')=='LUX_BAR' or v.get('location')=='LUX_BAR']
    assert bar==['meal:LUX_BAR'] and choices['meal:LUX_BAR']['period']=='snack'
    skus={p['sku_id'] for p in menus['meal:LUX_BAR']}
    jamon='HC-PDF-20260814-LUX_BAR-JAMON'
    assert {'HC-MENU-209',jamon}<=skus and 'HC-MENU-216' not in skus   # Bottle Zone stays manual
    assert 'HC-PDF-20260814-LUX_BAR-BURGER' not in skus   # 12/8 decision 1: a MEAL dish keeps the 90-minute block
    total=A.H.BY[jamon]['unit_price_krw']+2*29000
    order=dict(items=[dict(sku_id=jamon,quantity=1),dict(sku_id='HC-MENU-209',quantity=2)],total_krw=total)
    checked=A.validate_plan(a,plan(dict(choices['meal:LUX_BAR'],existing_orders=[order])),choices,menus,[])
    assert checked['contract']['unit_price_krw']==total


def test_bakery_is_open_right_after_a_meal_and_is_a_snack_menu():
    # 12/8 PR #14 B5: like the bar, the bakery is not closed by the 90-minute recent-meal rule (was blocked on 12/7).
    _,(choices,_,excluded,_)=space(900,[(860,'THE_BUFFET')])
    assert 'meal:LE_PASSAGE' in choices
    _,(choices,menus,_,_)=space(900,[(700,'THE_BUFFET')])
    assert choices['meal:LE_PASSAGE']['period']=='snack'
    assert 'HC-COL-20261207-LE_PASSAGE-SOBORO' in {p['sku_id'] for p in menus['meal:LE_PASSAGE']}


def test_bar_admits_no_minor_in_any_age_band():
    for band in ('under_36_months','preschool','elementary','secondary','unknown'):
        _,(choices,_,excluded,_)=space(1230,[],[dict(child_age_band=band)])
        assert 'meal:LUX_BAR' not in choices, band
        assert any('ADULT_VENUE_MINOR' in x['reasons'] for x in excluded if x['action_id']=='meal:LUX_BAR'), band
    _,(choices,_,_,_)=space(1230,[])
    assert 'meal:LUX_BAR' in choices


def test_one_adult_with_one_child_is_kept_out_of_the_bar_too():
    # 12/8 PR #14 M3: comp_of sets kids only for N>=3, so a declared 1+1 party used to get into the bar.
    a,w=actor(minute=1230,checkout=False)
    a.food=[];a.N=2;a.C['kids']=False
    a.vs=dict(a.vs,party_composition=dict(adult_count=1,children=[dict(child_age_band='elementary')]))
    with C.install(a.sc['date']):
        choices,_,excluded,_=A.action_space(a,w,a.t)
    assert 'meal:LUX_BAR' not in choices
    assert any('ADULT_VENUE_MINOR' in x['reasons'] for x in excluded if x['action_id']=='meal:LUX_BAR')
    a.vs=dict(a.vs,party_composition=dict(adult_count=2,children=[]))   # declared adults only, even with a stale kids flag
    a.C['kids']=True
    with C.install(a.sc['date']):
        choices,_,_,_=A.action_space(a,w,a.t)
    assert 'meal:LUX_BAR' in choices
