"""A16: a party with any child keeps out of adult-only facilities as a whole, read from party_composition;
without a composition the old kids flag decides, as before."""
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

TESTS = Path(__file__).resolve().parent
VIEWER = TESTS.parent
sys.path[:0] = [str(TESTS), str(VIEWER), str(VIEWER.parent / "experiments" / "persona_live"), str(VIEWER.parent)]

from test_agent_world_choices import actor  # noqa: E402
from operator_choice.autonomy_v1 import autonomous_agent as A, candidate_services as C, party_orders as PO  # noqa: E402

ADULT_ONLY = ('sauna', 'fitness', 'meal:LUX_BAR')


def space(adults, bands, minute=1230):
    a, w = actor(minute, checkout=False); a.food = []
    if adults is None:                      # no composition: N=3 with the kids flag, the old demo input
        a.N = 3; a.C['kids'] = True; a.vs = {k: v for k, v in a.vs.items() if k != 'party_composition'}
    else:
        a.N = adults + len(bands); a.C['kids'] = bool(bands) and a.N >= 3   # comp_of: kids only for N>=3
        a.vs = dict(a.vs, party_composition=dict(adult_count=adults, children=[dict(child_age_band=b) for b in bands]))
    with C.install(a.sc['date']):
        choices, _, excluded, _ = A.action_space(a, w, a.t)
    opened = {k for k in ADULT_ONLY if any(c == k or c.startswith('activity:' + k + ':') for c in choices)}
    return opened, {x['action_id'] for x in excluded}


def test_adults_only_party_keeps_every_adult_facility():
    opened, _ = space(2, ())
    assert opened == set(ADULT_ONLY)


@pytest.mark.parametrize("adults,bands", [
    (1, ('elementary',)),     # 2 people: comp_of gives no kids flag, the old checks let this party in
    (2, ('elementary',)),
    (2, ('secondary',)),
    (2, ('unknown',)),
    (None, None),             # no composition, kids flag: unchanged
])
def test_any_child_keeps_the_whole_party_out(adults, bands):
    opened, excluded = space(adults, bands)
    assert opened == set() and set(ADULT_ONLY) <= excluded


def test_minor_bands_reads_the_composition_before_the_flag():
    stale = SimpleNamespace(vs=dict(party_composition=dict(adult_count=2, children=[])), C=dict(kids=True))
    assert PO.minor_bands(stale) == []
    assert PO.minor_bands(SimpleNamespace(vs={}, C=dict(kids=True))) == ['unknown']
    assert PO.minor_bands(SimpleNamespace(vs={}, C=dict(kids=False))) == []
