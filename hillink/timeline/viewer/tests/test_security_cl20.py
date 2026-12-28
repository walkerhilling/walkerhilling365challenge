"""CL-1024-20 P0-S2 — 공개 · 비공개 API 경계(원문 링크 · /api/lab 입력 · 오류 문장 · 정적 검수 색인 · /api/turn 게시 승인).
서버를 임시 포트로 띄워(기본 · 공개 모드) 실제 HTTP 로 확인한다. python3 -m unittest tests.test_security_cl20 (timeline/viewer 에서)"""
import json, os, re, socket, subprocess, sys, time, unittest, urllib.request, urllib.error
from pathlib import Path
HERE = Path(__file__).resolve().parents[1]
LEAK = re.compile(r"/home/|/Users/|/private/|Traceback|File \"|https?://")


def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


class Server:
    def __init__(self, env):
        self.port = free_port()
        self.p = subprocess.Popen([sys.executable, "app.py", "--port", str(self.port), "--no-browser"], cwd=str(HERE), env={**os.environ, **env},
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{self.port}/", timeout=2); return
            except Exception:
                time.sleep(0.2)

    def call(self, path, body=None):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=None if body is None else json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST" if body is not None else "GET")
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.status, r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode("utf-8", "replace")

    def stop(self):
        self.p.terminate(); self.p.wait(timeout=10)


class SecurityBoundary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        env0 = {k: "" for k in ("HILLINK_REVIEWER_LOCAL", "HILLINK_PUBLISH_OVERRIDE")}
        cls.local = Server({**env0, "HILLINK_DEPLOY": "local"})
        cls.public = Server({**env0, "HILLINK_DEPLOY": "public", "HILLINK_REVIEWER_LOCAL": "1"})

    @classmethod
    def tearDownClass(cls):
        cls.local.stop(); cls.public.stop()

    def test_review_link_never_without_reviewer(self):
        for s in (self.local, self.public):
            st, b = s.call("/api/review", {"blog": "SYNTHETIC_PROFILE_0019C3DB"})
            self.assertNotIn('"link"', b); self.assertFalse(re.search(r"https?://", b))

    def test_strategy_evidence_obeys_customer_and_source_permissions(self):
        st, b = self.public.call('/api/strategy/evidence?customer=SYNTHETIC_PROFILE_0019C3DB&reviewer=1')
        self.assertEqual(st, 403)
        for s in (self.local, self.public):
            st, b = s.call('/api/strategy/evidence?customer=../../private')
            self.assertEqual(st, 403)
            self.assertFalse(LEAK.search(b))
        st, b = self.local.call('/api/strategy/evidence?customer=SYNTHETIC_PROFILE_0019C3DB&reviewer=1')
        self.assertEqual(st, 403)
        self.assertFalse(LEAK.search(b))

    def test_lab_rejects_unregistered_input(self):
        for s in (self.local, self.public):
            for bad in ({"blog": "../../etc", "var": "winefair"}, {"blog": "os.path", "var": "winefair"}, {"blog": "SYNTHETIC_PROFILE_0019C3DB", "var": "__import__"}, ["x"]):
                st, b = s.call("/api/lab", bad)
                self.assertIn(st, (400, 403, 404), bad); self.assertFalse(LEAK.search(b), b)

    def test_public_stay_rejects_event_inputs(self):
        for body in (
            {"op": "visit", "cond": {"event": True}},
            {"op": "visit", "event_mode": "wine"},
            {"op": "visit", "scenario": {"event_card_id": "PRIVATE_EVENT", "enabled": True}},
        ):
            st, b = self.public.call("/api/stay", body)
            self.assertEqual(st, 403, b)
            self.assertIn("E_PUBLIC_EVENT_INPUT", b)

    def test_errors_do_not_leak_internals(self):
        for s in (self.local, self.public):
            for path, body in (("/api/lab", {"blog": "SYNTHETIC_PROFILE_2FDBC469", "var": "winefair"}), ("/api/stay", {"op": "nope", "personas": ["A07"]})):
                st, b = s.call(path, body)
                self.assertGreaterEqual(st, 400); self.assertFalse(LEAK.search(b), b); self.assertNotIn("RuntimeError", b)

    def test_static_review_indexes_hidden(self):
        for s in (self.local, self.public):
            for f in ("persona_publish.json", "persona_library.json", "persona_links.local.json"):
                st, _ = s.call(f"/static/{f}")
                self.assertEqual(st, 404, f)

    def test_turn_only_published(self):
        st, b = self.local.call("/api/turn", {"op": "view", "turn": "dinner", "personas": ["N08"]})
        self.assertEqual(st, 403)
        st, b = self.public.call("/api/turn/meta?turn=dinner")
        self.assertEqual(st, 200)  # 공개본은 개인 프로필 입력 없이 최소 메타데이터만 제공
        self.assertFalse(LEAK.search(b))
        st, b = self.public.call("/api/turn", {"op": "view", "turn": "dinner", "personas": ["A07"]})
        self.assertEqual(st, 403)
        st, b = self.local.call("/api/turn/meta?turn=dinner")
        self.assertEqual(st, 500)
        self.assertFalse(LEAK.search(b))


if __name__ == "__main__":
    unittest.main()
