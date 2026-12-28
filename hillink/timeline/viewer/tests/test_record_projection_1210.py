"""V18 판단 기록의 input_context는 보낸 사본의 투영이다. 보낸 사본에 없는 상품 price_status를 null로 남기지 않는다."""
import sys
from pathlib import Path

import pytest

TESTS = Path(__file__).resolve().parent
sys.path[:0] = [str(TESTS), str(TESTS.parent)]
import test_sauna_policy_1103  # noqa: E402,F401  (실험 패키지 경로를 잡는다)
from operator_choice.autonomy_v1 import agent_experience as X  # noqa: E402

PRODUCT = dict(sku_id="HC-TEST-1", label="합성 상품", unit_price_krw=10000, billing_unit="person", role="MAIN",
               included_components=None, price_status="EXISTING_REFERENCE")


def products(confidence, sent_status):
    product = dict(PRODUCT) if sent_status else {k: v for k, v in PRODUCT.items() if k != "price_status"}
    context = dict(personal=dict(evidence_records=[]), menus={"meal:TEST": [product]}, actions=[])
    plan = dict(items=[dict(sku_id="HC-TEST-1", quantity=1)])
    return X.decision_context(context, [plan], confidence)["products"]


def test_v18_record_has_no_price_status_key():
    assert products({}, sent_status=False) == [{k: v for k, v in PRODUCT.items() if k != "price_status"}]


@pytest.mark.parametrize("sent_status", [True, False])
def test_v16_record_keeps_the_price_status_key(sent_status):
    assert products(None, sent_status)[0]["price_status"] == ("EXISTING_REFERENCE" if sent_status else None)


@pytest.mark.parametrize("confidence,expected", [({}, False), (None, True)])
def test_consequences_key_only_in_v16_records(confidence, expected):
    action = dict(action_id="leave_visit", label="귀가", kind="ACTIVITY", scope="방문이 끝남(귀가)")
    context = dict(personal=dict(evidence_records=[]), menus={}, actions=[action])
    row = X.decision_context(context, [], confidence)["actions"][0]
    assert ("consequences" in row) is expected and row.get("scope") == "방문이 끝남(귀가)"


def test_v18_record_keeps_grade_by_fact_the_sent_copy_leaves_out():
    sent = dict(personal=dict(evidence_records=[dict(fact_ids=["F1", "F2"], summary="s")]), menus={}, actions=[])
    grades = {"F1": [dict(facet="f", grade="rep")]}
    fact = X.decision_context(sent, [dict(supporting_fact_ids=["F1"])], {}, (), grades)["facts"][0]
    assert fact["grade_by_fact"] == {"F1": [dict(facet="f", grade="rep")], "F2": []}
    assert "grade_by_fact" not in X.decision_context(sent, [dict(supporting_fact_ids=["F1"])], {})["facts"][0]
