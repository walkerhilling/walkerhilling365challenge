"""체류·행동 계획 실행기(10/24) — 지도 화면이 /api/stay 로 부르는 별도 프로세스.
입력(stdin JSON): {"op":"visit", "personas":[...], "cond":{event}, "comp":{pid:{n,rel,kids}}, "seed":0} → {"visits":{pid:{stay,building,nights,phase,party_size,rel,layer,why}}}
                 {"op":"plan", "personas":[...], "cond":{...}, "decisions":{pid:[{turn,time,loc,label,product_label,venue_id,changed}]},
                  "base_decisions":{pid:[...]}(선택 · 기준 조건), "comp":{pid:{n,rel,kids,elder}}, "seed":0, "backend":"rules|llm|auto"}
출력: {"plans":{pid:{"scenes":[...],"backend":..,"warnings":[..]}}, "llm_available":bool}
동결 엔진(turn_view)은 부르지 않는다 — 결정은 화면이 이미 받은 엔진 결과를 그대로 넘긴다."""
import json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PL = HERE.parent / "experiments" / "persona_live"
sys.path.insert(0, str(PL))
from operator_choice.operator_world_v1_1.turn_view import turn_meta, load_all_personas  # noqa: E402
from operator_choice.operator_world_v1_1 import stay_planner as SP  # noqa: E402


def load_lib():
    out = {}
    for fn in ("persona_library.json", "persona_library.local.json"):
        f = HERE / "static" / fn
        if not f.exists():
            continue
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        ps = d.get("personas") if isinstance(d, dict) else d
        if isinstance(ps, dict):
            out.update(ps)
        else:
            for p in ps or []:
                out[p["id"]] = p
    return out


def resolve(pid, P, bars, lib, strict=False):
    """공개 등록부의 프로파일을 쓰고, 미등록 입력은 일반 데모 프로파일로 처리."""
    tr = {"profile_id": pid, "profile_source": None, "profile_loaded": False, "daily_behavior_loaded": False, "daily_missing_reason": None,
          "profile_fallback_used": False, "profile_version": None}
    if pid in P:
        tr.update(profile_source="registry", profile_loaded=True, profile_version="V1-registry", data_approval="PRODUCT_REGISTRY_V1",
                  daily_missing_reason="본제품 정량 등록부 고객 — 이번 범위에서 daily_behavior_profile 미연결(축소 모드: 성향 막대 · 후기 사실만)")
        return SP.profile(pid, P.get(pid), bars.get(pid), lib), tr
    tr.update(profile_source="generic_demo_fallback", profile_fallback_used="generic_demo_fallback", load_error="PUBLIC_PROFILE_INPUT_NOT_INCLUDED",
              daily_missing_reason="프로파일 미로드 — 일상 행동 자료 없음")
    if strict:
        return None, tr
    return SP.profile(pid, None, [], lib), tr


def main():
    q = json.loads(sys.stdin.read() or "{}")
    op = q.get("op", "plan")
    if op not in ("plan", "visit"):
        raise SystemExit("op 없음")
    P = load_all_personas()
    meta = turn_meta("dinner", P)
    bars = {p["id"]: p.get("bars") or [] for p in meta.get("personas", [])}
    lib = load_lib()
    cond = q.get("cond") or {}
    seed = int(q.get("seed") or 0)
    backend = q.get("backend") or "rules"
    strict = bool(q.get("strict_profiles"))   # True: 미등록 · 미로드 ID 는 일반 계획 대신 명시적 실패
    if op == "visit":   # 보충2 — 고객별 방문 상태(투숙 · 건물 · 박수 · 체류 단계 · 동행)를 프로파일 + 월드 조건으로 정한다(엔진 호출 없음)
        visits = {}
        for pid in q.get("personas") or []:
            prof, tr = resolve(pid, P, bars, lib, strict)
            if prof is None:
                visits[pid] = {"status": "error", "error": "프로파일 미로드(strict)", "trace": tr, "registered": False}; continue
            comp = (q.get("comp") or {}).get(pid)
            visits[pid] = SP.visit_state(prof, cond, comp, seed)
            visits[pid]["registered"] = pid in P   # 정량 등록부에 없는 ID = 개인화 정량 결정 없음
            visits[pid]["trace"] = trace_public(tr)
            if comp and comp.get("basis"): visits[pid]["basis"]["party_facts"] = comp["basis"]
        sys.stdout.write(json.dumps({"visits": visits}, ensure_ascii=False, default=list))
        return
    plans = {}
    cond_by = q.get("cond_by") or {}   # 고객별 방문 조건(여러 명 자율 모드) — 없으면 공통 조건
    for pid in q.get("personas") or []:
        prof, tr = resolve(pid, P, bars, lib, strict)
        if prof is None:
            plans[pid] = {"status": "error", "scenes": [], "error": "프로파일 미로드(strict) — 계획 생성 안 함", "trace": trace_public(tr), "registered": False}; continue
        dec = (q.get("decisions") or {}).get(pid) or []
        comp = (q.get("comp") or {}).get(pid) or {}
        cp = dict(cond, **(cond_by.get(pid) or {}))
        base = None
        bdec = (q.get("base_decisions") or {}).get(pid)
        if bdec:
            base = SP.plan_rules(prof, bdec, cp, comp, seed)
        out = SP.plan(prof, dec, cp, comp, seed, backend, base_plan=base)
        out["registered"] = pid in P
        iu = out["inputs_used"]
        out["trace"] = dict(trace_public(tr), backend_requested=out["requested"], backend_used=out["backend"],
                            planner_backend_fallback_used=out["requested"] != out["backend"], fallback_reason=out["fallback_reason"],
                            decision_context_preserved=out["decision_context_preserved"],
                            planner_inputs_verified=bool(tr["profile_loaded"] and (iu["fact_ids"] or iu["daily_slots"] or iu.get("trait_fact_ids") or iu["trait_keys"])),
                            personalization="not_personalized_generic_demo" if tr["profile_fallback_used"] else "product_registry",
                            scene_sources={k: sum(1 for x in out["scenes"] if x.get("source") == k) for k in ("observed_reference", "quantitative_decision", "generated_plan")})
        plans[pid] = out
    sys.stdout.write(json.dumps({"plans": plans, "llm_available": SP.llm_available()}, ensure_ascii=False, default=list))


def trace_public(tr):
    return dict(tr)


if __name__ == "__main__":
    main()
