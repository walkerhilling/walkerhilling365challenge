"""판단자에게 보내는 입력(V18): 시스템 정보는 고객이 접하는 표현으로 바꾸거나 뺀다.

엔진 판정과 실행 기록은 원래 context를 그대로 쓴다. 이 모듈은 전송 직전의 사본만 만든다.
V16 입력은 저장된 재생이 해시하므로 이 변환을 거치지 않는다.
"""
from __future__ import annotations

import copy

# 고객이 알 수 있는 제외 사유 5종. 나머지 사유는 판단 입력에 넣지 않고 실행 기록에만 남긴다.
OPEN = '운영 시간이 아님'
CLOSED = '오늘은 운영하지 않음'   # 그날 종일 닫음(정기 휴관, 물갈이, 시즌 휴장, 휴무 요일). '운영 시간이 아님'은 나중에 열 수 있다고 읽힌다
GUEST = '투숙객만, 체크인 뒤 이용'
ADULT = '성인 전용(아동 이용 불가)'
RESERVATION = '예약 필요'
SHOWN = {
    'SERVICE_OR_COMPLETION_WINDOW': OPEN, 'SERVICE_NOT_OPEN_YET': OPEN, 'SOURCE_LAST_ORDER_PASSED': OPEN,
    'SERVICE_CLOSED_OR_INSUFFICIENT_TIME': OPEN, 'SERVICE_END_WITH_TRAVEL_OVERLAP': OPEN, 'OPERATOR_CLOSURE_OVERLAP': OPEN, '영업시간 밖': OPEN,
    'LAST_ORDER_PASSED': OPEN, 'DINNER_COURSE_LAST_ORDER_PASSED': OPEN, 'OPERATOR_CLOSURE': OPEN,
    'CURRENT_GUEST_REQUIRED': GUEST, 'CURRENT_CHECKED_IN_ROOM_REQUIRED': GUEST, 'CURRENT_CHECKED_IN_GUEST_REQUIRED': GUEST,
    'SELECTED_CURRENT_GUEST_PACKAGE_REQUIRED': GUEST, '투숙객 전용(체크인 전 · 퇴실 뒤 · 비투숙 불가)': GUEST,
    '성인 전용': ADULT, 'ADULT_VENUE_MINOR': ADULT, 'CHILDREN_NOT_ELIGIBLE': ADULT,
    'RESERVATION_NOT_CONFIRMED_OR_VIRTUALLY_DECLARED': RESERVATION,
}
CLOSED_CODES = {'NO_SERVICE_WINDOW_TODAY', 'NO_APPLICABLE_DATED_SERVICE_WINDOW', 'GRAND_FITNESS_REGULAR_CLOSURE_3RD_TUESDAY',
                'VISTA_WELLNESS_REGULAR_CLOSURE_2ND_WEDNESDAY', 'GRAND_SAUNA_REGULAR_CLOSURE', 'VISTA_SAUNA_REGULAR_CLOSURE',
                'EXPLICIT_POOL_SAFETY_CLOSURE', 'OPERATOR_RAIN_OUTDOOR_WALK_HOLD', 'NO_FITTING_DATED_SERVICE_WINDOW',
                'EXPLICIT_SCENARIO_SAFETY_CLOSURE', 'D2_FORECAST_SEMIBUFFET_CANCELLED',
                '운영하지 않음'}   # status 없이 남은 '운영하지 않음'은 그날 열리지 않는 행사·시설의 날짜 단위 표시
