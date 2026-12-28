"""Source overlays and party cohorts. No preference or provider changes."""
import copy, hashlib, json
from pathlib import Path
from ..operator_world_v1_1 import declared_assumptions as DA
PATH=Path(__file__).with_name('official_menu_overlay.json')
def load(base, base_sha):
    overlay=json.loads(PATH.read_text())
    if overlay['base_catalog_sha256']!=base_sha:raise ValueError('OFFICIAL_OVERLAY_BASE_MISMATCH')
    by={p['sku_id']:copy.deepcopy(p) for p in base['products']}
    for p in overlay['products']:by[p['sku_id']]=copy.deepcopy(p)
    out=copy.deepcopy(base);out['products']=list(by.values());out['official_overlay_version']=overlay['version']
    return out,hashlib.sha256((base_sha+hashlib.sha256(PATH.read_bytes()).hexdigest()).encode()).hexdigest()

def restrictions(p,a,t,period):
    why=[]
    last=p.get('last_order_minute',p.get('last_order_by_period',{}).get(period))
    if last is not None and t>last:why.append('SOURCE_LAST_ORDER_PASSED')
    if p.get('role')=='ROOM':
        if p.get('package_people') and p['package_people']!=a.N:why.append('PACKAGE_PARTY_OPTION_MISMATCH')
        if p.get('package_nights') and p['package_nights']!=a.vs.get('nights'):why.append('PACKAGE_NIGHTS_OPTION_MISMATCH')
        party=a.vs.get('party_composition')
        if p.get('douglas_age_rule') and (a.C.get('kids') and not party or party and any(c.get('child_age_band')!='secondary' for c in party['children'])):why.append('DOUGLAS_AGE_QUALIFICATION_UNCONFIRMED_OR_INELIGIBLE')
    return why

def fare_bands(x):
    """Bands a child-fare SKU covers, read from its source unit (THEATRE: ticket label)."""
    if x['venue_id']=='THEATRE_OF_LIGHT':
        # 12/7 team decision: a preschool child is priced as a paid child ticket (영유아 free = 2023~ births).
        return {'영유아':{'under_36_months'},'어린이':{'preschool','elementary'},'청소년':{'secondary'}}.get(x['label'].split(' · ')[-1],set())
    unit=x['source_unit']
    if '미취학' in unit or '36개월~7세' in unit:return {'preschool'}
    if '8~13세' in unit:return {'elementary'}
    return {'preschool','elementary'}   # 36개월~초등 · 초등생까지 · 어린이


def unpriced(p,band):
    """A child whose fare cannot be fixed: kept in the order, never priced (no 0, no adult proxy)."""
    return dict(sku_id=p['sku_id']+'-CHILD-FARE-UNKNOWN',pricing_parent_sku_id=p['sku_id'],venue_id=p['venue_id'],
                label=p['label']+' · 아동 요금 미확인',role='CHILD_COMPONENT',billing_quantity=1,unit_price_krw=None,
                price_status='CHILD_FARE_UNKNOWN',party_cohort='CHILD_FARE_UNKNOWN',child_age_band=band,
                price_tier='CHILD_FARE_UNKNOWN')   # 12/8 S7: same value the ledger gives this row; never ranked with H.TIERS


