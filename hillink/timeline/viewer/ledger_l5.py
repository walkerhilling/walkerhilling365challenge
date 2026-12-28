#!/usr/bin/env python3
"""Shared product-ledger conversion helpers."""














from __future__ import annotations

import csv
import json
import re
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
TL = HERE.parent
NOMINAL_DATE = (
    "2026-01-01"  # 표기용 가상일(엔진은 날짜를 받지 않음 · 요일 가격 미적용)
)

L5_COLS = [
    "구매 날짜",
    "L1",
    "L2 부문",
    "L3 업장",
    "L4 상품",
    "성별",
    "대표자 연령",
    "구성·방문 목적",
    "AI 유형",
    "투숙",
    "행사",
    "수량",
    "결제액",
    "순매출",
]  # viewer/engine.py 와 같은 열
EXTRA = [
    "고객",
    "내부 ID",
    "원장 범위",
    "체류 단계",
    "체류 일차",
    "시각",
    "장면",
    "상태",
    "순매출 상태",
    "단가",
    "과금 단위",
    "확정 결제액",
    "가정 결제액",
    "가격 등급",
    "가격 근거",
    "엔진 결정",
    "상품 ID",
    "라이브러리 유형",
    "이용 인원",
    "판매 수량",
    "판매 단위",
    "수량 역할",
    "확인 메모",
]

# ── 장면 위치 → (L2, L3) — prices.py · 온톨로지 업장 이름(구조만)
LOC_L23 = {
    "DOUGLAS_LOUNGE": ("F&B", "더글라스 라운지"),
    "THE_BUFFET": ("F&B", "더뷔페"),
    "PIZZA_HILL": ("F&B", "피자힐"),
    "MYONGWOLGWAN": ("F&B", "명월관"),
    "ONDAL": ("F&B", "온달"),
    "GEUMRYONG": ("F&B", "금룡"),
    "MOEGI": ("F&B", "모에기"),
    "THE_PAVILION": ("F&B", "파빌리온"),
    "LE_PASSAGE": ("F&B", "르파사쥬"),
    "LUX_BAR": ("F&B", "럭스바"),
    "GOLF_CLUB": ("레저", "실내 골프"),
    "SKYARD": ("레저", "스카이야드"),
    "GRAND_POOL": ("레저", "수영장"),
    "VISTA_POOL": (
        "레저",
        "수영장",
    ),  # 럭스바: 카탈로그 category F&B · 장면은 음료 구매 (11/02 정정 — 온톨로지 참조표 ontology_l3_1010.csv 는 ROOM)
    "WELLNESS_SAUNA": ("레저", "웰니스 사우나"),
    "THEATRE_OF_LIGHT": ("레저", "빛의 시어터"),
    "RIVERPARK": ("레저", "리버파크"),
}
ROOM_L3 = {"GRAND": "그랜드", "VISTA": "비스타", "DOUGLAS": "더글라스"}
UNMAPPED_L3 = {
    "GRAND_LIBRARY": "라이브러리(투숙객 무료 · 온톨로지 업장 없음)",
    "AG_GARDEN": "더글라스 가든(무료 산책)",
    "FITNESS": "피트니스(투숙객 무료 · 온톨로지 업장 없음)",
}

# ── 라이브러리 유형 → 온톨로지 목적(9) — 이름이 같은 뜻일 때만 대응 · 나머지는 '미대응'으로 남김(확대 단계에서 결정)
TYPE_PURPOSE = {
    "커플 · 기념일": "커플·기념일",
    "가족 · 영유아": "가족·친족",
    "가족 · 부모 동반": "가족·친족",
    "혼자 휴식": "혼자 휴식",
    "친구 모임": "친구·모임",
    "업무 · 출장": "비즈니스·접대",
    "미식": "미식 방문",
    "스포츠 목적": "골프·스포츠 모임",
}
TYPE_FIX = {}