SHOWN.update(dict.fromkeys(CLOSED_CODES, CLOSED))
# 상품 단위 사유 중 고객이 알 수 있는 것. 지금은 판단 입력에 오지 않고 거절 문구 경로를 대비한다
SHOWN.update({'MAX_TENNIS_PARTY_SIX': '최대 6명', 'GEUMRYONG_DINNER_COURSE_ONLY': '주말·공휴일 저녁은 코스만',
              'CLUB_LOUNGE_CHILD_AFTER_1700': '17시 뒤 아동 입장 불가', 'GRAND_CLUB_ROOM_REQUIRED': '클럽 객실 투숙객만',
              'TENNIS_WINTER_CLOSE_1800': OPEN, 'OVERNIGHT_REQUIRED': GUEST,
              'CLUB_BREAKFAST_EXTRA_LIMIT_EXCEEDED': '클럽 조식 인원 한도 초과', 'WEEKEND_COURSE_MINIMUM_TWO': '주말·공휴일 코스는 2인부터',
              'KIDS_ART_GRAND_VISTA_GUEST_ONLY': '그랜드·비스타 투숙객만'})
NO_PRODUCT = 'HC_NO_ELIGIBLE_PRODUCT:'
SHOWN_PREFIX = (('아직 시작 전(', OPEN), ('운영 종료(', OPEN), ('비투숙(또는 퇴실 뒤) → ', GUEST), ('FACILITY_ACCESS:', GUEST))
SHOWN_SUFFIX = ((' 뒤 활동', OPEN),)
# 엔진 내부 판정(판매일·끼니 계약, 가격 계약, 일정 겹침, 직전 식사 간격, 자료 없음 등). 판단 입력에 넣지 않는다.
HIDDEN = {
    'DATE_OR_SALE_DAY', 'MEAL_PERIOD', 'DRINK_OR_SNACK_NOT_A_MAIN_MEAL', 'NATIVE_SOURCE_MEAL_CONTRACT_PERIOD',
    'FIXED_SET_PARTY_SIZE', 'BEFORE_REVIEWED_MENU_ADMISSION_NOT_OFFICIAL_SALE_START', 'PAID_IRD_BREAKFAST_REQUIRES_EXPLICIT_OPT_IN',
    'RECENT_MEAL', 'SAME_VENUE_RECENT_MEAL', '방금 식사를 함(90분 이내)', '조금 전 같은 곳에서 먹고 마심(240분 이내)',
    'MINIMUM_ORDER_REQUIRES_EXPLICIT_QUANTITY',
    'VENUE_ACCESS_OR_SALE_CONTRACT_UNCONFIRMED', 'OPERATING_REOPENING_UNKNOWN_EXPLICIT_VIRTUAL_OVERRIDE_REQUIRED',
'체크아웃(11:00) 전에 짐 정리 · 퇴실까지 마칠 수 없음', '하루 끝을 넘김',
    'VISIT_END_WITH_TRAVEL_OVERLAP', 'RETURN_TRAVEL_AND_DEPARTURE_EXCEED_VISIT_END', 'RETURN_TO_ROOM_AND_DAY_END_OVERLAP',
    'CHECKOUT_PREPARATION_AND_TRAVEL_OVERLAP', '아이 동반이 아님(이 활동은 아이와 쉬는 시간)', 'POOL_BUILDING',
    'FREE_SKYARD_COVERAGE_NOT_PRESENT', 'USE_INCLUDED_SKYARD_NOT_PAID_SKU', 'NONCATALOG_PURCHASE_QUOTE_NOT_CONNECTED',
    'WAIT_AND_TRAVEL_CANNOT_REACH_SERVICE', 'WAIT_LOCATION_CLOSED', '오늘 이미 이용', 'PRICE_UNCONFIRMED',
    'PHYSICAL_LOCATION_UNRESOLVED', 'CHECKOUT_PREPARATION_DUE', 'KIDS_PROGRAM_AGE_REQUIRED', 'PROGRAM_OPERATION_AND_RESERVATION_DECLARATION_REQUIRED',
    'AGE_QUALIFICATION_UNKNOWN_OR_INELIGIBLE', 'CHILD_FARE_UNKNOWN',
    # 상품 단위: 연령 자료, 건물, 패키지·계약, 주문 구조, 종일인지 확인되지 않은 행사·휴장
    'DOUGLAS_AGE_QUALIFICATION_UNCONFIRMED_OR_INELIGIBLE', 'KIDSCLUB_AGE_BAND_REQUIRED', 'CHILD_COMPOSITION_REQUIRED',
    'NO_CONFIRMED_AGE_ELIGIBLE_SAUNA_PARTICIPANT', 'BUILDING_MISMATCH', 'GRAND_POOL_REFERENCE_NOT_VISTA',
    'SAUNA_CROSS_BUILDING_NOT_AUTHORIZED', 'PACKAGE_NIGHTS_OPTION_MISMATCH', 'PACKAGE_PARTY_OPTION_MISMATCH',
    'ROOM_BUNDLE_TWO_NIGHTS_REQUIRED',
    'DOUGLAS_LOUNGE_COVERAGE_UNKNOWN', 'REQUIRES_PARENT_ORDER_NOT_STANDALONE', 'SPECIAL_GROUP_OR_LEGACY_AGGREGATE_NOT_STANDALONE',
    'SEMIBUFFET_CANCELLED_POOL_REMAINS_SEPARATE',
    # 가정으로 둔 호텔 밖 선택지 시간 창, 시나리오 선택(opt-in)이 필요한 유료 객실 조식
    'OUTSIDE_OPTION_TIME_WINDOW', 'PAID_IRD_REQUIRES_EXPLICIT_SCENARIO_OPT_IN',
    # 운영 불가 offer의 status: 주문 구조·업장 대표 행, 행사 자격(이미 쓴 권리, 첫날만 포함, 패키지 선택·인원·건물, 일행 구성, 확인 안 된 입장 조건)
    'EXPLICIT_VIRTUAL_ORDER_OTHER_SKU_NOT_ORDERED', 'VENUE_EXECUTION_REPRESENTED_BY_ELIGIBLE_PRODUCTS',
    'COURSE_ONLY_MINIMUM_ORDER_REQUIRES_EXPLICIT_QUANTITY',
    'ROOM_NIGHT_EVENT_ENTITLEMENT_ALREADY_USED', 'PACKAGE_PARTY_COVERAGE_NOT_CONFIRMED', 'SAVORING_PACKAGE_PROPERTY_NOT_ELIGIBLE',
    '2026_ADMISSION_UNCONFIRMED_EXPLICIT_VIRTUAL_CONDITION_REQUIRED', 'NOT_INFERRED_FROM_RAIN', 'POOL_NOT_AUTOMATICALLY_CLOSED',
    'SAVORING_PACKAGE_NOT_SELECTED', 'SOURCE_FAMILY_TICKET_PARTY_2_ADULT_1_CHILD_NOT_MATCHED_OR_UNKNOWN',
}
# 시스템 한정어 라벨 접미사. 요금 구분·상품명 접미사(성인, 어린이, 투숙객 등)는 남긴다. 가정 가격은 원장 price_tier에 남는다.
LABEL_QUALIFIERS = (' · 좌석 미확인', ' · 이용료 가정', ' · 기존 메뉴 기준 가상 계산', ' · 기존 공식 메뉴 기준 가상 계산',
                    ' · 2025 과거 참고가 기준 가상 계산')
