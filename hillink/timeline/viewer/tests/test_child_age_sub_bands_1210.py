"""Age sub-bands (Korean age): preschool_upper reads as 'preschool' and elementary_lower / elementary_upper as 'elementary'
everywhere except the age-list rules: the 6~10 program rule, which a whole party passes only when every child's band is
listed, and the 6-or-older rule. The entered value reaches the judgment input."""
import copy
import json
import re
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

TESTS = Path(__file__).resolve().parent
VIEWER = TESTS.parent
sys.path[:0] = [str(TESTS), str(VIEWER), str(VIEWER.parent / "experiments" / "persona_live"), str(VIEWER.parent)]

from test_kids_art_class_a35_1210 import guest  # noqa: E402
from operator_choice.autonomy_v1 import agent_experience as X, hotel_catalog as H, party_orders as PO  # noqa: E402
from operator_choice.operator_world_v1_1 import declared_assumptions as DA  # noqa: E402

AGE = 'KIDS_PROGRAM_AGE_REQUIRED'
DECLARE = {'HC-WALKEE-KIDS-ART': 'RESERVATION_NOT_CONFIRMED_OR_VIRTUALLY_DECLARED', 'HC-MENU-253': 'PROGRAM_OPERATION_AND_RESERVATION_DECLARATION_REQUIRED'}
# (sku, date, minute, duration): a sale day and hour each program is open
PROGRAMS = {'HC-WALKEE-KIDS-ART': ('2026-12-11', 690, 40), 'HC-MENU-253': ('2026-11-28', 1030, 60)}
SIX_TO_TEN = DA.value('CHILD_BANDS_AGED_6_TO_10')
SIX_PLUS = DA.value('CHILD_BANDS_AGED_6_OR_OLDER')
NEW = PO.BASE_BAND   # sub-band -> the band every other rule reads
SIX_TO_TEN_SKUS = {k for k, p in H.BY.items() if '6~10세' in p.get('source_unit', '')}
SIX_PLUS_SKUS = {k for k, p in H.BY.items() if '6세 이상' in p.get('source_unit', '')}


def age_list_skus(new):
    """Products whose result may differ from the base band: the age-list rules a sub-band is listed in."""
    return (SIX_TO_TEN_SKUS if new in SIX_TO_TEN else set()) | (SIX_PLUS_SKUS if new in SIX_PLUS and NEW[new] not in SIX_PLUS else set())


def family(day, bands, reserved, building='GRAND'):
    a = guest(day, building=building, bands=bands, reserved=False)
    if reserved:
        a.sc['catalog_options'] = dict(a.sc.get('catalog_options') or {}, virtual_reservations={a.pid: [*PROGRAMS, 'HC-MENU-249', 'HC-MENU-251']})
    return a


def test_band_list_holds_the_sub_bands_and_validation_keeps_the_entered_value():
    assert PO.BANDS == ('under_36_months', 'preschool', 'preschool_upper', 'elementary', 'elementary_lower', 'elementary_upper', 'secondary', 'unknown')
    assert PO.BASE_BAND == {'preschool_upper': 'preschool', 'elementary_lower': 'elementary', 'elementary_upper': 'elementary'}
    src = (Path(PO.__file__)).read_text(encoding='utf-8')
    assert re.search(r"^BANDS = \(.*\)$", src, re.M)   # one tuple literal on one line: other checks read it as text
    for b in PO.BANDS:
        out = PO.validate({'party_composition': dict(adult_count=2, children=[dict(child_age_band=b)])}, 3)
        assert out['party_composition']['children'] == [dict(child_age_band=b)]


def test_the_age_lists_are_the_decided_ones():
    assert SIX_TO_TEN == ['preschool_upper', 'elementary_lower']   # Korean age 7~11
    assert SIX_PLUS == ['preschool_upper', 'elementary', 'elementary_lower', 'elementary_upper', 'secondary']


@pytest.mark.parametrize('band', PO.BANDS)
def test_only_korean_age_seven_to_eleven_is_inside_six_to_ten(band):
    assert PO.all_children_in(family('2026-12-11', (band,), True), SIX_TO_TEN) is (band in ('preschool_upper', 'elementary_lower'))


def test_no_child_and_a_kids_flag_without_a_composition_are_not_inside():
    assert PO.all_children_in(family('2026-12-11', (), True), SIX_TO_TEN) is False
    a = family('2026-12-11', (), True); a.vs.pop('party_composition'); a.C = dict(a.C, kids=True)
    assert PO.all_children_in(a, SIX_TO_TEN) is False


