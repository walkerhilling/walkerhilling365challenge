"""Source-linked notes omitted from the public release."""
































from __future__ import annotations

import random, zlib
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import agent_v4, menu as menu_mod
from prices import L3, ROOM_L3, ROOMS, SEATS, price_of, net

SEED = 20260930
# 10/14 손님마다 다른 난수 (조정값 rng_team · 기본 꺼짐) — 꺼져 있으면 모든 손님이 같은 난수 줄(Random(SEED))로 확률 선택을 해서
# 같은 차례의 선택이 손님끼리 같은 난수를 쓴다. 켜면 팀 이름으로 난수 줄을 나눠 손님끼리 독립이고, 같은 팀은 상황이 바뀌어도 같은 줄을 쓴다
RNG_TEAM = False
USE_MENU = True


def spend_lines(m, k=1, capacity=None, menu="default"):
    """한 체류의 지출 줄. k 번 돌리면 금액을 k 로 나눠 평균 (줄은 전부 남김). capacity 는 generate.py 의 좌석 상한 (후기 재현에는 None)
    menu: 메뉴 선택 층 (menu.Menu). "default" 면 USE_MENU 에 따라 menu.csv — 그 날 · 그 시각에 팔리는 상품 하나를 골라 값을 붙인다.
          None 이면 prices.PRICE 의 업장당 값 하나. 후기 날짜가 2026 이전(START_AT 기본값)이면 상품표의 판매 기간이 안 맞으니 날짜만 2026 으로 옮겨 본다"""
    p = m.PERSONA
    start = getattr(m, "START_AT", datetime(2025, 1, 31, 14, 0))
    if menu == "default":
        menu = menu_mod.default() if USE_MENU else None
    incl = {(meal, place) for meal, place in (p.included_meals or ())}
    lines = []
    label2key = {a.label: a.key for a in agent_v4.catalog(p)}   # Trace.chosen 은 라벨
    for i in range(k):
        arng = random.Random((zlib.crc32(("team|" + p.name).encode()) + SEED + i) if RNG_TEAM else SEED + i)
        segs, traces = agent_v4.run_agent(p, start, verbose=False, theta=agent_v4.THETA_FIT, rng=arng, capacity=capacity)
        mrng = random.Random(zlib.crc32(p.name.encode()) + SEED + i)   # 체류마다 고정 — 상품 추첨이 재현되게
        seen_room = False
        for t in traces:
            key = label2key.get(t.chosen, t.chosen)
            if key not in L3:
                continue
            l2, l3 = L3[key]
            if key in ("room", "sleep"):
                if seen_room or not p.is_guest:
                    continue
                seen_room = True
                l3 = ROOM_L3[p.property]
            pr = price_of(key, p.property)
            slot = pr.get("slot", "기타")
            # 포함 끼니 → 0 (객실 요금에 포함)
            place = agent_v4_place(key, p)
            included = any(mm == slot and pl == place for mm, pl in incl)
            if pr["per"] == "person":
                amount = pr["krw"] * p.party_size
            elif pr["per"] == "party":
                amount = pr["krw"]
            else:  # night
                amount = pr["krw"] * max(1, p.nights)
            qty = p.party_size if pr["per"] == "person" else (max(1, p.nights) if pr["per"] == "night" else 1)
            product, grade, note = key, pr["grade"], ""
            if menu is not None and pr["krw"] > 0:
                at = t.start if t.start.year >= 2026 else t.start.replace(year=2026)
                sel = menu.pick(key, p, at, mrng)
                if sel is not None:
                    amount, qty, product, grade = sel["krw"], sel["qty"], sel["product"], sel["grade"]
                    note = sel["note"]
                else:
                    note = "상품표에 없음 · 가격표 값"
            if included:
                amount = 0
                note = "포함 끼니"
            if getattr(t, "switch", None):
                note = (note + " · " if note else "") + f"원래 {t.switch['원래']} → {t.switch['사유']}"
            lines.append(dict(t=t.start.strftime("%a %H:%M"), at=t.start, day=(t.start.date() - start.date()).days, key=key, l2=l2, l3=l3, slot=slot,
                              persons=p.party_size, qty=qty, krw=amount / k, net=net(amount / k), grade=grade, product=product, note=note))
    return lines


def agent_v4_place(key, p):
    L = agent_v4.PROPERTY[p.property]
    return {"buffet_b": "THE_BUFFET", "buffet_l": "THE_BUFFET", "buffet_d": "THE_BUFFET",
            "lounge_b": L["lounge"], "lounge_h": L["lounge"], "pizza": "PIZZA_HILL", "pizza_to": "PIZZA_HILL",
            "geum": "GEUMRYONG", "myong": "MYONGWOLGWAN", "moegi": "MOEGI", "ondal": "ONDAL",
            "lepassage": "LE_PASSAGE", "pavilion": "THE_PAVILION"}.get(key, "")


def write_l5(stays_lines):
    """Source-linked notes omitted from the public release."""
    import csv
    cols = ["체류", "구매 날짜", "성별", "대표자 연령", "구성·방문 목적", "AI 유형", "부문", "업장", "상품", "구매 수량", "결제액", "순매출", "등급", "비고"]
    with Path(__file__).with_name("revenue_l5.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f); w.writerow(cols)
        for (n, label, m), lines in stays_lines:
            p = m.PERSONA
            comp = f"{p.party_size}인" + (" · 아동 동반" if p.has_child_under_13 else "") + ("" if p.is_guest else " · 비투숙")
            if p.purpose:
                comp = f"{p.purpose} · " + comp
            start = getattr(m, "START_AT", None)
            for ln in lines:
                day = (start + timedelta(days=ln["day"])).strftime("%Y-%m-%d") if start and start.year >= 2026 else f"D{ln['day']}"
                w.writerow([n, day, p.sex or "미설정", p.age_band or "미설정", comp, p.ai_type or "미설정", ln["l2"], ln["l3"], ln.get("product", ln["key"]),
                            ln["qty"], round(ln["krw"]), round(ln["net"]), ln["grade"], ln["note"]])


def aggregate(stays_lines):
    by_l3 = defaultdict(lambda: dict(krw=0.0, persons=0, visits=0, tri=0.0))
    by_slot = defaultdict(float)
    rooms_sold = defaultdict(int); room_krw = defaultdict(float)
    total = 0.0; tri = 0.0
    for (n, label, m), lines in stays_lines:
        p = m.PERSONA
        if p.is_guest:
            rooms_sold[p.property] += 1
        for ln in lines:
            a = by_l3[(ln["l2"], ln["l3"])]
            a["krw"] += ln["krw"]; a["visits"] += 1; a["persons"] += ln["persons"]
            if ln["grade"] == "△":
                a["tri"] += ln["krw"]; tri += ln["krw"]
            by_slot[ln["slot"]] += ln["krw"]
            total += ln["krw"]
            if ln["key"] in ("room", "sleep"):
                room_krw[p.property] += ln["krw"]
    return by_l3, by_slot, rooms_sold, room_krw, total, tri
