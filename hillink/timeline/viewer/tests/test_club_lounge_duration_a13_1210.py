"""A13: club tea time and happy hour may be shortened to the session end, down to CLUB_LOUNGE_MIN_STAY_MIN."""
import sys
from pathlib import Path

import pytest

TESTS = Path(__file__).resolve().parent
VIEWER = TESTS.parent
sys.path[:0] = [str(TESTS), str(VIEWER), str(VIEWER.parent / "experiments" / "persona_live"), str(VIEWER.parent)]

from test_agent_world_choices import actor, plan  # noqa: E402
from operator_choice.autonomy_v1 import autonomous_agent as A, candidate_services as C, hotel_runtime as HR  # noqa: E402
from operator_choice.operator_world_v1_1 import declared_assumptions as DA  # noqa: E402

FRIDAY = '2026-09-11'


def club(minute, bands=()):
    a, w = actor(minute, checkout=False)
    a.sc['date'] = FRIDAY; a.club = True; a.N = 2 + len(bands); a.food = []
    a.vs['party_composition'] = dict(adult_count=2, children=[dict(child_age_band=b) for b in bands])
    return a, w


def lounge(a, w):
    choices, menus, excluded, world = A.action_space(a, w, a.t)
    rows = [v for k, v in choices.items() if k.startswith('activity:lounge:')]
    reasons = [r for x in excluded if x.get('action_id') == 'lounge' for r in x.get('reasons', [])]
    return rows, ' '.join(reasons), choices, menus, world


@pytest.mark.parametrize("minute,duration", [
    (983, 34),    # 16:23 -> 16:26~17:00
    (987, 30),    # 16:27 -> exactly the minimum
    (1136, 31),   # 18:56 -> 18:59~19:30
    (900, 50),    # 15:00 -> unchanged
])
def test_shortened_candidate_ends_at_the_session_end(minute, duration):
    assert DA.value('CLUB_LOUNGE_MIN_STAY_MIN') == 30
    a, w = club(minute)
    with C.install(FRIDAY):
        rows, _, *_ = lounge(a, w)
    assert len(rows) == 1 and rows[0]['duration'] == duration and rows[0]['start'] == minute + 3


@pytest.mark.parametrize("minute", [988, 995])   # 16:28, 16:35: under 30 minutes left
def test_no_candidate_under_the_minimum(minute):
    a, w = club(minute)
    with C.install(FRIDAY):
        rows, reasons, *_ = lounge(a, w)
    assert not rows and reasons


def test_breakfast_session_is_not_shortened():
    a, _ = club(560)
    assert HR.lounge_duration(a, 'lounge', 563, 50) == 50          # 276 is not a tea/happy-hour session
    assert HR.lounge_duration(a, 'pool', 990, 50) == 50


def test_child_rule_still_applies_to_a_shortened_happy_hour():
    a, w = club(1136, bands=('elementary',))
    with C.install(FRIDAY):
        rows, reasons, *_ = lounge(a, w)
    assert not rows and 'CLUB_LOUNGE_CHILD_AFTER_1700' in reasons


def test_executing_a_shortened_tea_ends_at_17():
    a, w = club(983)
    with C.install(FRIDAY):
        rows, _, choices, menus, world = lounge(a, w)
        p = plan(rows[0])
        selected = A.validate_plan(a, p, choices, menus, [])
        A._execute(a, w, a.t, selected, p, dict(attempts=[dict(provider=dict(execution='SYNTHETIC_TEST'))]), world)
        rec = next(x for x in reversed(a.log) if x['act'] not in ('move', 'wait'))
        assert rec['loc'] == 'GRAND_CLUB_LOUNGE' and rec['t'] == '16:26' and rec['e'] == '17:00'
        assert a.t >= 1020 and 'lounge' in a.done


def test_once_a_day_rule_planner_check_holds_for_a_shortened_use():
    # The autonomous action space skips repeat checks on purpose (_world_contract_only); the rule planner keeps them.
    a, w = club(983)
    with C.install(FRIDAY):
        why = {}
        assert A.AD.plan_ok(a, 'lounge', a.t, w, why) == 'GRAND_CLUB_LOUNGE'
        a.done.append('lounge')
        assert A.AD.plan_ok(a, 'lounge', a.t, w, why) is None and why['lounge'] == '오늘 이미 이용'
