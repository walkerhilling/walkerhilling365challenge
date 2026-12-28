"""Profile rule values (wake, post-checkout end, arrival, rest limit) record the review facts they came from."""
import sys
from pathlib import Path
from types import SimpleNamespace as NS

VIEWER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(VIEWER))
sys.path.insert(0, str(VIEWER.parent / "experiments" / "persona_live"))

from operator_choice.autonomy_v1 import agent_day as AD


def fact(fid, gist):
    return dict(id=fid, gist=gist, feat="", kind="fact")


def actor(facts=(), bars=None, facets=None, traits=None, stay=True):
    hits = AD.SP.fact_hits(list(facts))
    return NS(rest_limit=3.4, stay=stay, traits=traits or {},
              P=dict(fact_hits=hits, bars=bars or {}, facets=facets or {}))


def test_rule_codes_keep_their_fact_ids():
    a = actor([fact("F1", "늦잠을 잤다"), fact("F2", "퇴실 후 산책하며 머물렀다"), fact("F3", "수영장 이용")])
    rules = AD.profile_rules(a)
    assert rules["fact_hits"] == ["late", "linger"]   # existing record unchanged
    assert rules["fact_ids"] == {"late": ["F1"], "linger": ["F2"]}
    assert (rules["day2_wake"], rules["post_checkout_end"]) == ("08:30", "15:30")


def test_negated_fact_is_not_recorded():
    # edge: the existing negation filter drops "자지 않았다", so only F1 backs the late rule
    a = actor([fact("F1", "늦잠을 잤다"), fact("F2", "늦잠을 자지 않았다")])
    assert AD.profile_rules(a)["fact_ids"] == {"late": ["F1"]}


def test_no_rule_hit_gives_empty_ids_and_default_times():
    rules = AD.profile_rules(actor([fact("F3", "수영장 이용")]))
    assert rules["fact_ids"] == {} and rules["fact_hits"] == []
    assert (rules["day2_wake"], rules["post_checkout_end"]) == ("07:30", "14:00")


def test_rest_limit_basis_names_levels_and_facet_evidence():
    traits = {"facets": {
        "warm_rest": {"present": True, "level": 0.5, "evidence": [{"fact_id": "F9"}, {"fact_id": "F7"}, {"fact_id": "F9"}]},
        "active": {"present": False, "level": 0.8, "evidence": [{"fact_id": "F8"}]},   # not present: level 0, no basis
    }}
    a = actor(bars={"rest_need": 0.3}, facets={"warm_rest": 0.5, "active": 0.0}, traits=traits)
    assert AD.profile_rules(a)["rest_limit_basis"] == {
        "rest_need": {"source": "bars", "level": 0.3, "fact_ids": None},   # bars carry no fact ids: None, not []
        "warm_rest": {"source": "facets", "level": 0.5, "fact_ids": ["F7", "F9"]},
        "active": {"source": "facets", "level": 0.0, "fact_ids": []},
    }
