"""Travel: every place node the engine uses has a building (none silently becomes the Grand), the values come from the
declaration, GOLF pairs are never shorter than going through the Grand or Vista. Small fixes: a WALKEE program reports only
its own reasons, free parking/valet shares keep their list price, an outside option out of its own window says so."""
import collections
import sys
from pathlib import Path

import pytest

TESTS = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS))

from test_buffet_infant_example_1210 import space, C, A  # noqa: E402

AD, H, HR = A.AD, A.H, A.HR
SP = AD.SP
BASE_BLDG_OF = dict(SP.BLDG_OF)   # the table outside C.install's patches
DAYS = ('2026-11-17', '2026-12-19', '2026-10-24')


def engine_nodes():
    found = collections.defaultdict(set)

    def add(node, source):
        if isinstance(node, str) and node and not node.startswith('@'):found[node].add(source)
    for day in DAYS:
        with C.install(day):
            for b in ('GRAND', 'VISTA', 'DOUGLAS'):
                for code, v in SP.ACT.items():add(v[1](b), 'SP.ACT:' + code)
                add(SP.room(b), 'room'), add(SP.lobby(b), 'lobby'), add(SP.pool(b), 'pool')
            for k, v in AD.ENGINE_LOC.items():add(v, 'ENGINE_LOC:' + k)
            for p in H.DATA['products']:add(p.get('program_location'), 'program_location:' + p['sku_id'])
            for k, v in HR.PLAN_VENUE.items():
                if v not in ('ROOM_MEAL', 'POOL', 'SAUNA', 'WALKEE'):add(v, 'PLAN_VENUE:' + k)   # resolved per building elsewhere
            for b, t in (('GRAND', 600), ('DOUGLAS', 1200)):
                a, actions, _ = space(b, day, t, ())
                for o in AD.World(a.sc).engine_world(t).get('offers', []):add(AD.ENGINE_LOC.get(o['id'], o.get('venue')), 'offer:' + o['id'])
                for k, x in actions.items():add(x.get('location'), 'action:' + k)
    return found


def test_every_engine_place_node_has_a_building():
    found = engine_nodes()
    assert len(found) > 25 and {'GOLF_CLUB', 'DOUGLAS_LIBRARY', 'KIDSCLUB'} <= set(found)
    missing = {n: sorted(s)[:3] for n, s in found.items() if n not in BASE_BLDG_OF}
    assert not missing


def test_travel_values_come_from_the_declaration():
    t = SP.DA.value('TRAVEL_MINUTES')
    assert SP.travel_min('GRAND_ROOM', 'GRAND_POOL') == t['same_building'] == 3
    assert SP.travel_min('VISTA_ROOM', 'GRAND_ROOM') == 6 and SP.travel_min('DOUGLAS_ROOM', 'HOTEL_GATE') == 16
    assert {SP.travel_min(SP.room(b), 'GOLF_CLUB') for b in ('GRAND', 'VISTA')} == {18}
    assert SP.travel_min('DOUGLAS_ROOM', 'GOLF_CLUB') == 26
    assert SP.travel_min('DOUGLAS_ROOM', 'DOUGLAS_LIBRARY') == 3   # without C.install's patch too


def test_golf_pairs_are_never_shorter_than_going_through_the_grand_or_vista():
    d = {frozenset((x, y)): m for x, y, m in SP.DA.value('TRAVEL_MINUTES')['pairs']}
    for other in set(BASE_BLDG_OF.values()) - {'GOLF', 'GRAND', 'VISTA'}:
        via = min(d[frozenset(('GOLF', hub))] + d[frozenset((hub, other))] for hub in ('GRAND', 'VISTA'))
        assert d[frozenset(('GOLF', other))] == via, other


def test_a_walkee_program_reports_only_its_own_reasons():
    # 12/19: the adult programs used to carry the kids programme's age rule and another product's sale-day rule
    with C.install('2026-12-19'):
        a, _, _ = space('GRAND', '2026-12-19', 600, ())
        why = {}
        for code in ('hc_program_248', 'hc_program_252', 'hc_program_253'):
            assert AD.plan_ok(a, code, 600, AD.World(a.sc), why) is None
        reasons = {k: set(v.split(':', 1)[1].split(',')) for k, v in why.items()}
        assert 'KIDS_PROGRAM_AGE_REQUIRED' not in reasons['hc_program_248'] | reasons['hc_program_252']
        assert 'KIDS_PROGRAM_AGE_REQUIRED' in reasons['hc_program_253']
        assert 'DATE_OR_SALE_DAY' not in reasons['hc_program_252'] and 'DATE_OR_SALE_DAY' in reasons['hc_program_248']


@pytest.mark.parametrize('building,venue,sku,quantity,list_price', [
    ('GRAND', 'PARKING', 'HC-SRC-GRAND-PARKING-EXTRA', 3, 1000), ('DOUGLAS', 'VALET', 'HC-MENU-254', 2, 28000)])
def test_free_parking_and_valet_shares_keep_their_list_price(building, venue, sku, quantity, list_price):
    day = '2026-09-26'
    with C.install(day):
        a, _, _ = space(building, day, 600, ())
        a.sc['catalog_options'] = dict(a.sc.get('catalog_options') or {}, purchase_orders={a.pid: [
            dict(date=day, venue_id=venue, service_period='booking', items=[dict(sku_id=sku, quantity=quantity)])]})
        n = len(a.log)
        AD.finish(a)
        (row,) = [x for x in a.log[n:] if x['kind'] == 'purchase']
        free = [p for p in row['charge']['sku_contract']['components'] if p.get('included_benefit')]
        assert free and all(p['unit_price_krw'] == 0 and p['original_list_unit_price_krw'] == list_price for p in free)


@pytest.mark.parametrize('code,t', [('outside_dinner', 1350), ('outside_dinner', 1400), ('outside_walk_hangang', 1400),
                                    ('outside_walk_achasan', 1300), ('outside_dinner', 600), ('outside_walk_achasan', 960)])
def test_an_outside_option_out_of_its_window_says_so_day_and_night(code, t):
    with C.install('2026-09-26'):
        a, _, _ = space('GRAND', '2026-09-26', 600, ())
        a.t = t
        why = {}
        assert AD.plan_ok(a, code, t, AD.World(a.sc), why) is None
        assert why[code] == 'OUTSIDE_OPTION_TIME_WINDOW'