def child_parts(p,a,t,duration,period,H,party):
    """Price each child by child_age_band (12/7 team decision). A fare that the band cannot fix stays unknown."""
    venue=p['venue_id'];out=[]
    for child in party['children']:
        band=child.get('child_age_band','unknown')
        if band=='under_36_months' and venue not in ('THE_BUFFET','THEATRE_OF_LIGHT','RIVERPARK'):
            continue  # Scenario: shared food, no independent adult main. Explicit orders may differ.
        if band=='under_36_months' and venue=='THE_BUFFET':
            free=copy.deepcopy(p);free.update(sku_id=p['sku_id']+'-INFANT',label='더뷔페 · 36개월 미만 유아',unit_price_krw=0,price_status='USER_CONFIRMED_INFANT_FREE',age_band='INFANT_UNDER_36_MONTHS',price_tier='EXISTING_REFERENCE')
            c=H.component(free,1,a,assumption='EXPLICIT_VIRTUAL_CHILD_AGE_BAND');c['party_cohort']='INFANT'
        else:
            candidates=[x for x in H.DATA['products'] if x['venue_id']==venue and x['role']=='CHILD_COMPONENT' and H.day_ok(x,a.sc['date'])
                        and (venue!='THE_BUFFET' or x['label'].split(' · ')[0]==p['label'].split(' · ')[0])
                        and band in fare_bands(x) and not H.eligible(x,a,t,duration,period,True)]
            if len(candidates)==1:
                c=H.component(candidates[0],1,a,assumption='EXPLICIT_VIRTUAL_CHILD_AGE_BAND');c['party_cohort']='CHILD'
            elif not candidates and (band=='secondary' or band=='elementary' and venue not in ('THE_BUFFET','THEATRE_OF_LIGHT','RIVERPARK')):
                # Secondary pays the adult tariff; an elementary child orders the adult menu where no child menu fits (12/7).
                c=H.component(p,1,a,assumption='CHILD_AGE_BAND_ADULT_TARIFF');c['party_cohort']='ADULT_TARIFF_'+band.upper()
            else:
                c=unpriced(p,band)
        c['age_input']=copy.deepcopy(child)
        # Same tariff can share a row; different ages/cohorts remain traceable.
        same=next((z for z in out if z['sku_id']==c['sku_id'] and z['party_cohort']==c['party_cohort']),None)
        if same:same['billing_quantity']+=1;same['age_inputs'].append(c.pop('age_input'))
        else:c['age_inputs']=[c.pop('age_input')];out.append(c)
    return out


def skyard_included(a, room):
    """A club flag is not proof of a qualifying room; Club Deluxe is excluded."""
    if not (a.stay and a.checked_in and not a.checked_out):return False
    if a.B=='VISTA':return True
    if a.B!='GRAND':return False
    text=room.get('source_room_types','')+' '+room.get('label','')
    if '클럽 딜럭스' in text:return False
    # Mixed room options remain unconfirmed; never infer a selected subtype.
    if '+' in room.get('source_room_types',''):return False
    return '클럽 스위트' in text or ('SKYARD' in room.get('included_description','') and bool(room))

def pool_extra_product(p,a,cohort):
    """Preserve Grand adult reference; other buildings/ages remain explicit models."""
    x=copy.deepcopy(p)
    if a.B=='VISTA':
        x.update(sku_id=p['sku_id']+'-VISTA-MODEL',pricing_parent_sku_id=p['sku_id'],label='비스타 수영장 초과 인원 · 가상 요금',unit_price_krw=DA.value('VISTA_POOL_EXTRA_FEE_KRW'),price_tier='SIMULATION_ASSUMPTION',source_grade='△',price_status='VISTA_EXTRA_FEE_UNVERIFIED_NOT_GRAND_FAQ',source_document='Existing 20,000 scenario retained; Grand FAQ does not establish Vista tariff')
        x['source_resolution']=dict(status='VISTA_EXTRA_FEE_UNVERIFIED',note='비스타 추가 인원 20,000원 가정 · 그랜드 공식 FAQ 요금과 별개')
    x['party_cohort']=cohort;x['service_date']=a.sc['date'];x['date_specific_tariff_confirmed']=False
    return x


