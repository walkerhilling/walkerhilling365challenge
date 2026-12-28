"""A29: LUX BAR closes at 01:00 (past midnight) and in-room dining keeps the official menu hours.
The day end stays 24:00, so a bar visit that would end after midnight is not a candidate (declared limit)."""
import re
import sys
from datetime import datetime
from pathlib import Path

import pytest

TESTS = Path(__file__).resolve().parent
VIEWER = TESTS.parent
sys.path[:0] = [str(TESTS), str(VIEWER), str(VIEWER.parent / "experiments" / "persona_live"), str(VIEWER.parent)]

import walkerhill_timeline_validator as V  # noqa: E402
from test_buffet_infant_example_1210 import space  # noqa: E402
from operator_choice.autonomy_v1 import autonomous_agent as A, candidate_services as C, hotel_catalog as H  # noqa: E402
from operator_choice.operator_world_v1_1 import stay_planner as SP  # noqa: E402

OC = VIEWER.parent / "experiments" / "persona_live" / "operator_choice"
DAY = '2026-11-17'


def test_window_minutes_carries_the_close_past_midnight():
    (bar,) = V.WALKERHILL_VENUE_WINDOWS['LUX_BAR']
    assert V.window_minutes(bar) == (1200, 1500)
    # LUX_BAR is the only window that crosses midnight; every other one keeps its plain minutes
    for venue, ws in V.WALKERHILL_VENUE_WINDOWS.items():
        for w in ws:
            if venue != 'LUX_BAR':
                assert V.window_minutes(w) == (w.open_at.hour * 60 + w.open_at.minute, w.close_at.hour * 60 + w.close_at.minute)
    assert SP.WIN['LUX_BAR'] == [(1200, 1500)]


def test_close_at_is_turned_into_minutes_only_through_window_minutes():
    # a bare close_at.hour*60 would read 01:00 as 60 and close the bar all day
    for rel in ('autonomy_v1/candidate_services.py', 'operator_world_v1_1/stay_planner.py'):
        assert not re.search(r'close_at\.hour', (OC / rel).read_text(encoding='utf-8')), rel


@pytest.mark.parametrize('minute,duration,eligible', [
    (1380, 60, True),    # 23:00-24:00
    (1410, 60, True),    # 23:30-00:30: the bar is open; the day end, not the window, removes it (below)
    (1470, 30, True),    # 00:30-01:00
    (1471, 30, False),   # ends after 01:00
    (1199, 60, False),   # before 20:00
])
def test_service_check_reads_the_bar_open_until_01(minute, duration, eligible):
    r = C.service_check('LUX_BAR', DAY, minute, duration)
    assert (r['eligible'] and r['planning_viability'] == 'AVAILABLE_NOW') is eligible


def seg(t_in, t_out):
    return V.TimelineSegment(state='DINING', location='LUX_BAR', venue='LUX_BAR', t_in=t_in, t_out=t_out)


@pytest.mark.parametrize('t_in,t_out,ok', [
    (datetime(2026, 11, 17, 23, 0), datetime(2026, 11, 18, 0, 0), True),     # ends at 24:00
    (datetime(2026, 11, 17, 23, 30), datetime(2026, 11, 18, 0, 30), True),   # crosses midnight
    (datetime(2026, 11, 18, 0, 30), datetime(2026, 11, 18, 0, 55), True),    # after midnight: the previous day's window
    (datetime(2026, 11, 17, 23, 30), datetime(2026, 11, 18, 1, 30), False),  # past 01:00
    (datetime(2026, 11, 18, 1, 30), datetime(2026, 11, 18, 2, 0), False),
    (datetime(2026, 11, 17, 19, 30), datetime(2026, 11, 17, 20, 30), False),
])
def test_validator_window_runs_into_the_next_day(t_in, t_out, ok):
    assert V._fits_any_window(seg(t_in, t_out))[0] is ok