# A08: 저장값이 없을 때 엔진이 채우는 근거 기본값. 판단 입력에서는 키를 뺀다
EVIDENCE_DEFAULTS = {'actor': 'UNCONFIRMED', 'action_stage': 'UNCONFIRMED', 'time_scope': 'REVIEW_TIME_UNCONFIRMED_NOT_CURRENT_VISIT'}
# 식사 후보 라벨이 업장 코드로 오는 세 곳(AD.VENUE_KO에 없음). 이름은 stay_planner 표기를 따른다
# A09: 인용 사실의 극성(접수 자료 저장값). 저장값이 없으면 키를 뺀다
POLARITY = {'positive': '좋았음', 'negative': '아쉬웠음', 'mixed': '엇갈림', 'neutral': '중립'}
VENUE_NAMES = {'THE_PAVILION': '더 파빌리온', 'LE_PASSAGE': '르 파사쥬', 'LUX_BAR': '럭스바'}
# A21: 앞선 판단이 내린 직전 활동 평가. NOT_OBSERVED(평가하지 않음)는 키를 뺀다
SATISFACTION = {'SATISFIED': '만족', 'NEUTRAL': '보통', 'DISSATISFIED': '아쉬움', 'UNKNOWN': '모름'}
HIDDEN_PREFIX = ('HC_NO_ELIGIBLE_PRODUCT:', '운영시간 자료 없음', 'SAME_FACILITY_DUPLICATE_OF:')