def room_reference(p, *, service_date, people, nights, selected):
    """Starting-rate provenance; never a dated quote or implicit package sale."""
    inside=bool((not p.get('valid_from') or service_date>=p['valid_from']) and (not p.get('valid_until') or service_date<=p['valid_until']))
    return dict(reference_sku_id=p['sku_id'],reference_name=p['label'],
        source=copy.deepcopy(p.get('official_source') or dict(file=p['source_path'],sha256=p['source_sha256'])),
        starting_price_krw=p['unit_price_krw'],starting_price_unit=p['billing_unit'],
        reference_people=p.get('package_people'),reference_nights=p.get('package_nights'),
        reference_room_types=p.get('source_room_types'),valid_from=p.get('valid_from'),valid_until=p.get('valid_until'),
        service_date=service_date,within_source_period=inside,scenario_people=people,scenario_nights=nights,
        selected_source_package=selected,actual_date_quote=False,
        benefits_assigned_from_reference=False if not selected else 'SELECTED_PACKAGE_ENTITLEMENT_CONTRACT',
        status='OFFICIAL_STARTING_RATE_SCENARIO_NOT_RESERVATION_QUOTE' if selected and inside else 'REFERENCE_STARTING_RATE_FOR_DIFFERENT_DATE_OR_ROOM_CONFIGURATION',
        note='공식 시작가를 사용한 가상 요금 · 날짜별 예약 확정가 아님. '+('선택 패키지의 인원·박수·자격 조건을 별도 검사합니다.' if selected else '참고 패키지와 동일 객실·인원 구성이 아니며 참고 패키지 혜택을 자동 부여하지 않습니다.'))


def reviewed_additions(base, base_sha, name='reviewed_menu_20261104.json'):
    path=Path(__file__).with_name(name)
    overlay=json.loads(path.read_text());out=copy.deepcopy(base)
    existing={x['sku_id'] for x in base['products']}
    if any(x['sku_id'] in existing for x in overlay['products']):raise ValueError('REVIEWED_ADDITION_MUST_NOT_REPLACE_EXISTING_SKU')
    out['products']+=copy.deepcopy(overlay['products']);out['reviewed_additions_version']='+'.join(filter(None,[base.get('reviewed_additions_version'),overlay['version']]))
    return out,hashlib.sha256((base_sha+hashlib.sha256(path.read_bytes()).hexdigest()).encode()).hexdigest()


def reviewed_conditions(base, base_sha):
    """Reviewed sale restrictions, separate from immutable source/catalog inputs."""
    path=Path(__file__).with_name('reviewed_conditions_20261104.json')
    overlay=json.loads(path.read_text());out=copy.deepcopy(base)
    by={p['sku_id']:p for p in out['products']}
    for row in overlay['conditions']:
        p=by[row['sku_id']]
        if p['unit_price_krw']!=row['expected_unit_price_krw']:
            raise ValueError('REVIEWED_CONDITION_PRICE_MISMATCH')
        p['discount_policy']=row['discount_policy']
        p['reviewed_sale_condition_source']=copy.deepcopy(row['source'])
    out['reviewed_conditions_version']=overlay['version']
    return out,hashlib.sha256((base_sha+hashlib.sha256(path.read_bytes()).hexdigest()).encode()).hexdigest()


def reviewed_service_corrections(base, base_sha, name='reviewed_service_corrections_20261210.json'):
    """Sale days / service windows of existing SKUs that differ from the hotel's facts; id, label and price never change."""
    path=Path(__file__).with_name(name)
    overlay=json.loads(path.read_text(encoding='utf-8'));out=copy.deepcopy(base)
    by={p['sku_id']:p for p in out['products']}
    for row in overlay['corrections']:
        p=by[row['sku_id']]
        if row['field'] not in ('source_day_rule','source_service_windows'):raise ValueError('SERVICE_CORRECTION_FIELD_NOT_ALLOWED')
        if p[row['field']]!=row['expected']:raise ValueError('SERVICE_CORRECTION_EXPECTED_VALUE_MISMATCH')
        p[row['field']]=row['value']
        p['change_history']=p.get('change_history',[])+[dict(version=overlay['version'],reason=row['reason'])]
    out['service_corrections_version']=overlay['version']
    return out,hashlib.sha256((base_sha+hashlib.sha256(path.read_bytes()).hexdigest()).encode()).hexdigest()


