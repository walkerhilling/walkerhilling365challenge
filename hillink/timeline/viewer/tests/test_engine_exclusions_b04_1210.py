"""B04: engine_world_for records the candidates it drops (record only, never in the model's world_exclusions)."""
import copy
import sys
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch

VIEWER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(VIEWER))
sys.path.insert(0, str(VIEWER.parent / "experiments" / "persona_live"))

from operator_choice.autonomy_v1 import agent_day as AD


def offer(oid, kind="activity", venue="X", **kw):
    return dict(id=oid, kind=kind, venue=venue, available=True, **kw)


class World:
    def __init__(self, offers):
        self.offers = offers

    def engine_world(self, t):
        return dict(offers=copy.deepcopy(self.offers), hotel_catalog_exclusions=[])


def actor(**kw):
    base = dict(stay=True, checked_out=False, checked_in=True, C={"kids": 0}, checked=set(), vs={}, B=None, room="R1",
                visit_history={})
    return NS(**(base | kw))


def run(a, offers, blocked=None, event_blocked=False, closure=()):
    with patch.object(AD.LG, "blocked", side_effect=lambda a, place: (blocked or {}).get(place)), \
         patch.object(AD.LG, "event_blocked", return_value=event_blocked), \
         patch.object(AD, "_engine_closure_interval", side_effect=lambda a, w, t, o: o["id"] in closure), \
         patch.object(AD, "delivery_offer", return_value=None):
        return AD.engine_world_for(a, World(offers), 600)


def test_each_engine_rule_records_one_reason():
    cases = [
        (actor(stay=False), [offer("POOL")], {}, False, (), "GUEST_ONLY_NOT_CURRENT_GUEST"),
        (actor(C={"kids": 1}), [offer("SAUNA")], {}, False, (), "ADULT_ONLY_WITH_CHILDREN"),
        (actor(), [offer("EVENT_X", kind="event")], {}, True, (), "EVENT_ACCESS_BLOCKED"),
        (actor(), [offer("SKYARD")], {"SKYARD": "비투숙 불가"}, False, (), "ACCESS_TABLE_BLOCKED"),
        (actor(), [offer("FOREST_WALK")], {}, False, ("FOREST_WALK",), "OPERATOR_CLOSURE_OVERLAP"),
    ]
    for a, offers, blocked, ev, closure, reason in cases:
        w = run(a, offers, blocked, ev, closure)
        assert w["offers"] == []
        assert w["engine_exclusions"] == [dict(offer_id=offers[0]["id"], reason=reason)]
        assert w["hotel_catalog_exclusions"] == []   # not mixed into the catalog list (m4 packet stays the same)


def test_nothing_dropped_gives_empty_list():
    w = run(actor(), [offer("FOREST_WALK")])
    assert [o["id"] for o in w["offers"]] == ["FOREST_WALK"]
    assert w["engine_exclusions"] == []


def test_room_rest_is_not_a_guest_only_drop():
    # edge: ROOM_REST is in GUEST_ENGINE but kept for non-guests by the existing rule
    w = run(actor(stay=False), [offer("ROOM_REST")])
    assert [o["id"] for o in w["offers"]] == ["ROOM_REST"]
    assert w["engine_exclusions"] == []


def test_engine_exclusions_survive_the_four_wrappers():
    from operator_choice.autonomy_v1 import candidate_services as CS, event_scenarios as ES, hotel_runtime as HR
    from operator_choice.autonomy_v1 import operational_environment as OE
    mark = [dict(offer_id="SKYARD", reason="ACCESS_TABLE_BLOCKED")]
    native = dict(offers=[], hotel_catalog_exclusions=[], engine_exclusions=mark)
    a = actor(sc={}, used=set(), hunger_e=0.0, visit_e={}, pid="P", loc="LOBBY", N=2)
    snapshot = dict(event_card_id="NONE", venue_id="X", meal_fraction=0, scenario_id="S", snapshot_sha256="0", weather={},
                    sources=[dict(record={"행사 · 상품명": "X"})])
    installs = [
        ("operational_environment", lambda: OE.install()),
        ("hotel_runtime", lambda: HR.install(NS())),
        ("candidate_services", lambda: CS.install("2026-11-14")),
        ("event_scenarios", lambda: ES.install(dict(scenario_snapshot=snapshot, date="2026-11-14"))),
    ]
    for name, install in installs:
        with patch.object(AD, "engine_world_for", side_effect=lambda *_: copy.deepcopy(native)), \
             patch.object(HR.H, "enabled", return_value=True), install():
            assert AD.engine_world_for(a, None, 600)["engine_exclusions"] == mark, name