# 직전 답의 거절 사유. 기록에는 원래 코드가 남고, 판단자에게는 무엇이 틀렸는지만 보인다.
REJECTION = {
    'ACTION_NOT_IN_VALIDATED_WORLD': '고른 action_id가 actions 목록에 없습니다.',
    'BREAKFAST_NOT_ELIGIBLE': '고른 action_id가 actions 목록에 없습니다.',
    'SELECTED_PLAN_INDEX_OUT_OF_RANGE': 'selected_index가 plans 범위를 벗어났습니다.',
    'FACT_NOT_IN_INPUT_OR_NOT_CITABLE': '인용한 사실 ID가 입력에 없습니다.',
    'FACT_NOT_CITABLE': '인용한 사실 ID가 입력에 없습니다.',
    'ACTIVITY_FIXED_ORDER_MISMATCH': '주문 항목이나 합계가 고른 후보와 다릅니다.',
    'BREAKFAST_CONTRACT_CHANGED': '주문 항목이나 합계가 고른 후보와 다릅니다.',
    'ORDER_TOTAL_MISMATCH': '주문 합계가 고른 메뉴의 단가×수량과 다릅니다.',
    'MEAL_ORDER_REQUIRED': '식사 후보를 고르면 menus에서 주문 항목을 골라야 합니다.',
    'DUPLICATE_SKU_USE_QUANTITY': '같은 SKU를 여러 줄로 쓰지 말고 quantity로 합치세요.',
    'SKU_NOT_IN_ELIGIBLE_INPUT': '주문한 SKU가 그 후보의 menus에 없습니다.',
    'INVALID_QUANTITY': '수량은 1~32의 정수여야 합니다.',
    'OPERATOR_ORDER_IS_FIXED': '이 식사의 주문은 이미 정해져 있어 바꿀 수 없습니다.',
    'NON_MEAL_CANNOT_CLAIM_INTAKE': '음식을 고르지 않은 계획은 meal_assessment가 null이어야 합니다.',
    'MEAL_INTAKE_AND_SHARING_ASSUMPTION_REQUIRED': '음식을 고른 계획에는 meal_assessment가 필요합니다.',
    'MODELED_DINERS_EXCEED_CURRENT_PARTY': 'modeled_diners는 1명 이상, 지금 일행 수 이하여야 합니다.',
    'PORTION_AND_SHARING_REVIEW_REQUIRED': 'quantity_reason과 sharing_plan을 채워야 합니다.',
    'CHECKED_IN_OVERNIGHT_ROOM_REQUIRED': '객실에 체크인한 숙박 중에만 고를 수 있습니다.',
    'BOOKED_EVENT_NOT_COMPLETED_OR_CANCELLED': '예약한 행사가 아직 남아 있습니다.',
    'BOOKED_EVENT_TRAVEL_OVERLAP': '예약한 행사 시간과 겹칩니다.',
    'MODELED_CHECKIN_PREPARATION_CANNOT_REACH_BOOKED_EVENT': '체크인 준비를 마치고 예약한 행사에 갈 수 없습니다.',
    # hotel_catalog.explicit_order의 주문 구성 검사
    'HC_ADDON_WITHOUT_MAIN_ORDER': '추가 메뉴만으로는 주문할 수 없습니다. 본 메뉴를 함께 주문하세요.',
    'HC_REQUIRED_PARENT_PRODUCT_MISSING': '추가 메뉴에 필요한 본 메뉴(required_parent_sku_ids)가 주문에 없습니다.',
    'HC_REQUIRED_PARENT_SEMANTIC_MISSING': '추가 메뉴와 짝이 되는 본 메뉴가 주문에 없습니다.',
    'HC_UPGRADES_EXCEED_INCLUDED_DRINKS': '음료 업그레이드 수량이 본 메뉴에 포함된 음료 수보다 많습니다.',
    'HC_ADDON_EXCEEDS_PARENT_UNITS': '추가 메뉴 수량이 본 메뉴 수량에 비해 많습니다.',
    'HC_BUFFET_ADMISSIONS_EXCEED_PARTY': '뷔페 입장 수량이 일행 수보다 많습니다.',
    'HC_BUFFET_ADULT_COHORT_EXCEEDED': '뷔페 성인 요금 수량이 성인과 중·고등학생 수보다 많습니다.',
    'HC_BUFFET_CHILD_COHORT_UNCONFIRMED_OR_EXCEEDED': '뷔페 어린이 요금 수량이 미취학·초등학생 수보다 많습니다.',
    'HC_BUFFET_ADMISSIONS_BELOW_PARTY': '뷔페는 일행 모두 입장합니다. 인원을 줄이지 말고 existing_orders의 주문 수량대로 주문하세요.',
    'HC_REQUIRED_BRUNCH_BEVERAGE_QUANTITY': '브런치 메뉴 수만큼 음료를 함께 주문해야 합니다.',
    # autonomous_agent.price_contract_reasons: 내부 계약 사유라 고객 문구는 하나로 둔다
    **dict.fromkeys(('PRICE_UNCONFIRMED', 'CHILD_AGE_AND_PRICE_CONTRACT_REQUIRED', 'VENUE_ACCESS_OR_SALE_CONTRACT_UNCONFIRMED',
                     'OPERATOR_DISCOUNT_BASE_OR_ARITHMETIC_UNVERIFIED', 'SCENARIO_PRODUCT_UNREGISTERED_OR_PRICE_CHANGED',
                     'OPERATOR_PRICE_OVERRIDE_BASE_UNVERIFIED'), '이 주문은 지금 받을 수 없습니다. 다른 메뉴나 후보를 고르세요.'),
}
# HC_ORDER_INELIGIBLE:<sku>:<사유,…>에서 수량에 따라 생기는 사유. 나머지는 메뉴를 보일 때 이미 걸러져 reason_shown으로 간다.
ORDER_INELIGIBLE = {
    'SOURCE_MINIMUM_ORDER_QUANTITY': '{name} 메뉴는 {minimum}개부터 주문할 수 있습니다.',
    'SAUNA_PARTICIPANTS_EXCEED_ELIGIBLE_AGES': '{name} 수량이 이용할 수 있는 나이의 일행 수보다 많습니다.',
}
REJECTION_FALLBACK = '직전 답이 검증에서 거절됐습니다. 후보의 action_id, items, 합계를 그대로 써서 다시 답하세요.'
SCHEDULE = {'VISIT_END_WITH_TRAVEL_OVERLAP', 'RETURN_TRAVEL_AND_DEPARTURE_EXCEED_VISIT_END',
            'RETURN_TO_ROOM_AND_DAY_END_OVERLAP', 'CHECKOUT_PREPARATION_AND_TRAVEL_OVERLAP'}