@pytest.mark.parametrize('t', [1380, 1410])
def test_day_end_24_removes_a_bar_visit_ending_after_midnight(t):
    # D1: the model path day still ends at 24:00, so 23:00 (3 min walk, 60 min) and 23:30 drop by the day end
    with C.install(DAY):
        a, actions, _ = space('GRAND', DAY, t, ())
        _, _, excluded, _ = A.action_space(a, A.AD.World(a.sc), t)
    assert 'meal:LUX_BAR' not in actions
    assert {'action_id': 'meal:LUX_BAR', 'reasons': ['VISIT_END_WITH_TRAVEL_OVERLAP']} in excluded


def test_bar_before_the_day_end_is_still_a_candidate_window():
    with C.install(DAY):
        a, _, _ = space('GRAND', DAY, 1320, ())
        _, _, excluded, _ = A.action_space(a, A.AD.World(a.sc), 1320)
    assert {'action_id': 'meal:LUX_BAR', 'reasons': ['VISIT_END_WITH_TRAVEL_OVERLAP']} not in excluded


BREAKFAST = ('HC-IRD-RS_BREAKFAST_KOREAN', 'HC-IRD-RS_BREAKFAST_AMERICAN', 'HC-IRD-RS_MORNING_BREAD_SET', 'HC-IRD-RS_EGG_DISH')
ALL_DAY = ('HC-MENU-082', 'HC-MENU-083', 'HC-IRD-RS_CLUB_SANDWICH', 'HC-IRD-RS_CHEESE_BURGER', 'HC-IRD-RS_SEAFOOD_SPAGHETTI',
           'HC-IRD-RS_LUNCH_PASTA', 'HC-IRD-RS_LUNCH_SANDWICH')
UNCHANGED = {'HC-IRD-RS_GALBITANG': '06:00-24:00', 'HC-IRD-RS_CHICKEN_FAMILY_SET': '11:00-23:00',
             'HC-IRD-RS_INROOM_FAMILY_SET': '10:00-23:00', 'HC-IRD-RS_SCHWEINSHAXEN_SET': '10:00-21:30'}


def test_in_room_windows_follow_the_official_menu_and_nothing_else_changes():
    assert {s: H.BY[s]['source_service_windows'] for s in BREAKFAST} == dict.fromkeys(BREAKFAST, '06:00-10:00')
    assert {s: H.BY[s]['source_service_windows'] for s in ALL_DAY} == dict.fromkeys(ALL_DAY, '10:00-24:00')
    assert {s: H.BY[s]['source_service_windows'] for s in UNCHANGED} == UNCHANGED
    for s in BREAKFAST + ALL_DAY:   # id, label and price stay; the change is recorded
        assert H.BY[s]['change_history'][-1]['reason'] == 'OFFICIAL_IN_ROOM_DINING_MENU_HOURS'


def window_reasons(sku, a, t, duration):
    # only the hours check; breakfast opt-in and meal-period reasons are other rules
    return [r for r in H.eligible(H.BY[sku], a, t, duration) if r == 'SERVICE_OR_COMPLETION_WINDOW']


def test_catalog_eligibility_at_the_official_hours():
    with C.install(DAY):
        a, _, _ = space('GRAND', DAY, 390, ())
        assert window_reasons('HC-IRD-RS_BREAKFAST_KOREAN', a, 390, 40) == []    # 06:30 breakfast
        assert window_reasons('HC-MENU-082', a, 480, 40) != []                    # 08:00 all-day item: not yet
        assert window_reasons('HC-MENU-082', a, 600, 40) == []                    # 10:00
        assert window_reasons('HC-IRD-RS_GALBITANG', a, 480, 40) == []            # galbitang keeps 06:00
        assert window_reasons('HC-MENU-082', a, 1395, 40) == []                   # 23:15 + 40 = 23:55
        assert window_reasons('HC-MENU-082', a, 1425, 40) != []                   # 23:45: would end after 24:00
