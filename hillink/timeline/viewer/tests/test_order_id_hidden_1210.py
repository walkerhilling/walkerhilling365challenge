"""주문 해시 id(12/10): V18 판단 사본에서 'HC_'로 시작하는 주문 id(action/act/code)만 뺀다. 같은 줄의 label·session_id,
비해시 id(move·BREAKFAST_BUFFET 등), 후보 형태 id(activity:…:HC-ORDER-…), 기록용 원본은 그대로다."""
import copy

from test_agent_world_choices import actor  # noqa: F401  (operator_choice 경로)
from operator_choice.autonomy_v1 import judgment_view as JV

H = 'HC-ORDER-0123456789abcdef0123'


def context():
    return dict(
        activity_experiences=[dict(action='HC_' + H, label='수영장', selected_action_id='activity:pool:' + H),
                              dict(action='garden_walk', label='산책')],
        state=dict(recent_actions=[dict(act='HC_' + H, label='베이커리'), dict(act='move', label='이동')],
                   meal_history=[dict(code='HC_' + H, session_id='s1', slot='lunch'), dict(code='BREAKFAST_BUFFET', slot='breakfast')],
                   prior_meals=[dict(action='HC_' + H, venue_id='V', slot='dinner')],
                   prior_days=[dict(action='HC_' + H, venue_id='V', slot='dinner'), dict(action='BREAKFAST_BUFFET', slot='breakfast')]))


def test_order_hash_ids_leave_the_v18_copy_and_the_rest_of_each_row_stays():
    raw = context()
    kept = copy.deepcopy(raw)
    c = JV.view(raw)
    assert raw == kept   # the record copy is not touched
    a, s = c['activity_experiences'], c['state']
    assert a == [dict(label='수영장', selected_action_id='activity:pool:' + H), dict(action='garden_walk', label='산책')]
    assert s['recent_actions'] == [dict(label='베이커리'), dict(act='move', label='이동')]
    assert s['meal_history'] == [dict(session_id='s1', slot='lunch'), dict(code='BREAKFAST_BUFFET', slot='breakfast')]
    assert s['prior_meals'] == [dict(venue_id='V', slot='dinner')]
    assert s['prior_days'] == [dict(venue_id='V', slot='dinner'), dict(action='BREAKFAST_BUFFET', slot='breakfast')]
