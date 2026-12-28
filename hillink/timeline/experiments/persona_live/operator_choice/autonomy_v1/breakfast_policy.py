"""Breakfast contract policy.

BREAKFAST_INCLUDED_DEFAULT_V2 (default): GRAND/VISTA default to a breakfast-included room.
DOUGLAS uses the separate lounge light breakfast rule. V1 is retained for compatibility.

BREAKFAST_CONTRACT_V1 (historical opt-in policy)
  1. room_only                    no automatic breakfast; the buffet is a priced choice
  2. breakfast_included room      contracted adults eat at 0 every stay morning; other diners are priced
LEGACY_STAY_INCLUDED              compatibility rule for earlier runs
Paid in-room breakfast stays opt-in only (agent_day / catalog), and the morning menu mapping fix stays.
"""
import os
V1='BREAKFAST_CONTRACT_V1'
V2='BREAKFAST_INCLUDED_DEFAULT_V2'
CONTRACT_POLICIES=(V1,V2)
LEGACY='LEGACY_STAY_INCLUDED'
POLICIES=(V1,V2,LEGACY)
PLANS=('room_only','breakfast_included')
CONTRACT_ADULTS=2
INCLUDED_BUILDINGS=('GRAND','VISTA')
INCLUDED_ROOM_RATE={'GRAND':(313000,'공개본에서 가격 근거 자료 제외'),
                    'VISTA':(373000,'공개본에서 가격 근거 자료 제외')}

def policy(sc):
    p=(sc or {}).get('breakfast_policy') or os.environ.get('HILLINK_BREAKFAST_POLICY') or V2
    if p not in POLICIES:raise ValueError('BREAKFAST_POLICY_INVALID')
    return p

def plan(vs, sc=None):
    vs = vs or {}
    if vs.get('breakfast_plan'):
        return vs['breakfast_plan']
    return 'breakfast_included' if policy(sc)==V2 and vs.get('building') in INCLUDED_BUILDINGS+('DOUGLAS',) else 'room_only'

def selected_room(a):
    """An explicit runtime room SKU overrides the generic V2 room plan."""
    if policy(getattr(a,'sc',{}))!=V2 or getattr(a,'sc',{}).get('catalog_policy')!='C01_HOTEL_CATALOG_V1':return None
    sku=(getattr(a,'sc',{}).get('catalog_options') or {}).get('room_products',{}).get(getattr(a,'pid',None))
    if not sku:return None
    from . import hotel_catalog as H
    return H.BY.get(sku)

def covered_adults(a):
    """Buffet diners covered by the selected source contract, generic room, or club right (club: persons, not only adults)."""
    sc=getattr(a,'sc',{})
    if policy(sc) not in CONTRACT_POLICIES:return 0
    if policy(sc)==V2 and getattr(a,'B',(getattr(a,'vs',{}) or {}).get('building'))=='DOUGLAS':return 0
    club=club_breakfast(a)
    if club:return club['covered_persons'] if club['venue']=='THE_BUFFET' else 0   # weekend/holiday: the right is the lounge offer, not the buffet
    room=selected_room(a)
    if room is not None:
        # Never apply the default buffet entitlement to an explicitly room-only
        # catalog purchase. Club/family/conditional breakfast needs its own rule.
        if room['sku_id'] not in ('HC-MENU-003','HC-MENU-023'):return 0
        contract_people=2
    else:
        if plan(getattr(a,'vs',{}),sc)!='breakfast_included':return 0
        contract_people=CONTRACT_ADULTS
    if not (a.stay and getattr(a,'checked_in',True) and not getattr(a,'checked_out',False)) and not getattr(a,'stay',False):return 0
    party=(a.vs or {}).get('party_composition')
    adults=party['adult_count'] if party else a.N
    return min(contract_people,adults)

def club_breakfast(a):
    """Grand club stay's breakfast for this morning, or None.

    venue: THE_BUFFET on weekdays, GRAND_CLUB_LOUNGE on Sat/Sun/public holidays. covered_persons: base persons at 0.
    extra: the rest as (cohort, band), cohort ADULT_RATE / CHILD_RATE / CHILD_FARE_UNKNOWN; over_limit: extras past the limit.
    """
    from datetime import date
    from walkerhill_timeline_validator import is_public_holiday
    from ..operator_world_v1_1 import declared_assumptions as DA
    from . import hotel_catalog as H
    sc=getattr(a,'sc',{}) or {}
    if policy(sc)!=V2 or getattr(a,'B',None)!='GRAND' or not getattr(a,'club',False):return None
    if not (getattr(a,'stay',False) and getattr(a,'checked_in',False) and not getattr(a,'checked_out',False)):return None
    day=date.fromisoformat(sc['date'])
    party=H.modeled_party(a)
    adults=party['adult_count'] if party else a.N
    # secondary pays the adult rate (12/7 rule); only elementary is known to be the child rate.
    # Base persons are filled from the highest rate down: adults, secondary, elementary, then the rest.
    bands=[c.get('child_age_band','unknown') for c in (party or {}).get('children',[])]
    people=[('ADULT_RATE',None)]*adults+[('ADULT_RATE','secondary')]*bands.count('secondary')+[('CHILD_RATE','elementary')]*bands.count('elementary')
    people+=[('CHILD_FARE_UNKNOWN',b) for b in bands if b not in ('secondary','elementary')]
    base=DA.value('CLUB_BREAKFAST_BASE_PERSONS');limit=DA.value('CLUB_BREAKFAST_MAX_EXTRA');extra=people[base:]
    return dict(venue='GRAND_CLUB_LOUNGE' if day.weekday()>=5 or is_public_holiday(day) else 'THE_BUFFET',
                covered_persons=min(base,len(people)),extra=extra[:limit],over_limit=extra[limit:])

def whole_party_covered(a):
    party=(a.vs or {}).get('party_composition')
    people=(party['adult_count']+len(party['children'])) if party else a.N
    return covered_adults(a)>=people>0

def validate_plan(value,building,duration,sc=None):
    if value not in PLANS:raise ValueError('조식 조건은 room_only 또는 breakfast_included 중에서 선택해 주세요')
    if value=='breakfast_included' and (duration=='day_visit' or building not in INCLUDED_BUILDINGS+ (('DOUGLAS',) if policy(sc)==V2 else ())):
        raise ValueError('선택한 건물·기간·정책에서 조식 포함 권리를 확인할 수 없습니다')
    return value
