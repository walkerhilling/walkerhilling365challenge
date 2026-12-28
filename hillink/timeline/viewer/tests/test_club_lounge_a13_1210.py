"""A13: club lounge is an entitlement activity at official hours; young children keep the party out of the happy hour only."""
import sys
from pathlib import Path

import pytest

TESTS = Path(__file__).resolve().parent
VIEWER = TESTS.parent
sys.path[:0] = [str(TESTS), str(VIEWER), str(VIEWER.parent / "experiments" / "persona_live"), str(VIEWER.parent)]

from test_agent_world_choices import actor  # noqa: E402
from operator_choice.autonomy_v1 import autonomous_agent as A, candidate_services as C  # noqa: E402
from operator_choice.autonomy_v1 import hotel_catalog as H, hotel_runtime as HR  # noqa: E402


def lounge(day, minute, club=True, bands=()):
    a, w = actor(minute, checkout=False)
    a.sc['date'] = day; a.club = club; a.N = 2 + len(bands)
    a.vs['party_composition'] = dict(adult_count=2, children=[dict(child_age_band=b) for b in bands])
    with C.install(day):
        choices, _, excluded, _ = A.action_space(a, w, a.t)
    offered = [k for k in choices if k.startswith('activity:lounge:')]
    reasons = [r for x in excluded if x.get('action_id') == 'lounge' for r in x.get('reasons', [])]
    return offered, ' '.join(reasons)


def test_official_hours_and_activity_period():
    assert H.sessions(H.BY['HC-GRAND-LOUNGE-277']) == [(780, 1020)]
    assert H.sessions(H.BY['HC-GRAND-LOUNGE-278']) == [(1050, 1170)]
    assert H.BY['HC-GRAND-LOUNGE-278']['unit_price_krw'] == 0 and H.BY['HC-GRAND-LOUNGE-278']['label'] == '그랜드 클럽 라운지 해피아워'
    assert all(HR.period('lounge', t) == 'activity' for t in (420, 810, 1080))


@pytest.mark.parametrize("day", ['2026-09-10', '2026-09-12'])   # Thursday, Saturday
@pytest.mark.parametrize("minute,bands,open_,child_reason", [
    (810, (), True, False),                  # tea time
    (810, ('elementary',), True, True),      # tea stays open; the happy-hour SKU carries the child reason
    (1080, (), True, False),                 # happy hour, formerly excluded as a snack in the dinner period
    (1080, ('elementary',), False, True),
    (1080, ('preschool',), False, True),
    (1080, ('under_36_months',), False, True),
    (1080, ('secondary',), True, False),
    (1080, ('unknown',), True, False),
    (990, (), False, False),                 # 50 minutes fit neither tea time nor happy hour
])
def test_club_guest_lounge(day, minute, bands, open_, child_reason):
    offered, reasons = lounge(day, minute, bands=bands)
    assert bool(offered) is open_
    assert ('CLUB_LOUNGE_CHILD_AFTER_1700' in reasons) is child_reason


def test_non_club_guest_stays_out():
    offered, reasons = lounge('2026-09-10', 1080, club=False)
    assert not offered and 'GRAND_CLUB_ROOM_REQUIRED' in reasons


def test_correction_refuses_a_row_it_did_not_expect():
    import copy
    from operator_choice.autonomy_v1 import official_contracts as OC
    base = copy.deepcopy(H.BASE_DATA)
    next(p for p in base['products'] if p['sku_id'] == 'HC-GRAND-LOUNGE-277')['source_service_windows'] = '13:00-17:00'
    with pytest.raises(ValueError, match='SERVICE_CORRECTION_EXPECTED_VALUE_MISMATCH'):
        OC.reviewed_service_corrections(base, 'x')
    fixed, _ = OC.reviewed_service_corrections(copy.deepcopy(H.BASE_DATA), 'x')
    row = next(p for p in fixed['products'] if p['sku_id'] == 'HC-GRAND-LOUNGE-278')
    assert row['source_service_windows'] == '17:30-19:30' and row['change_history'][-1]['version'] == 'service-corrections-20261210'