RECENT = {'RECENT_MEAL', 'SAME_VENUE_RECENT_MEAL'}
UNCLASSIFIED = set()   # 이 프로세스에서 표에 없어 빠진 코드. 판단 입력 스냅샷 테스트가 비어 있는지 본다


def reason_shown(code):
    """고객 문구, None(판단 입력에 넣지 않음), 또는 KeyError(표에 없는 코드)."""
    if code in SHOWN:return SHOWN[code]
    if code.startswith(NO_PRODUCT):
        # 상품 사유 묶음. 휴관이 섞였을 때만 보이고, 함께 걸린 공개 사유(투숙객 등)도 같이 보인다
        parts=code[len(NO_PRODUCT):].split(',')
        if not CLOSED_CODES.intersection(parts):return None
        return ' · '.join(dict.fromkeys([CLOSED]+[SHOWN[x] for x in parts if x in SHOWN]))
    if code in HIDDEN or code.startswith(HIDDEN_PREFIX):return None
    for prefix,text in SHOWN_PREFIX:
        if code.startswith(prefix):return text
    for suffix,text in SHOWN_SUFFIX:
        if code.endswith(suffix):return text
    raise KeyError(code)


def exclusions(rows, offered=()):
    """후보 하나당 한 줄 {action_id, reason}. 상품 단위 행과 지금 후보로 나온 행동은 뺀다."""
    shown={}
    for row in rows or []:
        if row.get('sku_id') or row.get('action_id') in offered:continue
        for code in row.get('reasons') or []:
            try:text=reason_shown(str(code))
            except KeyError:
                UNCLASSIFIED.add(str(code));text=None
            if text and text not in shown.setdefault(row['action_id'],[]):shown[row['action_id']].append(text)
    # Closed all day says more than "not now": a candidate closed today never shows the hours line as well.
    return [dict(action_id=k,reason=' · '.join(x for x in v if not (x==OPEN and CLOSED in v))) for k,v in shown.items() if v]


