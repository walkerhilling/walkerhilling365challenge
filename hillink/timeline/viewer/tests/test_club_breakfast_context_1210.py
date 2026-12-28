"""클럽 조식 맥락(12/10): 판단 입력의 조식 권리(visit.breakfast)가 그날 조식 후보의 포함 장소·인원과 같다."""
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

TESTS = Path(__file__).resolve().parent
sys.path[:0] = [str(TESTS), str(TESTS.parent), str(TESTS.parent.parent / "experiments" / "persona_live"), str(TESTS.parent.parent)]

from test_agent_world_choices import actor  # noqa: E402
from operator_choice.autonomy_v1 import autonomous_agent as A, candidate_services as C, breakfast_policy as BP  # noqa: E402
from operator_choice.autonomy_v1 import agent_experience as X  # noqa: E402
from operator_choice.operator_world_v1_1 import turn_candidate as TC  # noqa: E402

THU, SAT, HOLIDAY = '2026-09-10', '2026-09-12', '2026-09-24'   # 9/24 평일 공휴일(추석)


def morning(day, adults, bands=(), club=True):
    """조식 판단 시점의 후보와 그 순간의 조식 맥락."""
    a, w = actor(minute=480, checkout=False)
    a.sc['date'] = day; w.sc = dict(w.sc, date=day); a.club = club
    a.N = adults + len(bands); a.meals['breakfast'] = False; a.food = []
    a.vs = dict(a.vs, party_composition=dict(adult_count=adults, children=[dict(child_age_band=b) for b in bands]))
    seen = {}
    with C.install(day):
        inner = TC.turn_world
        def spy(*x, **k):
            r = inner(*x, **k)
            if (x[0] if x else k.get('turn')) == 'breakfast':
                seen.update(offers={o['id']: o for o in r[0]['offers']}, context=X.breakfast_context(a))
            return r
        with patch.object(TC, 'turn_world', spy):
            A.AD.breakfast_step(a, w, a.t)
    return seen['offers'], seen['context'], a


def default(a):
    return dict(policy=BP.policy(a.sc), plan=BP.plan(a.vs, a.sc), covered_adults=BP.covered_adults(a),
                whole_party_covered=BP.whole_party_covered(a), event_override=a.sc.get('breakfast_entitlement_override'),
                source='CURRENT_SIMULATED_ROOM_PACKAGE_CONTRACT_NOT_HISTORICAL_ENTITLEMENT')


def included(offer):
    c = offer['sku_contract']
    base = [p['billing_quantity'] for p in c['components'] if p['unit_price_krw'] == 0]
    return sum(base), len(c['components']) - len(base), len(c['unpriced_components'])


@pytest.mark.parametrize("adults,bands", [(2, ()), (3, ()), (2, ('elementary',)), (2, ('secondary', 'preschool'))])
@pytest.mark.parametrize("day", [SAT, HOLIDAY])
def test_weekend_and_holiday_context_matches_the_lounge_candidate(day, adults, bands):
    offers, ctx, _ = morning(day, adults, bands)
    lounge = offers['CLUB_LOUNGE_BREAKFAST']
    covered, priced_extra, unpriced = included(lounge)
    assert ctx['venue'] == lounge['venue'] == 'GRAND_CLUB_LOUNGE'
    assert ctx['covered_persons'] == covered and ctx['extra_persons'] + ctx['over_limit_persons'] == priced_extra + unpriced
    assert ctx['whole_party_covered'] is lounge['hc_included']
    assert 'covered_adults' not in ctx


def test_weekday_club_with_an_extra_person_names_the_buffet():
    offers, ctx, _ = morning(THU, 3)
    covered, priced_extra, _ = included(offers['BREAKFAST_BUFFET'])
    assert ctx['venue'] == offers['BREAKFAST_BUFFET']['venue'] and (ctx['covered_persons'], ctx['extra_persons']) == (covered, priced_extra) == (2, 1)
    assert ctx['whole_party_covered'] is False


@pytest.mark.parametrize("club", [True, False])
def test_weekday_full_club_and_non_club_keep_the_default_context(club):
    _, ctx, a = morning(THU, 2, club=club)
    assert ctx == default(a) and list(ctx) == list(default(a))
