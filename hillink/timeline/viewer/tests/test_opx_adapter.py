"""CL-1024-17 운영 실험 어댑터 시험 — python3 -m unittest tests.test_opx_adapter (timeline/viewer 에서)
로컬 전용 프로필(turn_personas_ext.local.json)이 없으면 건너뜀."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
LOCAL = (
    HERE.parents[1]
    / "timeline/experiments/persona_live/operator_choice/operator_world_v1_1/turn_personas_ext.local.json"
)


def run(**kw):
    r = subprocess.run(
        [sys.executable, str(HERE / "opx_run.py")],
        input=json.dumps(
            {"op": "run", "date": "2026-10-27", "start_time": "18:30", **kw}
        ),
        capture_output=True,
        text=True,
        timeout=120,
    )
    return json.loads(r.stdout)


@unittest.skipUnless(LOCAL.exists(), "로컬 전용 프로필 없음")
class OpxAdapter(unittest.TestCase):
    def counts(self, d):
        return {
            v["venue_id"]: v["scenario_selected_count"]
            for v in d["venue_aggregates"]
        }

    def assert_engine_mismatch(self, result):
        # 엔진 무결성 불일치 시 계산 성공처럼 보이지 않도록 차단 확인
        self.assertEqual(
            result["experiment"]["run_status"], "ENGINE_SHA_MISMATCH"
        )
        self.assertFalse(result["integrity"]["ok"])
        self.assertTrue(
            all(item["ok"] for item in result["integrity"]["cd15_source"])
        )
        self.assertTrue(
            any(not item["ok"] for item in result["integrity"]["engine"])
        )
        self.assertNotIn("adapter", result)

    def test_four_baselines(self):
        results = [
            (amt, run(discount_amount=amt)) for amt in (0, 10000, 20000, 40000)
        ]
        blocked = [
            result["experiment"]["run_status"] == "ENGINE_SHA_MISMATCH"
            for _, result in results
        ]
        if any(blocked):
            self.assertTrue(all(blocked))
            for _, result in results:
                self.assert_engine_mismatch(result)
            self.skipTest(
                "고정 엔진 해시가 일치하지 않아 OPX 계산 기준을 검증하지 못함"
            )
        for amt, want in {
            0: (11, 0),
            10000: (11, 0),
            20000: (9, 2),
            40000: (8, 3),
        }.items():
            result = dict(results)[amt]
            c = self.counts(result)
            self.assertEqual(
                (c.get("GEUMRYONG", 0), c.get("THE_BUFFET", 0)), want, amt
            )

    def test_arbitrary_value_recomputed(self):
        d = run(discount_amount=15000)
        if d["experiment"]["run_status"] == "ENGINE_SHA_MISMATCH":
            self.assert_engine_mismatch(d)
            self.skipTest(
                "고정 엔진 해시가 일치하지 않아 OPX 재계산을 검증하지 못함"
            )
        self.assertTrue(d["adapter"]["engine_called"])
        self.assertEqual(self.counts(d), {"GEUMRYONG": 10, "THE_BUFFET": 1})

    def test_rejects_injection_and_bad_values(self):
        for kw in (
            {"selected_persona_ids": ["N08"]},
            {"offer_overrides": {}},
            {"discount_amount": -1},
            {"discount_amount": 250000},
            {"target_offer": "PH_COUPLE_SET"},
        ):
            self.assertEqual(
                run(**kw)["experiment"]["run_status"], "INVALID_REQUEST", kw
            )

    def test_no_private_strings(self):
        s = json.dumps(run(discount_amount=20000), ensure_ascii=False)
        for bad in (
            "/private/",
            "/Users/",
            "/home/",
            ".local.json",
            "blog.naver",
        ):
            self.assertNotIn(bad, s)


if __name__ == "__main__":
    unittest.main()


def test_missing_private_cohort_is_reported():
    import io
    from contextlib import redirect_stdout

    sys.path.insert(0, str(HERE))
    import opx_run

    output = io.StringIO()
    with redirect_stdout(output):
        assert opx_run.main() == 0
    assert json.loads(output.getvalue())["code"] == "E_OPX_PRIVATE_INPUTS_NOT_INCLUDED"


def test_be01_private_cohort_is_not_executable():
    sys.path.insert(0, str(HERE))
    import be01_bridge

    assert be01_bridge.run_visit({})["code"] == "E_BE01_PRIVATE_INPUTS_NOT_INCLUDED"
