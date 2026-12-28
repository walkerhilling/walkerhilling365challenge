"""Source-linked notes omitted from the public release."""



















from __future__ import annotations

# ── 행동 → (L2 부문, L3 업장) ─────────────────────────────────────────────
# 검증기 시설 코드가 아니라 에이전트 행동 키로 붙인다 (같은 장소라도 조식/석식이 다르고, 포장과 착석이 다르다)
L3 = {
    "room":      ("ROOM", None),          # 건물별 — revenue.py 가 persona.property 로 채운다
    "sleep":     ("ROOM", None),
    "meal_other": ("ROOM", "IRD"),        # 객실에서 먹기 — 포장은 이미 포장 업장에 잡혔으니 0. IRD 주문일 때만 (아직 구분 못 함)
    "lux":       ("ROOM", "럭스바"),
    "geum":      ("F&B", "금룡"),
    "pizza":     ("F&B", "피자힐"),
    "pizza_to":  ("F&B", "피자힐"),
    "buffet_b":  ("F&B", "더뷔페"),
    "buffet_l":  ("F&B", "더뷔페"),
    "buffet_d":  ("F&B", "더뷔페"),
    "ondal":     ("F&B", "온달"),
    "lepassage": ("F&B", "르파사쥬"),
    "myong":     ("F&B", "명월관"),
    "pavilion":  ("F&B", "파빌리온"),
    "moegi":     ("F&B", "모에기"),
    "river":     ("레저", "리버파크"),
    "pool":      ("레저", "수영장"),
    "sauna":     ("레저", "웰니스 사우나"),
    "forest":    ("레저", "포레스트 파크"),
    "skyard":    ("레저", "스카이야드"),
    "theatre":   ("레저", "빛의 시어터"),
}

ROOM_L3 = {"GRAND": "그랜드", "VISTA": "비스타", "DOUGLAS": "더글라스"}