@pytest.mark.parametrize('reserved', (True, False))
@pytest.mark.parametrize('band', PO.BANDS)
@pytest.mark.parametrize('sku', sorted(PROGRAMS))
def test_six_to_ten_programs_open_only_to_a_known_six_to_ten_child_with_a_declared_reservation(sku, band, reserved):
    day, t, dur = PROGRAMS[sku]
    a = family(day, (band,), reserved)
    why = H.eligible(H.BY[sku], a, t, dur, None)
    inside = band in ('preschool_upper', 'elementary_lower')
    assert (AGE in why) is (not inside)
    assert ('AGE_QUALIFICATION_UNKNOWN_OR_INELIGIBLE' in why) is (band in ('under_36_months', 'preschool', 'unknown'))
    assert (DECLARE[sku] in why) is (not reserved)
    offered = [c for c in H.orders(a, 'WALKEE', t, dur, None)[0] if c['components'][0]['sku_id'] == sku]
    assert bool(offered) is (inside and reserved)
    if offered:
        assert why == []


@pytest.mark.parametrize('sku', sorted(PROGRAMS))
def test_the_party_is_not_split_and_each_child_pays_the_child_price(sku):
    day, t, dur = PROGRAMS[sku]
    for mixed in (('elementary_lower', 'elementary'), ('preschool_upper', 'preschool')):
        assert AGE in H.eligible(H.BY[sku], family(day, mixed, True), t, dur, None), mixed
    a = family(day, ('preschool_upper', 'elementary_lower'), True)
    (c,) = [c for c in H.orders(a, 'WALKEE', t, dur, None)[0] if c['components'][0]['sku_id'] == sku]
    unit = H.BY[sku]['unit_price_krw']
    assert [(x['sku_id'], x['billing_quantity']) for x in c['components']] == [(sku, 2)]   # two children, no adult line
    assert c['unit_price_krw'] == 2 * unit and c['participant_count'] == 4


def _orders(a, venue, t, dur, period):
    try:
        return H.orders(a, venue, t, dur, period)
    except ValueError as e:
        return repr(e)


# '6세 이상' (walk tour, line 249) and '만 6세 이상' (forest, 251), each on a sale day and hour
SIX_PLUS_PRODUCTS = {'HC-MENU-249': ('2026-10-30', 980, 40), 'HC-MENU-251': ('2026-10-31', 570, 70)}
SIX_PLUS_PASS = {'under_36_months': False, 'preschool': False, 'preschool_upper': True, 'elementary': True,
                 'elementary_lower': True, 'elementary_upper': True, 'secondary': True, 'unknown': False}


@pytest.mark.parametrize('band', PO.BANDS)
@pytest.mark.parametrize('sku', sorted(SIX_PLUS_PRODUCTS))
def test_six_or_older_products_pass_by_band(sku, band):
    assert '6세 이상' in H.BY[sku]['source_unit']
    day, t, dur = SIX_PLUS_PRODUCTS[sku]
    why = H.eligible(H.BY[sku], family(day, (band,), True), t, dur, None)
    assert ('AGE_QUALIFICATION_UNKNOWN_OR_INELIGIBLE' in why) is (not SIX_PLUS_PASS[band]), why
    assert why == [] or not SIX_PLUS_PASS[band]   # the sale day and hour pass, so the band decides


def test_six_or_older_keeps_out_a_kids_flag_without_a_composition_and_adult_only_products_keep_out_every_child():
    day, t, dur = SIX_PLUS_PRODUCTS['HC-MENU-251']
    a = family(day, (), True); a.vs.pop('party_composition'); a.C = dict(a.C, kids=True)
    assert 'AGE_QUALIFICATION_UNKNOWN_OR_INELIGIBLE' in H.eligible(H.BY['HC-MENU-251'], a, t, dur, None)
    for sku in ('HC-MENU-248', 'HC-MENU-250', 'HC-MENU-231'):   # 20세 이상 · 17세 이상 · sauna
        for band in PO.BANDS:
            assert 'AGE_QUALIFICATION_UNKNOWN_OR_INELIGIBLE' in H.eligible(H.BY[sku], family(day, (band,), True), t, dur, None), (sku, band)


def _without(result, skus):
    if isinstance(result, str) or not skus:
        return result
    choices, excluded = result
    return ([c for c in choices if c['components'][0]['sku_id'] not in skus],
            [x for x in excluded if x.get('sku_id') not in skus])


