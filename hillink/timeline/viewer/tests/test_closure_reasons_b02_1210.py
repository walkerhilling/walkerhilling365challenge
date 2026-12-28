"""B02: a venue with hours but no window today and a venue without hour data leave different reasons; closure days never read as 'no data'."""
import sys
from pathlib import Path

import pytest

TESTS = Path(__file__).resolve().parent
VIEWER = TESTS.parent
sys.path[:0] = [str(TESTS), str(VIEWER), str(VIEWER.parent / "experiments" / "persona_live"), str(VIEWER.parent)]

from test_agent_world_choices import actor  # noqa: E402
from operator_choice.autonomy_v1 import autonomous_agent as A, candidate_services as C  # noqa: E402

NO_DATA = '운영시간 자료 없음'
GRAND, VISTA = 'GRAND_FITNESS_REGULAR_CLOSURE_3RD_TUESDAY', 'VISTA_WELLNESS_REGULAR_CLOSURE_2ND_WEDNESDAY'


def reasons(building, day, before_checkin=False):
    a, _ = actor(600, checkout=False)
    a.food = []; a.B = building; a.room = a.loc = building + '_ROOM'; a.sc['date'] = day
    if before_checkin:
        a.checked_in = False; a.phase = 'arrival'; a.loc = building + '_LOBBY'
    with C.install(day):
        choices, _, excluded, _ = A.action_space(a, A.AD.World(a.sc), a.t)
    out = {}
    for x in excluded:
        if not x.get('sku_id'):
            out.setdefault(x['action_id'], []).extend(x['reasons'])
    return {k.split(':')[1] if k.startswith('activity:') else k for k in choices}, out


@pytest.mark.parametrize("building,day,expected", [
    ('GRAND', '2026-11-17', {'pool': 'NO_SERVICE_WINDOW_TODAY', 'sauna': GRAND, 'fitness': GRAND}),
    ('GRAND', '2026-11-18', {'pool': 'NO_SERVICE_WINDOW_TODAY'}),                  # water change: pool only
    ('VISTA', '2026-10-14', {'pool': 'NO_SERVICE_WINDOW_TODAY', 'sauna': VISTA, 'fitness': 'NO_APPLICABLE_DATED_SERVICE_WINDOW'}),
])
def test_closure_days_leave_closure_reasons_not_no_data(building, day, expected):
    offered, why = reasons(building, day)
    for code, reason in expected.items():
        assert code not in offered and why[code] == [reason], (code, why.get(code))
    for code in ('pool', 'sauna', 'fitness'):
        assert not any(r.startswith(NO_DATA) for r in why.get(code, [])), (code, why[code])
    if day == '2026-11-18':
        assert {'sauna', 'fitness'} <= offered


def test_season_closure_and_missing_data_differ():
    _, why = reasons('GRAND', '2026-11-20')
    assert why['riverpark'] == ['NO_SERVICE_WINDOW_TODAY']     # hours known, closed for the season
    assert why['tennez'][0].startswith(NO_DATA)                # no hour data at all
    assert why['hc_kidsclub'][0].startswith(NO_DATA)


@pytest.mark.parametrize("building,day,open_", [
    ('VISTA', '2026-10-20', True), ('VISTA', '2026-11-17', True),    # Grand closure days do not close the Vista sauna
    ('VISTA', '2026-10-14', False), ('GRAND', '2026-11-17', False), ('GRAND', '2026-10-14', True),
])
def test_sauna_closes_by_the_guest_building_only(building, day, open_):
    offered, why = reasons(building, day)
    assert ('sauna' in offered) is open_, why.get('sauna')


@pytest.mark.parametrize("building,day,closed", [
    ('GRAND', '2026-11-17', True), ('VISTA', '2026-10-14', True), ('GRAND', '2026-09-10', False),
])
def test_before_checkin_a_closed_day_reads_as_closed_not_guest_only(building, day, closed):
    offered, why = reasons(building, day, before_checkin=True)
    assert 'pool' not in offered
    assert why['pool'] == (['NO_SERVICE_WINDOW_TODAY'] if closed else ['투숙객 전용(체크인 전 · 퇴실 뒤 · 비투숙 불가)'])
    if closed:   # riverpark is out of season on both days
        assert why['riverpark'] == ['NO_SERVICE_WINDOW_TODAY']