# ── 객실 가정값 — menu.csv 공식 패키지(◎) · 기존 파이프라인 prices.py room:* 와 같은 패키지 기준. (건물, 조식 포함 여부, 1인 여부) → 상품명
ROOM_ASSUME = {
    ("GRAND", False, False): "캠크닉 인더 포레스트 TYPE 1",
    ("GRAND", True, False): "캠크닉 인더 포레스트 TYPE 2",
    ("VISTA", False, False): "[가을] 어텀 캠크닉 TYPE 1",
    ("VISTA", True, False): "[가을] 어텀 캠크닉 TYPE 2",
    ("DOUGLAS", False, False): "Rest Together · 2인",
    ("DOUGLAS", True, False): "Rest Together · 2인",
    ("DOUGLAS", False, True): "[1인] 나홀로 쉼 · 1박",
    ("DOUGLAS", True, True): "[1인] 나홀로 쉼 · 1박",
}
ROOM_ASSUME_CLUB = {
    "GRAND": "캠크닉 인더 포레스트 TYPE 3"
}  # 클럽 스위트 + 클럽 라운지(조식 포함)


def load_menu():
    rows = list(csv.DictReader((TL / "menu.csv").open(encoding="utf-8-sig")))
    return {(r["업장"], r["상품"]): r for r in rows}


def load_types():
    lib = {
        p["id"]: p
        for p in json.loads(
            (HERE / "static" / "persona_library.json").read_text(
                encoding="utf-8"
            )
        )["personas"]
    }
    out = {}
    for pid, p in lib.items():
        out[pid] = TYPE_FIX[pid] if pid in TYPE_FIX else p.get("type_group")
    return out


def display_no():
    t = (HERE / "static" / "display_registry.js").read_text(encoding="utf-8")
    E = json.loads(t[t.index("{") : t.rindex("}") + 1])["entries"]
    return {k: "No." + v["no"] for k, v in E.items()}


QTY_RE = re.compile(
    r"([0-9][0-9,]*)원\s*×\s*([0-9]+)\s*(인|명|객실|세트|개|판|잔|박|건|회|시간|캔)"
)


def turn_choices(e, pid):
    """턴 결정(정량 엔진) — turn → choice(product_id · price) · 장면 금액 독립 대조용"""
    out = {}
    for R in e.get("runs") or []:
        for c in R.get("customers") or []:
            if c.get("persona_id") == pid and c.get("choice"):
                out[R.get("turn")] = c["choice"]
    return out


