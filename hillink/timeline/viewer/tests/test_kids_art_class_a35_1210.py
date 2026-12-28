"""A35: kids art class (HC-WALKEE-KIDS-ART) - added SKU, Grand/Vista guests only, Forest Park, and the 6~10 age rule that keeps it out."""
import json
import sys
from pathlib import Path

import pytest

TESTS = Path(__file__).resolve().parent
VIEWER = TESTS.parent
sys.path[:0] = [str(TESTS), str(VIEWER), str(VIEWER.parent / "experiments" / "persona_live"), str(VIEWER.parent)]

from test_agent_world_choices import actor  # noqa: E402
from operator_choice.autonomy_v1 import autonomous_agent as A, candidate_services as C, hotel_catalog as H, hotel_runtime as HR  # noqa: E402

SKU = 'HC-WALKEE-KIDS-ART'
CODE = 'hc_program_' + SKU
FRIDAY_DEC, FRIDAY_NOV = '2026-12-11', '2026-11-20'
AGE = 'KIDS_PROGRAM_AGE_REQUIRED'


def guest(day, building='GRAND', bands=('elementary',), reserved=True):
    a, _ = actor(690 - 10, checkout=False)
    a.sc['date'] = day; a.B = building; a.room = a.loc = building + '_ROOM'
    a.N = 2 + len(bands); a.food = []
    a.vs['party_composition'] = dict(adult_count=2, children=[dict(child_age_band=b) for b in bands])
    if reserved:
        a.sc['catalog_options'] = dict(a.sc.get('catalog_options') or {}, virtual_reservations={a.pid: [SKU]})
    return a


def reasons(a):
    return H.eligible(H.BY[SKU], a, 690, 40, None)


def test_catalog_row_is_added_with_the_official_values():
    p = H.BY[SKU]
    assert len(H.BY) == 418 and SKU not in H.PRE_REVIEWED_SKUS
    assert (p['venue_id'], p['role'], p['unit_price_krw'], p['billing_unit'], p['price_tier']) == ('WALKEE', 'ACTIVITY', 30000, 'person', 'OFFICIAL')
    assert (p['source_day_rule'], p['source_service_windows'], p['valid_from'], p['valid_until']) == ('금토일', '11:30-12:10', '2026-12-01', '2027-02-28')
    assert p['requires_reservation'] and p['program_location'] == 'FOREST_PARK' and '6~10세' in p['source_unit']
    editor = json.loads((VIEWER / 'static/sku_scenario_options.json').read_text())
    row = next(x for x in editor['products'] if x['sku_id'] == SKU)
    assert row['price_tier'] == 'OFFICIAL' and row['unit_price_krw'] == 30000


def test_reserved_family_on_a_december_friday_is_kept_out_by_age_only():
    why = reasons(guest(FRIDAY_DEC))
    assert why == [AGE]   # sale day, hours, guest, building and reservation all pass; an 'elementary' child's age is unknown


def test_outside_the_posted_sale_period_it_is_not_a_sale_day():
    assert 'DATE_OR_SALE_DAY' in reasons(guest(FRIDAY_NOV))


def test_adults_only_party_still_gets_the_age_reason():
    why = reasons(guest(FRIDAY_DEC, bands=()))
    assert AGE in why


def test_douglas_guests_are_not_eligible():
    why = reasons(guest(FRIDAY_DEC, building='DOUGLAS'))
    assert 'KIDS_ART_GRAND_VISTA_GUEST_ONLY' in why
    assert 'KIDS_ART_GRAND_VISTA_GUEST_ONLY' not in reasons(guest(FRIDAY_DEC, building='VISTA'))


def test_without_a_reservation_declaration_the_program_rule_blocks():
    assert 'PROGRAM_OPERATION_AND_RESERVATION_DECLARATION_REQUIRED' in reasons(guest(FRIDAY_DEC, reserved=False))


def test_program_keys_and_places():
    assert sorted(HR.PROGRAMS) == [f'hc_program_{n}' for n in range(248, 254)] + [CODE]
    a = guest(FRIDAY_DEC)
    with C.install(FRIDAY_DEC):
        for code, p in HR.PROGRAMS.items():
            place = 'FOREST_PARK' if code == CODE else 'AG_GARDEN'
            assert HR.loc(a, 'WALKEE', p) == A.AD.SP.ACT[code][1](a.B) == place, code
    assert HR.loc(a, 'WALKEE') == 'AG_GARDEN'


def test_action_space_leaves_the_age_reason():
    a = guest(FRIDAY_DEC)
    with C.install(FRIDAY_DEC):
        choices, _, excluded, _ = A.action_space(a, A.AD.World(a.sc), a.t)
    assert not any(SKU in k for k in choices)
    why = ' '.join(r for x in excluded if x.get('action_id') == CODE for r in x.get('reasons', []))
    assert AGE in why, why


@pytest.mark.parametrize("day,expected", [(FRIDAY_DEC, {AGE}), ('2026-09-11', {AGE, 'DATE_OR_SALE_DAY'})])
def test_before_checkin_the_reason_is_the_product_not_the_guest_only_place(day, expected):
    a = guest(day)
    a.checked_in = False; a.phase = 'arrival'; a.loc = 'GRAND_LOBBY'
    with C.install(day):
        _, _, excluded, _ = A.action_space(a, A.AD.World(a.sc), a.t)
    why = [r for x in excluded if x.get('action_id') == CODE for r in x.get('reasons', [])]
    assert len(why) == 1 and why[0].startswith('HC_NO_ELIGIBLE_PRODUCT:'), why
    assert expected <= set(why[0].split(':', 1)[1].split(',')), why
    assert not any('투숙객' in r or '비투숙' in r for r in why)


def test_the_product_is_quoted_at_forest_park_and_excluded_by_its_own_row():
    # an automatic_choice=False row would never be quoted; the row must reach H.orders and carry its own reasons
    a = guest(FRIDAY_DEC)
    with C.install(FRIDAY_DEC):
        _, excluded = HR.quote(a, 'WALKEE', 680, 40, 'activity', C, H.BY[SKU])
    assert [x['reasons'] for x in excluded if x.get('sku_id') == SKU] == [[AGE]]