# ── 단가 (원) ───────────────────────────────────────────────────────────────
# 끼니 슬롯: revenue.py 가 시간대별 분포를 낼 때 쓴다
PRICE = {


    # Runtime model inputs. Source documents and research notes are excluded.



    "room:GRAND":   dict(per="night", krw=247_000,  rack=810_700,   grade="○", src="공개본에서 가격 근거 자료 제외", slot="객실"),
    "room:VISTA":   dict(per="night", krw=307_000,  rack=1_028_500, grade="○", src="공개본에서 가격 근거 자료 제외", slot="객실"),
    "room:DOUGLAS": dict(per="night", krw=259_000,  rack=895_400,   grade="○", src="공개본에서 가격 근거 자료 제외", slot="객실"),

    # F&B — 1인 정가
    "pizza":     dict(per="person", krw=92_000,  grade="○", src="공개본에서 가격 근거 자료 제외", slot="석식"),
    "pizza_to":  dict(per="party",  krw=66_400,  grade="◎", src="공개본에서 가격 근거 자료 제외", slot="석식"),
    "buffet_b":  dict(per="person", krw=85_000,  grade="◎", src="공개본에서 가격 근거 자료 제외", slot="조식"),
    "buffet_l":  dict(per="person", krw=176_000, grade="◎", src="공개본에서 가격 근거 자료 제외", slot="중식"),
    "buffet_d":  dict(per="person", krw=198_000, grade="◎", src="공개본에서 가격 근거 자료 제외", slot="석식"),
    "geum":      dict(per="person", krw=155_000, grade="◎", src="공개본에서 가격 근거 자료 제외", slot="석식"),
    "myong":     dict(per="person", krw=78_000,  grade="◎", src="공개본에서 가격 근거 자료 제외", slot="석식"),
    "moegi":     dict(per="person", krw=210_000, grade="◎", src="공개본에서 가격 근거 자료 제외", slot="석식"),
    "ondal":     dict(per="person", krw=165_000, grade="◎", src="공개본에서 가격 근거 자료 제외", slot="석식"),
    "pavilion":  dict(per="person", krw=49_000,  grade="○", src="공개본에서 가격 근거 자료 제외", slot="기타"),
    "lepassage": dict(per="person", krw=12_000,  grade="△", src="공개본에서 가격 근거 자료 제외", slot="기타"),
    "lux":       dict(per="person", krw=29_000,  grade="◎", src="공개본에서 가격 근거 자료 제외", slot="기타"),
    "meal_other": dict(per="party", krw=0,       grade="○", src="공개본에서 가격 근거 자료 제외", slot="기타"),

    # 레저 — 입장권. 투숙객 무료 시설은 0
    "river":     dict(per="person", krw=95_000, grade="△", src="공개본에서 가격 근거 자료 제외", slot="기타"),
    "theatre":   dict(per="person", krw=29_000, grade="◎", src="공개본에서 가격 근거 자료 제외", slot="기타"),
    "sauna":     dict(per="person", krw=20_000, grade="◎", src="공개본에서 가격 근거 자료 제외", slot="기타"),
    "pool":      dict(per="person", krw=0,      grade="◎", src="공개본에서 가격 근거 자료 제외", slot="기타"),
    "forest":    dict(per="person", krw=0,      grade="◎", src="공개본에서 가격 근거 자료 제외", slot="기타"),
    "skyard":    dict(per="person", krw=0,      grade="△", src="공개본에서 가격 근거 자료 제외", slot="기타"),
    # 클럽라운지 · 절차 · 이동 — 0 (객실 등급 · 요금에 포함)
    "lounge_b": dict(per="person", krw=0, grade="○", src="공개본에서 가격 근거 자료 제외", slot="조식"),
    "lounge_t": dict(per="person", krw=0, grade="○", src="공개본에서 가격 근거 자료 제외", slot="기타"),
    "lounge_h": dict(per="person", krw=0, grade="○", src="공개본에서 가격 근거 자료 제외", slot="석식"),
    "library":  dict(per="person", krw=0, grade="○", src="공개본에서 가격 근거 자료 제외"),
    "dlibrary": dict(per="person", krw=0, grade="○", src="공개본에서 가격 근거 자료 제외"),
    "valet":    dict(per="party",  krw=0, grade="○", src="공개본에서 가격 근거 자료 제외"),
    "park":     dict(per="party",  krw=0, grade="△", src="공개본에서 가격 근거 자료 제외"),
}

# ── 수용 규모 (OCC · 회전율 분모) ────────────────────────────────────────────
ROOMS = {
    "GRAND":   dict(n=557, grade="◎", src="공개본에서 근거 자료 제외"),
    "VISTA":   dict(n=253, grade="△", src="공개본에서 근거 자료 제외"),
    "DOUGLAS": dict(n=65,  grade="◎", src="공개본에서 근거 자료 제외"),
}
SEATS = {
    "피자힐":  dict(n=96,  grade="◎", turns=7, src="공개본에서 근거 자료 제외"),
    "더뷔페":  dict(n=288, grade="◎", turns=3, src="공개본에서 근거 자료 제외"),
    "금룡":    dict(n=129, grade="◎", turns=2, src="공개본에서 근거 자료 제외"),
    "명월관":  dict(n=168, grade="◎", turns=2, src="공개본에서 근거 자료 제외"),
    "모에기":  dict(n=103, grade="◎", turns=2, src="공개본에서 근거 자료 제외"),
    "온달":    dict(n=96,  grade="◎", turns=2, src="공개본에서 근거 자료 제외"),
    "파빌리온": dict(n=81,  grade="◎", turns=3, src="공개본에서 근거 자료 제외"),
    "르파사쥬": dict(n=30,  grade="△", turns=1, src="공개본에서 근거 자료 제외"),
    "럭스바":  dict(n=120, grade="◎", turns=2, src="공개본에서 근거 자료 제외"),
}

VAT = 0.10


def net(krw: float) -> float:
    """세금 포함 결제액을 순매출로"""
    return krw / (1 + VAT)


def price_of(key: str, prop: str | None = None) -> dict:
    if key in ("room", "sleep"):
        return PRICE[f"room:{prop}"]
    return PRICE.get(key, dict(per="party", krw=0, grade="○", src="가격 없는 행동"))
