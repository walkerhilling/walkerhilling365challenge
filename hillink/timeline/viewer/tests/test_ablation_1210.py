"""판단 입력 요소별 끄기(ablation.py) 단위 확인(12/10). 실행 단위 확인은 test_judgment_input_snapshot_1210.py에 있다."""
import copy
import sys
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import flow_run  # noqa: E402,F401  (operator_choice 경로)
from operator_choice.autonomy_v1 import ablation as AB, autonomous_agent as A  # noqa: E402

V18 = A.POLICY_V18
REMOVED_IN_V18 = (18, 26, 27, 34, 51, 58, 59, 69, 78, 79, 102, 108)


def leaves(value, path=""):
    if isinstance(value, dict):
        return {p for k, x in value.items() for p in leaves(x, f"{path}.{k}" if path else k)}
    if isinstance(value, list):
        return {p for i, x in enumerate(value) for p in leaves(x, f"{path}[{i}]")}
    return {path}


CONTEXT = {
    "personal": {"profile": {"companion": "x"}, "evidence_grades": {"a": 1}, "coverage": {"sent": 1}},
    "visit": {"budget": "UNKNOWN", "purpose": {"status": "UNCONFIRMED", "basis": "b"}, "date": "2026-09-10"},
    "actions": [
        {"action_id": "public_rest", "label": "공용 로비에서 잠시 쉬며 대기 · 좌석 미확인", "scope": "다녀온 뒤 다시 고름",
         "access_contract": "c", "execution": "REST"},
        {"action_id": "meal:X", "label": "피자힐", "execution": "MEAL",
         "existing_orders": [{"items": [], "total_krw": 1, "price_note": "n", "included_benefit": {"payable_krw": 0}}]},
    ],
    "menus": {"meal:X": [{"sku_id": "S1", "price_tier": "T", "price_status": "P", "regular_price_krw": 2,
                          "discount_percent": 50}]},
    "world_exclusions": [{"action_id": "y", "reasons": ["CLOSED"]}],
}


def test_sentence_table_tiles_v18_prompt_exactly():
    lines = AB._lines(V18, A.SYSTEM_V18)
    assert "\n".join(" ".join(s for _, s in line) for line in lines) == A.SYSTEM_V18
    ids = ["S%03d" % i for i in range(1, 110) if i not in REMOVED_IN_V18]
    a21 = ids.index("S021") + 1   # A21 평가 문장은 S021 다음
    ids = ids[:a21] + ["S114", "S115", "S116", "S117", "S118"] + ids[a21:]
    assert [sid for sid, _ in AB.SENTENCES_V18] == ids[:4] + ["S110", "S111", "S112", "S113"] + ids[4:]   # A08 믿음 문장은 S004 다음 줄
    assert set(AB.SENTENCES) == {V18}


def test_empty_list_returns_the_same_objects(monkeypatch):
    monkeypatch.delenv(AB.ENV, raising=False)
    assert AB.current() == ()
    assert AB.system(V18, A.SYSTEM_V18) is A.SYSTEM_V18
    assert AB.context(CONTEXT) is CONTEXT
    assert "ablation" not in A.configuration()
    assert "ablation.py" in A.configuration()["source_sha256"]


@pytest.mark.parametrize("sid,text", AB.SENTENCES_V18)
def test_one_sentence_off_removes_only_that_sentence(sid, text):
    out = AB.system(V18, A.SYSTEM_V18, (sid,))
    assert text not in out and len(A.SYSTEM_V18) - len(out) == len(text) + 1
    position = 0
    for other, sentence in AB.SENTENCES_V18:
        if other != sid:
            position = out.index(sentence, position) + len(sentence)


def test_all_sentences_of_a_line_off_drop_the_line():
    lines = AB._lines(V18, A.SYSTEM_V18)
    k = next(i for i, line in enumerate(lines) if len(line) > 2 and i)
    out = AB.system(V18, A.SYSTEM_V18, tuple(sid for sid, _ in lines[k]))
    assert out == "\n".join(" ".join(s for _, s in line) for i, line in enumerate(lines) if i != k)


def test_sentence_ids_need_a_table_that_matches_the_prompt():
    with pytest.raises(ValueError, match="NOT_DEFINED_FOR_POLICY"):
        AB.system(A.POLICY, A.SYSTEM, ("S004",))
    with pytest.raises(ValueError, match="TABLE_MISMATCH"):
        AB.system(V18, A.SYSTEM_V18.replace("굶었다는", "굶었다고"), ("S001",))


@pytest.mark.parametrize("raw", ["S119", "S108", "S102", "S034", "FIELD:visit.nope", "FIELD:personal.profile.profile_inference", "FIELD:visit.budget", "DISPLAY:native_code", "DISPLAY:label:없음", "DISPLAY:schedule", "DAY_END_REVIEW"])
def test_unknown_ids_are_refused(raw, monkeypatch):
    with pytest.raises(ValueError, match="ABLATION_ID_UNKNOWN"):
        AB.parse(raw)
    monkeypatch.setenv(AB.ENV, raw)
    with pytest.raises(ValueError, match="ABLATION_ID_UNKNOWN"):
        A.configuration()


def test_parse_sorts_and_dedupes_and_configuration_records(monkeypatch):
    assert AB.parse(" S004 ,DISPLAY:scope,S004,") == ("DISPLAY:scope", "S004")
    monkeypatch.setenv(AB.ENV, "S004,DISPLAY:scope")
    assert A.configuration()["ablation"] == ["DISPLAY:scope", "S004"]


@pytest.mark.parametrize("item,removed", [
    ("FIELD:visit.purpose", {"visit.purpose.status", "visit.purpose.basis"}),
    ("FIELD:actions[].execution", {"actions[0].execution", "actions[1].execution"}),
    ("FIELD:world_exclusions", {"world_exclusions[0].action_id", "world_exclusions[0].reasons[0]"}),
    ("FIELD:previous_rejection", set()),
    ("DISPLAY:scope", {"actions[0].scope"}),
    ("DISPLAY:price_note", {"actions[1].existing_orders[0].price_note"}),
    ("DISPLAY:discount", {"menus.meal:X[0].regular_price_krw", "menus.meal:X[0].discount_percent"}),
])
def test_field_or_display_off_removes_only_its_paths(item, removed):
    before = copy.deepcopy(CONTEXT)
    out = AB.context(CONTEXT, (item,))
    assert CONTEXT == before and out is not CONTEXT
    assert leaves(CONTEXT) - leaves(out) == removed and leaves(out) <= leaves(CONTEXT)
    assert list(out) == [k for k in CONTEXT if k in out]   # stable_prefix 직렬화는 최상위 순서를 따른다


def test_label_suffix_off_strips_only_that_suffix():
    out = AB.context(CONTEXT, ("DISPLAY:label:좌석 미확인", "DISPLAY:label:투숙객"))
    assert [x["label"] for x in out["actions"]] == ["공용 로비에서 잠시 쉬며 대기", "피자힐"]


def test_field_and_display_ids_do_not_share_a_path():
    display = {p for paths in AB.DISPLAY.values() for p in paths}
    assert not display & set(AB.FIELDS)
    assert not {p.split(".", 1)[1] for p in display if p.count(".") == 1} & set(AB.STRUCTURAL_ACTION_KEYS)