def day_rows(pid, event, e, scope, day_idx, meta):
    """한 하루(plan) → 원장 행 · 장면 수 · 대조 결과"""
    pl = e["plans"][pid]
    v = e["visits"][pid]
    party = int(v.get("party_size") or 1)
    stay = bool(v.get("stay"))
    phase = v.get("phase") or ("visit" if not stay else "mid")
    ty = meta["types"].get(pid)
    purpose = TYPE_PURPOSE.get(ty or "", None)
    base = {
        "구매 날짜": NOMINAL_DATE,
        "L1": "전체",
        "성별": "미설정",
        "대표자 연령": "미설정",
        "구성·방문 목적": purpose or f"미대응({ty or '유형 확인 중'})",
        "AI 유형": "미설정",
        "투숙": "투숙" if stay else "비투숙",
        "행사": "행사 없음",
        "고객": meta["no"].get(pid, pid),
        "내부 ID": pid,
        "원장 범위": scope,
        "체류 단계": {
            "checkin": "체크인 당일",
            "mid": "연박 중간일",
            "checkout": "체크아웃 당일",
            "visit": "비투숙 당일",
        }.get(phase, phase),
        "체류 일차": day_idx,
        "라이브러리 유형": ty or "유형 확인 중",
    }
    rows, notes, cnt = [], [], defaultdict(int)
    turns = turn_choices(e, pid)
    bf_included = False
    seen_fac = defaultdict(int)
    for sc in pl.get("scenes") or []:
        ch = (sc.get("basis") or {}).get("charge") or {}
        st = ch.get("status")
        if st in (None, "구매 없음"):
            cnt["구매 없음"] += 1
            continue
        loc, act = sc.get("loc"), sc.get("act") or ""
        if loc in LOC_L23:
            l2, l3 = LOC_L23[loc]
        elif loc == "FOREST_PARK":
            l2, l3 = ("레저", "포레스트 파크")
        elif loc and loc.endswith("_ROOM"):
            l2, l3 = ("ROOM", "IRD")  # 객실에서 먹는 룸서비스
        else:
            l2, l3 = ("미매핑", UNMAPPED_L3.get(loc, loc or "?"))
        krw = ch.get("krw")
        per = ch.get("per")
        basis = ch.get("basis") or ""
        m = QTY_RE.search(basis)
        unit = (
            int(m.group(1).replace(",", ""))
            if m
            else (krw if krw is not None else None)
        )
        qty = (
            int(m.group(2)) if m else (party if sc.get("meal") else 1)
        )  # 장면 총액은 엔진 금액 그대로; 추정 수량을 금액에 곱하지 않음
        unit_kind = (
            {
                "인": "1인",
                "명": "1인",
                "객실": "객실당",
                "세트": "세트",
                "개": "개",
                "판": "판",
                "잔": "잔",
                "박": "박",
                "건": "건",
                "회": "회",
                "시간": "시간",
                "캔": "캔",
            }.get(m.group(3), per)
            if m
            else (
                {"객실": "객실당", "인": "1인"}.get(
                    per, "1인" if sc.get("meal") else "건"
                )
            )
        )
        if (ch.get("sku_contract") or {}).get(
            "billing_unit"
        ) == "portion_person_mapping_pending":
            unit_kind = "단위 미확인"
        status = {
            "유료": "실결제",
            "무료": "무료",
            "포함": "포함",
            "가격 미정": "금액 미확인",
        }.get(st, st)
        memo = []
        tchoice = turns.get(sc.get("turn")) if sc.get("turn") else None
        if tchoice:  # 독립 대조: 엔진 결정 1인가 × 인원 = 장면 금액
            pr = tchoice.get("price") or {}
            if status == "실결제":
                contract = ch.get("sku_contract") or {}
                exp = (
                    contract["unit_price_krw"] * contract["billing_quantity"]
                    if contract.get("billing_unit") in ("set", "order")
                    else (pr.get("paid_krw") or 0) * (qty if m else party)
                )
                if krw != exp:
                    memo.append(f"엔진 결정가 대조 불일치({exp:,})")
            if status == "포함" and not pr.get("in_package"):
                memo.append("엔진 결정은 포함 아님")
        if status == "포함" and sc.get("meal") == "breakfast":
            bf_included = True
        if per == "객실" and status == "실결제":
            seen_fac[loc] += 1
            if seen_fac[loc] > 1:
                memo.append(
                    "같은 날 같은 시설 객실당 요금 재부과(1일 1회 규칙 미확인)"
                )
        if status == "실결제" and m and unit * qty != krw:
            memo.append("단가×수량 ≠ 금액")
        paid = krw if status == "실결제" else 0
        rows.append(
            dict(
                base,
                **{
                    "L2 부문": l2,
                    "L3 업장": l3,
                    "L4 상품": (ch.get("sku_contract") or {}).get("label")
                    or sc.get("label")
                    or act,
                    "수량": qty,
                    "결제액": paid,
                    "순매출": "",
                    "순매출 상태": "세금·회계 기준 미확인 · 미계산",
                    "시각": f"{sc['t0'] // 60:02d}:{sc['t0'] % 60:02d}",
                    "장면": act,
                    "상태": status,
                    "단가": unit if unit is not None else "",
                    "과금 단위": unit_kind,
                    "확정 결제액": paid,
                    "가정 결제액": paid,
                    "가격 등급": ch.get("grade") or "",
                    "가격 근거": basis[:160],
                    "엔진 결정": (
                        "정량 엔진 턴" if sc.get("turn") else "계획기"
                    ),
                    "상품 ID": (ch.get("sku_contract") or {}).get("sku_id")
                    or (tchoice or {}).get("product_id", ""),
                    "이용 인원": party if sc.get("meal") else "",
                    "판매 수량": int(m.group(2)) if m else "",
                    "판매 단위": m.group(3) if m else "",
                    "수량 역할": (
                        "명시된 판매 단위"
                        if m
                        else (
                            "이용 인원(판매 수량 아님)"
                            if sc.get("meal")
                            else "판매 단위 미확인"
                        )
                    ),
                    "확인 메모": " | ".join(memo),
                },
            )
        )
        if ch.get("sku_contract"):
            rows[-1]["선택 SKU 계약"] = ch["sku_contract"]
        cnt[status] += 1
    return rows, cnt, bf_included, base, v


