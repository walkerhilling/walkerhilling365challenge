"""A25: review-fact rule hits on the V18 model path - wider negation, and an immediate departure is not lingering. Synthetic sentences only."""
import sys
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

VIEWER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(VIEWER))
sys.path.insert(0, str(VIEWER.parent / "experiments" / "persona_live"))

from operator_choice.autonomy_v1 import agent_day as AD, autonomous_agent as A  # noqa: E402

SP = AD.SP

# (synthetic sentence, hits before A25, hits on the V18 model path)
TABLE = [
    ("체크아웃 후 바로 이동했다", {"linger"}, set()),
    ("체크아웃 후 곧장 귀가했다", {"linger"}, set()),
    ("퇴실 후에 바로 출발했다", {"linger"}, set()),
    ("일찍 일어나 늦잠은 못 잤다", {"late"}, set()),
    ("늦잠을 못잤다", {"late"}, set()),
    ("늦잠 안 잤다", {"late"}, set()),
    ("늦게 일어나지 않고 조식을 먹었다", {"late"}, set()),
    ("체크아웃 후 산책을 하지 않았다", set(), set()),
    ("레이트 체크아웃은 신청하지 않았다", set(), set()),
    ("레이트 체크아웃으로 머물렀다", {"linger"}, {"linger"}),
    ("퇴실 후 로비 카페에서 시간을 보냈다", {"cafe", "linger"}, {"cafe", "linger"}),
    ("늦잠을 잤다", {"late"}, {"late"}),
    ("연못 옆 정원을 걸었다", {"garden_walk"}, {"garden_walk"}),
    ("안내받아 수영장에 갔다", {"pool"}, {"pool"}),
    ("수영장 안에서 오래 놀았다", {"pool"}, {"pool"}),
    ("객실 안 욕조에서 쉬었다", {"room_bath"}, {"room_bath"}),
    ("방 안 소파에서 오래 쉬었다", set(), set()),
    ("수영장 안 카페에서 시간을 보냈다", {"pool", "cafe"}, {"pool", "cafe"}),
    ("마지못해 수영장에 갔다", {"pool"}, {"pool"}),
    ("수영장에 가려다 잘못했다", set(), set()),   # '잘못했다' stays a negation (already in the original rules)
    # limit: the whole sentence is judged, so a negation elsewhere in it drops the lingering too
    ("퇴실 후 카페에 갔지만 산책은 하지 않았다", set(), set()),
]


def actor(model, policy=A.POLICY_V18):
    return NS(sc=dict(hybrid_policy=policy)), {"HILLINK_AUTONOMOUS_AGENT": "1"} if model else {}


def hits(gist, model=True, policy=A.POLICY_V18, monkeypatch=None):
    a, env = actor(model, policy)
    for k, v in env.items():monkeypatch.setenv(k, v)
    if not env:monkeypatch.delenv("HILLINK_AUTONOMOUS_AGENT", raising=False)
    neg, over = AD.profile_fact_rules(a)
    return set(SP.fact_hits([dict(id="F1", gist=gist, feat="", kind="fact")], neg_rx=neg, over=over))


@pytest.mark.parametrize("gist,before,v18", TABLE)
def test_v18_rules_on_synthetic_sentences(gist, before, v18, monkeypatch):
    assert hits(gist, model=False, monkeypatch=monkeypatch) == before
    assert hits(gist, monkeypatch=monkeypatch) == v18


def test_v18_only_removes_hits(monkeypatch):
    # the change narrows: every V18 hit set is a subset of the original one on the same sentences
    for gist, *_ in TABLE:
        assert hits(gist, monkeypatch=monkeypatch) <= hits(gist, model=False, monkeypatch=monkeypatch), gist


@pytest.mark.parametrize("model,policy", [(False, A.POLICY_V18), (True, A.POLICY)])
def test_rule_path_and_v16_keep_the_original_rules(model, policy, monkeypatch):
    a, env = actor(model, policy)
    for k, v in env.items():monkeypatch.setenv(k, v)
    if not env:monkeypatch.delenv("HILLINK_AUTONOMOUS_AGENT", raising=False)
    assert AD.profile_fact_rules(a) == (SP.NEG_BASE + "|" + AD.INCOMPLETE_NEG, AD.EV_OVER)


def test_rule_values_keep_their_fact_ids_on_the_v18_path(monkeypatch):
    monkeypatch.setenv("HILLINK_AUTONOMOUS_AGENT", "1")
    neg, over = AD.profile_fact_rules(NS(sc=dict(hybrid_policy=A.POLICY_V18)))
    facts = [dict(id="F1", gist="체크아웃 후 바로 이동했다", feat="", kind="fact"),
             dict(id="F2", gist="레이트 체크아웃으로 머물렀다", feat="", kind="fact"),
             dict(id="F3", gist="늦잠을 못잤다", feat="", kind="fact")]
    a = NS(rest_limit=3.4, stay=True, traits={}, P=dict(fact_hits=SP.fact_hits(facts, neg_rx=neg, over=over), bars={}, facets={}))
    rules = AD.profile_rules(a)
    assert rules["fact_ids"] == {"linger": ["F2"]}
    assert (rules["day2_wake"], rules["post_checkout_end"]) == ("07:30", "15:30")


@pytest.mark.parametrize("gist", ["객실 안 욕조에서 쉬었다", "방 안 소파에서 오래 쉬었다", "수영장 안 카페에서 시간을 보냈다"])
def test_place_an_is_not_a_negation(gist, monkeypatch):
    import re
    monkeypatch.setenv("HILLINK_AUTONOMOUS_AGENT", "1")
    neg, _ = AD.profile_fact_rules(NS(sc=dict(hybrid_policy=A.POLICY_V18)))
    assert re.search(neg, gist) is None