def order_ineligible(code, menus):
    _,sku,reasons=code.split(':',2)
    row=next(p for rows in (menus or {}).values() for p in rows if p['sku_id']==sku)   # 없으면 StopIteration
    name=label(row['label'])
    out=[]
    for r in reasons.split(','):
        if r in ORDER_INELIGIBLE:out.append(ORDER_INELIGIBLE[r].format(name=name,minimum=row['minimum_quantity']));continue
        text=reason_shown(r)
        out.append(f'{name} 메뉴는 지금 주문할 수 없습니다({text}).' if text else f'{name} 메뉴는 지금 주문할 수 없습니다.')
    return ' '.join(out)


def rejection_text(code, menus=None):
    """거절 사유 한 토막의 고객 문구. 표에 없으면 KeyError."""
    head=code.split(':',1)[0]
    if head=='HC_ORDER_INELIGIBLE':
        try:return order_ineligible(code,menus)
        except (StopIteration,ValueError) as exc:raise KeyError(code) from exc
    if head in REJECTION:return REJECTION[head]
    if head in SCHEDULE:return '그 계획은 남은 일정(귀가·퇴실·하루 끝) 안에 마칠 수 없습니다.'
    if head in RECENT:return '직전 식사와 간격이 너무 짧습니다.'
    text=reason_shown(code)
    if text:return f'그 후보는 지금 고를 수 없습니다({text}).'
    raise KeyError(code)


def rejection(reason, menus=None):
    out=[]
    for part in str(reason).split(';'):
        try:text=rejection_text(part.strip(),menus)
        except KeyError:
            UNCLASSIFIED.add(part.strip());text=REJECTION_FALLBACK
        if text not in out:out.append(text)
    return ' '.join(out)


WEEKDAYS = '월화수목금토일'
BREAKFAST_OUTCOME = {
    'SIMULATED_BREAKFAST_SELECTED': '조식을 먹음',
    'CONTRACT_UNAVAILABLE_DEFERRED_NOT_CUSTOMER_PREFERENCE': '이용할 수 있는 조식이 없었음',
    'VOLUNTARY_NONUSE_AMONG_VALID_OPTIONS_NOT_STABLE_PREFERENCE': '조식을 먹지 않기로 함',
}
# The relationship is sent only when the visit condition set it (validation: as recorded from the source; not sent if other_unknown).
CONFIRMED_RELATIONSHIP = 'VISIT_CONDITION_COMPANION_TYPE'
PORTION_MODEL_CODES = ('policy', 'kind', 'capacity_basis', 'portion_basis', 'selection_stage', 'session_rule')


