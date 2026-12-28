"""A35: 계획기 프로그램 코드의 주문 견적은 그 프로그램 행의 장소(program_location)로 잡는다."""
from unittest.mock import patch

from test_kids_art_class_a35_1210 import guest, FRIDAY_DEC, CODE
from operator_choice.autonomy_v1 import autonomous_agent as A, candidate_services as C, hotel_runtime as HR


def test_program_code_quotes_at_the_program_place():
    a = guest(FRIDAY_DEC)
    seen = {}
    real = HR.quote
    def spy(a, venue, t, duration, slot, C, program=None):
        seen.setdefault(venue, []).append(HR.loc(a, venue, program))
        return real(a, venue, t, duration, slot, C, program)
    with C.install(FRIDAY_DEC), patch.object(HR, 'quote', spy), \
            patch.object(A.AD, 'plan_ok', lambda actor, code, *rest: A.AD.SP.ACT[code][1](actor.B) if code == CODE else None):
        A.action_space(a, A.AD.World(a.sc), a.t)
    assert seen['WALKEE'] == ['FOREST_PARK']
