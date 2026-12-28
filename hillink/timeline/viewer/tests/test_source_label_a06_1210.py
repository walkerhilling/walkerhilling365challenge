"""A06 출처 표시(12/10): V18 판단 입력은 저장된 source_scope를 옮긴다. V16 재생의 재계산 표시는 그대로다."""
import sys
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import flow_run  # noqa: E402,F401  (operator_choice 경로)
from operator_choice.autonomy_v1 import profile_context as PC  # noqa: E402


def agent(facts, recomputed):
    # _fctx를 미리 두면 fact_context는 라이브러리 재계산 없이 이 표를 쓴다
    return NS(lib={"engine": {"facts": facts}}, _fctx=recomputed)


@pytest.mark.parametrize("scope,label", [("walkerhill", "워커힐 글"), ("related", "다른 호텔 글"),
                                         ("recent", "작성자의 다른 최근 글"), ("elsewhere", "출처 미확정")])
def test_stored_scope_wins_over_the_recomputed_context(scope, label):
    a = agent({"F1": {"source_scope": scope, "wh": scope == "walkerhill"}}, {"F1": "other"})
    assert PC.source_label(a, "F1") == label
    assert PC.source_label(a, "F1a") == label   # 요약 별칭(F1a)은 원 사실의 scope를 쓴다


def test_without_scope_the_wh_flag_then_the_old_recomputation_is_used():
    a = agent({"W": {"wh": True}, "O": {"wh": False}, "N": {}}, {"O": "other", "W": "other"})
    assert PC.source_label(a, "W") == "워커힐"
    assert PC.source_label(a, "O") == "다른 곳"
    assert PC.source_label(a, "N") == "출처 미확정"
    assert PC.source_label(a, "MISSING") == "출처 미확정"