# Mirrors hotel_runtime.FOOD (cannot import: hotel_runtime imports hotel_catalog).
SCENARIO_VENUES=frozenset({'PIZZA_HILL','MYONGWOLGWAN','GEUMRYONG','ONDAL','MOEGI','THE_BUFFET','ROOM_MEAL','LE_PASSAGE','THE_PAVILION','LUX_BAR'})
# Roles a venue's menu shows to the model (autonomous_agent.action_space); a scenario product outside them never appears.
MENU_ROLES=('MAIN','BREAKFAST','SHARED_DISH','SIDE','DRINK','COURSE','SET','ADDON','CHILD_COMPONENT')
# 12/7: snack items are shown at the bar and the bakery; 12/8 (PR #14 B3) also on the Pavilion's own menu (bingsu),
# without making the Pavilion an all-hours snack venue (hotel_runtime.SNACK_VENUES).
SNACK_MENU_VENUES=frozenset({'LUX_BAR','LE_PASSAGE','THE_PAVILION'})
def menu_roles(venue):return MENU_ROLES+(('SNACK',) if venue in SNACK_MENU_VENUES else ())
SCENARIO_REQUIRED=('sku_id','venue_id','label','role','category','unit_price_krw','billing_unit','source_unit','minimum_quantity',
    'source_day_rule','source_service_windows','service_periods','valid_from','valid_until','included_components','eligibility_condition',
    'scenario_id','product_state')

def scenario_products(base, base_sha, path=None):
    """Team scenario products (proposal 4.1), appended only; off unless HILLINK_SCENARIO_PRODUCTS is set.

    Every product stays SIMULATION_ASSUMPTION and is hidden unless a run lists it
    in catalog_options.operating_overrides, so baseline and variant share one catalog.
    shortcut: existing food venues only; extend when a selected scenario needs an event/activity/new venue.
    """
    import os
    path=path or os.environ.get('HILLINK_SCENARIO_PRODUCTS')
    if not path:return base,base_sha,frozenset()
    path=Path(path);raw=path.read_bytes();doc=json.loads(raw);rows=doc.get('products') or []
    if not rows:raise ValueError('SCENARIO_PRODUCTS_EMPTY')
    existing={x['sku_id'] for x in base['products']};out=copy.deepcopy(base);added=[]
    for p in rows:
        if any(k not in p for k in SCENARIO_REQUIRED):raise ValueError('SCENARIO_PRODUCT_FIELD_MISSING')
        # A product copied from another scenario would be booked under that scenario's ID.
        if p['scenario_id']!=doc.get('scenario_id'):raise ValueError('SCENARIO_PRODUCT_SCENARIO_ID_MISMATCH')
        if p['sku_id'] in existing or p['sku_id'] in added:raise ValueError('SCENARIO_PRODUCT_MUST_NOT_REPLACE_EXISTING_SKU')
        if p['product_state'] not in ('OFFICIAL','ASSUMED'):raise ValueError('SCENARIO_PRODUCT_STATE_NOT_EXECUTABLE')
        if p['venue_id'] not in SCENARIO_VENUES:raise ValueError('SCENARIO_PRODUCT_VENUE_UNSUPPORTED')
        if p['role'] not in menu_roles(p['venue_id']):raise ValueError('SCENARIO_PRODUCT_ROLE_NOT_ON_MENU')
        if type(p['unit_price_krw']) is not int or p['unit_price_krw']<=0:raise ValueError('SCENARIO_PRODUCT_PRICE_INVALID')
        x=dict(dict(source_line=None,source_room_types='',tags=[],requires_reservation=False,automatic_choice=True,native_product_id=None,
            included_description='',tax_status='UNKNOWN',source_grade='△'),**copy.deepcopy(p))
        x.update(price_tier='SIMULATION_ASSUMPTION',price_status='SCENARIO_ASSUMED_PRODUCT',requires_operating_override=True,
            source_path=path.name,source_sha256=hashlib.sha256(raw).hexdigest())
        out['products'].append(x);added.append(x['sku_id'])
    return out,hashlib.sha256((base_sha+hashlib.sha256(raw).hexdigest()).encode()).hexdigest(),frozenset(added)
