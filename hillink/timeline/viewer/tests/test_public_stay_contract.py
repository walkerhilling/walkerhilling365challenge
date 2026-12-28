import json
import sys
import unittest
from pathlib import Path

HILLINK = Path(__file__).resolve().parents[3]
VIEWER = HILLINK / "timeline" / "viewer"
ASSUMPTIONS = (
    HILLINK
    / "timeline"
    / "experiments"
    / "persona_live"
    / "operator_choice"
    / "operator_world_v1_1"
    / "declared_assumptions.json"
)
sys.path.insert(0, str(HILLINK / "timeline" / "experiments" / "persona_live"))
sys.path.insert(0, str(VIEWER))

from operator_choice.operator_world_v1_1 import stay_planner as SP  # noqa: E402
from stay_run import resolve  # noqa: E402

PROFILE_ID = "PUBLIC_SYNTHETIC_TEST"
DECISIONS = [
    {"turn": "event", "time": "16:30", "loc": "SKYARD", "label": "event", "product_label": "Skyyard", "venue_id": "SKYARD"},
    {"turn": "dinner", "time": "18:30", "loc": "PIZZA_HILL", "label": "dinner", "product_label": "Pizza Hill", "venue_id": "PIZZA_HILL"},
]
CONDITION = {"stay": True, "building": "VISTA", "party_size": 2, "phase": "mid", "event": True}


class PublicStayContractTests(unittest.TestCase):
    def test_public_event_options_exclude_event_inputs(self):
        for name in ("event_scenario_options.json", "situation_options.json"):
            options = json.loads((VIEWER / "static" / name).read_text(encoding="utf-8"))
            self.assertEqual([event["id"] for event in options["events"]], ["none"])

    def test_library_excludes_event_schedule_cards(self):
        self.assertFalse((VIEWER / "static" / "library.js").exists())

    def test_event_scenario_inputs_are_rejected(self):
        from operator_choice.autonomy_v1 import event_scenarios

        with self.assertRaisesRegex(ValueError, "PUBLIC_EVENT_INPUTS_NOT_INCLUDED"):
            event_scenarios.snapshot(
                {"event_card_id": "PRIVATE_EVENT", "enabled": True},
                "2026-01-01",
                "day_visit",
            )

    def test_assumptions_exclude_internal_provenance_narratives(self):
        declaration = json.loads(ASSUMPTIONS.read_text(encoding="utf-8"))
        entries = declaration["entries"]
        private_metadata = {"basis", "basis_kind", "rule", "current_code", "used_in", "statement"}

        self.assertFalse(any(private_metadata.intersection(entry) for entry in entries))
        self.assertNotIn("USER_PROVIDED", declaration["note"])

    def test_unregistered_profile_fails_explicitly_in_strict_mode(self):
        profile, trace = resolve(PROFILE_ID, {}, {}, {}, strict=True)

        self.assertIsNone(profile)
        self.assertEqual(trace["profile_source"], "generic_demo_fallback")
        self.assertEqual(trace["load_error"], "PUBLIC_PROFILE_INPUT_NOT_INCLUDED")

    def test_unregistered_profile_uses_only_generic_demo_fallback(self):
        profile, trace = resolve(PROFILE_ID, {}, {}, {})

        self.assertEqual(profile["id"], PROFILE_ID)
        self.assertEqual(trace["profile_fallback_used"], "generic_demo_fallback")
        self.assertNotIn("qa", trace)

    def test_generic_demo_plan_preserves_decisions(self):
        profile, _ = resolve(PROFILE_ID, {}, {}, {})
        result = SP.plan(profile, DECISIONS, dict(CONDITION, phase="checkin"), {"n": 2, "rel": "friend"}, 7, "rules")

        self.assertEqual(result["status"], "ok", result["validation"])
        self.assertTrue(result["decision_context_preserved"])
        self.assertTrue(result["lock"]["intact"])

    def test_unknown_place_is_blocked(self):
        result = SP.check([{"t0": 900, "t1": 930, "loc": "UNKNOWN_PLACE", "act": "unknown"}], [])

        self.assertEqual(result["verdict"], "blocked")
        self.assertIn("UNKNOWN_PLACE", {item["code"] for item in result["issues"]})


if __name__ == "__main__":
    unittest.main()