def room_row(base, v, bf_included, menu, nights_here):
    """객실 행 — 확정 금액 없음(실결제 근거 미확인) · 가정값만. nights_here = 이 원장에 넣는 박수(하루 원장: 그 날 밤 1박 · 체크아웃 당일 0)"""
    if not v.get("stay") or nights_here <= 0:
        return None
    B = v.get("building")
    party = int(v.get("party_size") or 1)
    club = bool(v.get("club"))
    name = (
        ROOM_ASSUME_CLUB.get(B)
        if club
        else ROOM_ASSUME.get((B, bf_included, party == 1 and B == "DOUGLAS"))
    )
    r = menu.get((ROOM_L3.get(B, B), name)) if name else None
    unit = int(r["단가"]) if r else None
    memo = ["실결제 근거 없음 — 가정값(기존 온톨로지와 같은 패키지 기준)"]
    if bf_included:
        memo.append(
            "엔진이 조식 '포함'으로 계산 → 조식 포함 패키지로 가정(조식 0원 · 이중 계산 없음)"
        )
    if party > 2:
        memo.append(
            f"{party}인 — 패키지는 2인 기준 · 추가 인원 · 객실 수 미확인(1실 가정)"
        )
    rs = v.get("review_stay") or {}
    if rs and rs.get("same") is False:
        memo.append(
            f"시뮬레이션 숙박({ROOM_L3.get(B, B)})이 후기 숙박({rs.get('label')})과 다름"
        )
    layer = v.get("layer_stay") or v.get("layer")
    assume = (unit or 0) * nights_here
    return dict(
        base,
        **{
            "L2 부문": "ROOM",
            "L3 업장": ROOM_L3.get(B, B),
            "L4 상품": f"객실 1박 · {name or '상품 미정'}",
            "수량": nights_here,
            "결제액": 0,
            "순매출": "",
            "순매출 상태": "세금·회계 기준 미확인 · 미계산",
            "시각": "",
            "장면": "room_night",
            "상태": "금액 미확인",
            "단가": unit or "",
            "과금 단위": "1박 · 객실",
            "확정 결제액": 0,
            "가정 결제액": assume,
            "가격 등급": (r or {}).get("등급", ""),
            "가격 근거": f"menu.csv {ROOM_L3.get(B, B)} · {name} · {(r or {}).get('단위', '')} · 포함: {((r or {}).get('포함') or '')[:60]}",
            "엔진 결정": f"방문 조건({layer})",
            "상품 ID": "",
            "이용 인원": party,
            "판매 수량": nights_here,
            "판매 단위": "객실 박수(가정)",
            "수량 역할": "숙박 가정 수량 · 결제 수량 미확인",
            "확인 메모": " | ".join(memo),
        },
    )


def aggregate(rows):
    agg = {
        k: defaultdict(lambda: [0, 0, 0])
        for k in ("L4", "L3", "L2", "L1", "고객", "고객·일")
    }
    for r in rows:
        keys = {
            "L4": (r["L2 부문"], r["L3 업장"], r["L4 상품"]),
            "L3": (r["L2 부문"], r["L3 업장"]),
            "L2": (r["L2 부문"],),
            "L1": ("전체",),
            "고객": (r["원장 범위"], r["행사"], r["고객"]),
            "고객·일": (r["원장 범위"], r["행사"], r["고객"], r["체류 일차"]),
        }
        for lv, k in keys.items():
            a = agg[lv][
                (
                    (r["원장 범위"], r["행사"]) + k
                    if lv not in ("고객", "고객·일")
                    else k
                )
            ]
            a[0] += int(r["수량"])
            a[1] += int(r["확정 결제액"])
            a[2] += int(r["가정 결제액"])
    return agg