@pytest.mark.parametrize('new', NEW)
def test_sub_bands_price_and_offer_like_their_base_band_at_every_catalog_venue(new):
    venues = sorted({p['venue_id'] for p in H.DATA['products']})
    slots = ((480, 60, 'breakfast'), (720, 70, 'lunch'), (900, 60, None), (1110, 90, 'dinner'))
    seen = 0
    for day in ('2026-11-28', '2026-12-11'):
        for building in ('GRAND', 'VISTA'):   # Douglas rooms: the product-rule sweep below
            for kids in ((new,), (new, 'under_36_months')):
                for venue in venues:
                    for t, dur, period in slots:
                        old = [NEW.get(b, b) for b in kids]
                        got = _orders(family(day, kids, True, building), venue, t, dur, period)
                        want = _orders(family(day, old, True, building), venue, t, dur, period)
                        got, want = _without(got, age_list_skus(new)), _without(want, age_list_skus(new))
                        dump = json.dumps(got, ensure_ascii=False, sort_keys=True, default=str)
                        assert new not in dump, (venue, t)   # contracts carry the base band
                        assert dump == json.dumps(want, ensure_ascii=False, sort_keys=True, default=str), (day, building, kids, venue, t)
                        seen += bool(got[0]) if not isinstance(got, str) else 0
    assert seen > 100


@pytest.mark.parametrize('new', NEW)
def test_sub_bands_pass_every_product_rule_like_their_base_band(new):
    skip = age_list_skus(new)
    for day in ('2026-11-28', '2026-12-11'):
        for building in ('GRAND', 'VISTA', 'DOUGLAS'):
            for club in (False, True):
                for kids in ((new,), (new, 'secondary')):
                    old = tuple(NEW.get(b, b) for b in kids)
                    a, b = family(day, kids, True, building), family(day, old, True, building)
                    a.club = b.club = club
                    for t, dur, period in ((480, 60, 'breakfast'), (720, 70, 'lunch'), (1110, 90, 'dinner')):
                        for sku, p in H.BY.items():
                            if sku in skip:
                                continue
                            assert H.eligible(p, a, t, dur, period, True) == H.eligible(p, b, t, dur, period, True), (sku, day, building, kids, t)


@pytest.mark.parametrize('new', NEW)
def test_judgment_input_shows_the_entered_band(new):
    a = family('2026-12-11', (new,), False)
    assert X.visit(a)['party']['children'] == [dict(child_age_band=new)]
    assert PO.party(a)['children'] == [dict(child_age_band=NEW[new])]
    assert a.vs['party_composition']['children'] == [dict(child_age_band=new)]   # the rules' copy never rewrites the input


from test_judgment_input_snapshot_1210 import CASES, RH, registry, run_case  # noqa: E402,F401


@pytest.mark.parametrize('new', NEW)
def test_a_family_run_matches_the_base_band_apart_from_the_shown_band(new, registry, tmp_path, monkeypatch):
    """Whole run path on a kids-art sale day: same candidates, prices and choices; only the shown band and hashes differ."""
    runs = {}
    for band in (NEW[new], new):
        row, profile = copy.deepcopy(CASES['vista_1n_adult2_elementary1'])
        row['start_date'] = '2026-12-11'
        row['visit_conditions']['party_composition']['children'] = [dict(child_age_band=band)]
        monkeypatch.setitem(CASES, band, (RH._validate_row(row), profile))
        (tmp_path / band).mkdir()
        _, decisions, _ = run_case(band, registry, tmp_path / band)
        runs[band] = decisions
    shown = [d['input_context']['visit']['party']['children'] for d in runs[new] if d.get('phase') != 'breakfast']
    assert shown and all(x == [dict(child_age_band=new)] for x in shown)
    def same(ds):
        text = json.dumps([{k: v for k, v in d.items() if k not in ('input_sha256', 'attempts')} for d in ds], ensure_ascii=False)
        text = re.sub(r'"target_input_sha256": "[0-9a-f]{64}"', '', text).replace(new, NEW[new])   # A21: the previous judgment's input_sha256
        # the age-list rules' own reasons (merged into the program rows' reason text) are the only expected difference
        listed = (['KIDS_PROGRAM_AGE_REQUIRED'] if new in SIX_TO_TEN else []) + (['AGE_QUALIFICATION_UNKNOWN_OR_INELIGIBLE'] if new in SIX_PLUS and NEW[new] not in SIX_PLUS else [])
        for code in listed:
            text = re.sub(code + ',?', '', text)
        return text
    assert same(runs[new]) == same(runs[NEW[new]])