def event(snapshot):
    """운영자가 켠 행사만 고객이 알 수 있는 사실(이름·장소·기간·회차·날씨)로 보낸다. 식별·해시 필드는 기록(scenario_ref)에 남는다."""
    s=snapshot or {}
    if s.get('event_card_id') in (None,'NONE') or not s.get('enabled'):return None
    start,end=s['source_date_range']
    dates=dict(start=start,end=end)
    if sorted(s.get('weekdays') or [])!=list(range(7)):dates['weekdays']=[WEEKDAYS[i] for i in s['weekdays']]
    weather={k:v for k,v in (s.get('weather') or {}).items() if k in ('condition','rain_forecast_lead_days') and v is not None}
    return dict(name=s['sources'][0]['record']['행사 · 상품명'],venue=s.get('venue_id'),dates=dates,sessions=s.get('sessions'),weather=weather)


def _drop(d, *keys):
    for k in keys:d.pop(k,None)


def label(text):
    for suffix in LABEL_QUALIFIERS:
        if isinstance(text,str) and text.endswith(suffix):text=text[:-len(suffix)]
    return text


MEAL_RELATION={'FIRST_IN_PERIOD':'그 끼니의 첫 식사','ADDITIONAL_AFTER_COMPLETED_MEAL':'그 끼니를 이미 먹은 뒤의 추가 식사'}


def drop_order_id(rows, key):
    """Hotel-catalog order rows carry the per-order hash 'HC_HC-ORDER-…' as their action; the row's label (or session_id)
    already names it and it never equals a candidate id, so the V18 copy leaves it out. Non-hash ids stay."""
    for row in rows or []:
        if str(row.get(key)).startswith('HC_'):row.pop(key)


def meal_rows(rows):
    for row in rows or []:
        if 'meal_relation' in row:row['meal_relation']=MEAL_RELATION[row['meal_relation']]
        _drop(row,'state_policy','portion_basis','period_basis')
        if row.get('legacy_portion_estimate'):row['legacy_portion_estimate'].pop('basis',None)
        skipped=row.pop('choice',None)=='SKIPPED_BY_AGENT'
        if row.pop('meal_execution',None)=='SKIPPED_NOT_INTAKE' or skipped:row['skipped']=True


def view(context):
    """V18 전송용 사본."""
    c=copy.deepcopy(context)
    v=c.get('visit')
    if v:
        if not v.get('party') and v.get('contract_party_assumption'):
            v['party']={k:v['contract_party_assumption'][k] for k in ('adult_count','children') if k in v['contract_party_assumption']}
        purpose=v.pop('purpose',None)
        if (purpose or {}).get('value') is not None:v['purpose']=purpose['value']
        if v.get('relationship_status')!=CONFIRMED_RELATIONSHIP:v.pop('relationship',None)   # an engine assumption is not sent as a fact
        _drop(v,'party_status','contract_party_assumption','relationship_status','budget','pre_arrival_intake','intake_boundary')
        scenario=v.pop('scenario',None)
        if event(scenario):v['event']=event(scenario)
        b=v.get('breakfast')
        if b:
            _drop(b,'policy','source','source_sha256','coverage_subject_to_actual_offer_validation','consumption')
            if b.get('event_override') is None:b.pop('event_override',None)
    p=c.get('personal')
    if p:
        _drop(p,'evidence_policy','evidence_boundary','evidence_status','coverage','evidence_grades')   # grades: internal evidence classes
        # the other-stay pattern's type is a Walkerhill venue ID; the summary (what) already says what was used elsewhere
        for row in ((p.get('profile') or {}).get('review_confirmed') or {}).get('patterns_elsewhere') or []:row.pop('type',None)
        for row in p.get('evidence_records') or []:
            _drop(row,'human_review','observation_key','independent_observation_count','provenance_basis','grade_by_fact')
            for k,default in EVIDENCE_DEFAULTS.items():
                if row.get(k)==default:row.pop(k)
            code=row.pop('polarity',None)
            if code in POLARITY:row['polarity']=POLARITY[code]
            elif code not in (None,'UNANNOTATED_READ_SUMMARY'):UNCLASSIFIED.add(str(code))
    c.pop('needs_model',None)
    m=c.get('memory')
    if m:
        _drop(m,'policy','status')
        for row in m.get('breakfast_decisions') or []:
            row.pop('status',None)
            if 'outcome' in row:
                code=row.pop('outcome')
                if code in BREAKFAST_OUTCOME:row['outcome']=BREAKFAST_OUTCOME[code]
                else:UNCLASSIFIED.add(str(code))
            if 'excluded' in row:row['excluded']=exclusions(row['excluded'])
    drop_order_id(c.get('activity_experiences'),'action')
    for row in c.get('activity_experiences') or []:
        _drop(row,'status','recovery')
        code=row.pop('satisfaction',None)
        if code in SATISFACTION:row['satisfaction']=SATISFACTION[code]
        elif code not in (None,'NOT_OBSERVED'):UNCLASSIFIED.add(str(code))
    if c.get('previous_activity'):
        target=c['previous_activity'];target['label']=VENUE_NAMES.get(target['label'],target['label'])
    for row in c.get('meal_experiences') or []:
        _drop(row,'period_basis','status','actual_intake','actual_diners','leftovers')
        if row.get('portion_model'):_drop(row['portion_model'],*PORTION_MODEL_CODES)
    r=c.get('reassessment')
    if r:
        _drop(r,'available_changes','portion_reference','choice_owner','customer_report_channel','newly_observed_intake_hunger_or_child_condition')
        for row in r.get('recent_decisions') or []:row.pop('status',None)
    prep=(c.get('pending_schedule') or {}).get('checkin_preparation')
    if prep:_drop(prep,'basis','completion_meaning')
    s=c.get('state')
    if s:
        meal_rows(s.get('meal_history'));meal_rows(s.get('prior_meals'));meal_rows(s.get('prior_days'))
        drop_order_id(s.get('recent_actions'),'act');drop_order_id(s.get('meal_history'),'code')
        drop_order_id(s.get('prior_meals'),'action');drop_order_id(s.get('prior_days'),'action')
        _drop(s,'meal_period_basis','meal_state_basis','last_numeric_hunger_reference','fatigue')
        if s.get('fatigue_scale'):s['fatigue_scale']={'level':s['fatigue_scale']['level']}
        if s.get('today_remaining'):s['today_remaining'].pop('basis',None)
    offered={x.get('action_id') for x in c.get('actions') or []}
    for row in c.get('actions') or []:
        _drop(row,'access_contract','assumptions','price_status','native_code','planning_viability')
        if row.get('kind')=='MEAL' and row.get('label') in VENUE_NAMES:row['label']=VENUE_NAMES[row['label']]
        if 'label' in row:row['label']=label(row['label'])
        for item in row.get('item_contracts') or []:_drop(item,'semantics','food_and_intake')
        if row.get('schedule'):_drop(row['schedule'],'basis','travel_basis')
        if row.get('wait'):row['wait'].pop('basis',None)
    for rows in (c.get('menus') or {}).values():
        for row in rows:
            _drop(row,'price_status','price_tier')
            if 'label' in row:row['label']=label(row['label'])
            if row.get('serving_estimate'):row['serving_estimate'].pop('basis',None)
    if 'world_exclusions' in c:c['world_exclusions']=exclusions(c['world_exclusions'],offered)
    if 'excluded' in c:c['excluded']=exclusions(c['excluded'],offered)
    if c.get('previous_rejection'):c['previous_rejection']['reason']=rejection(c['previous_rejection']['reason'],context.get('menus'))
    return unqualified(c)


def unqualified(node):
    """지난 행동·기억 라벨(activity_experiences, recent_actions 등)에도 후보 라벨과 같은 한정어 제거를 적용한다."""
    if isinstance(node,dict):return {k:unqualified(v) for k,v in node.items()}
    if isinstance(node,list):return [unqualified(x) for x in node]
    if isinstance(node,str):
        for q in LABEL_QUALIFIERS:node=node.replace(q,'')
    return node
