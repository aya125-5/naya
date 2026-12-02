"""API tests (need: fastapi, httpx, torch, torchvision, mediapipe — i.e. the full backend install).
Run:  python -m pytest tests/test_api_and_agent.py -v      (first run loads the model: ~30-60 s)
Agent / guard / redaction logic is covered without heavy deps in test_agent_guard_redaction.py.
"""
import io
import json
import os
import sys
import unittest
from pathlib import Path

from PIL import Image

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))
os.environ.setdefault("STREAM_DELAY", "0")
os.environ.pop("ANTHROPIC_API_KEY", None)  # tests use the deterministic local agent

from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402


def sse_text(res):
    """Join the 'delta' events of an SSE response (JSON-decoded, so Arabic is readable)."""
    out = []
    for line in res.text.splitlines():
        if line.startswith("data: ") and line[6:].strip() != "[DONE]":
            out.append(json.loads(line[6:]).get("delta", ""))
    return "".join(out)


def png_bytes(color=(100, 100, 100), size=(200, 200), fmt="PNG"):
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, format=fmt)
    buf.seek(0)
    return buf


class NayaApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        cls.client.__enter__()  # runs the startup event (loads engine + model)

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)

    # ---- recommendation endpoints
    def test_health(self):
        data = self.client.get("/health").json()
        self.assertEqual(data["status"], "ok")
        self.assertTrue(data["engine_ready"])
        self.assertTrue(data["predictor_ready"])

    def test_categories_and_recommendations(self):
        cats = self.client.get("/api/categories").json()
        self.assertEqual(len(cats), 7)
        for cat in cats:
            res = self.client.get("/api/recommendations", params={"category": cat})
            self.assertEqual(res.status_code, 200, cat)
            data = res.json()
            self.assertTrue(all(a["id"].startswith("awareness:") for a in data["awareness_resources"]))
            self.assertTrue(all(c["id"].startswith("case:") for c in data["similar_cases"]))
            self.assertTrue(all(s["id"].startswith("support:") for s in data["support_organizations"]))

    def test_invalid_and_empty_category(self):
        self.assertEqual(self.client.get("/api/recommendations", params={"category": "Nope"}).status_code, 400)
        self.assertEqual(self.client.get("/api/recommendations", params={"category": ""}).status_code, 400)
        self.assertEqual(self.client.get("/api/cases", params={"category": "Nope"}).status_code, 400)

    def test_zero_cases_category(self):
        data = self.client.get("/api/recommendations", params={"category": "Digital Safety & Awareness"}).json()
        self.assertEqual(data["similar_cases"], [])
        self.assertGreater(len(data["awareness_resources"]), 0)

    def test_cases_are_json_safe_and_c001_redacted(self):
        res = self.client.get("/api/cases")
        self.assertEqual(res.status_code, 200)  # NaN in the CSV would make this a 500
        c001 = next(c for c in res.json() if c["Case_ID"] == "C001")
        self.assertNotIn("Passant", json.dumps(c001, ensure_ascii=False))
        self.assertIn("Referred to Trial", c001["Case_Type"])
        self.assertIsNotNone(c001["redaction_notice"])

    def test_support_directory(self):
        support = self.client.get("/api/support").json()
        self.assertEqual(len(support), 10)
        moi = next(s for s in support if s["Support_ID"] == "R001")
        self.assertIn("108", moi["Contact_Info"])
        self.assertEqual(moi["id"], "support:R001")

    def test_awareness_directory(self):
        data = self.client.get("/api/awareness").json()
        self.assertGreater(len(data), 0)
        self.assertTrue(data[0]["id"].startswith("awareness:"))

    # ---- analyze
    def test_analyze_no_face(self):
        res = self.client.post("/api/analyze", files={"file": ("a.png", png_bytes(), "image/png")}, data={"consent": "true"})
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["overall_verdict"], "no_face_detected")
        self.assertIn("verdict_title_ar", body)
        self.assertEqual(res.headers.get("cache-control"), "no-store")

    def test_analyze_requires_explicit_consent(self):
        missing = self.client.post("/api/analyze", files={"file": ("a.png", png_bytes(), "image/png")})
        self.assertEqual(missing.status_code, 422)  # consent has no default any more
        refused = self.client.post("/api/analyze", files={"file": ("a.png", png_bytes(), "image/png")}, data={"consent": "false"})
        self.assertEqual(refused.status_code, 400)

    def test_analyze_rejects_bad_uploads(self):
        post = lambda f, ct: self.client.post("/api/analyze", files={"file": ("x", f, ct)}, data={"consent": "true"}).status_code
        self.assertEqual(post(io.BytesIO(b"hello"), "text/plain"), 415)
        self.assertEqual(post(io.BytesIO(b"\xff\xd8\xff\xe0\x00\x10JFIFgarbage"), "image/jpeg"), 400)
        self.assertEqual(post(png_bytes(fmt="GIF"), "image/png"), 415)           # declared PNG, real GIF
        self.assertEqual(post(io.BytesIO(b"\x00" * (10 * 1024 * 1024 + 10)), "image/png"), 413)

    def test_analyze_is_repeatable_and_leaves_no_temp_files(self):
        import glob, tempfile
        before = set(glob.glob(os.path.join(tempfile.gettempdir(), "naya_analysis_*")))
        r1 = self.client.post("/api/analyze", files={"file": ("a.png", png_bytes((90, 120, 60)), "image/png")}, data={"consent": "true"}).json()
        r2 = self.client.post("/api/analyze", files={"file": ("a.png", png_bytes((90, 120, 60)), "image/png")}, data={"consent": "true"}).json()
        self.assertEqual(r1["overall_verdict"], r2["overall_verdict"])
        self.assertEqual(r1["max_fake_score"], r2["max_fake_score"])
        after = set(glob.glob(os.path.join(tempfile.gettempdir(), "naya_analysis_*")))
        self.assertEqual(before, after)

    # ---- chat
    def test_chat_streams_grounded_answer(self):
        res = self.client.post("/api/agent/chat", json={"messages": [{"role": "user", "content": "أنا بتعرض لابتزاز بصور على واتساب"}]})
        self.assertEqual(res.status_code, 200)
        self.assertIn("text/event-stream", res.headers["content-type"])
        text = sse_text(res)
        self.assertIn("108", text)
        self.assertIn("15115", text)
        self.assertIn("ما تدفعيش", text)

    def test_chat_validates_payload(self):
        self.assertEqual(self.client.post("/api/agent/chat", json={"messages": []}).status_code, 422)
        self.assertEqual(self.client.post("/api/agent/chat", json={"messages": [{"role": "system", "content": "x"}]}).status_code, 422)
        self.assertEqual(self.client.post("/api/agent/chat", json={"messages": [{"role": "user", "content": "a" * 5000}]}).status_code, 422)

    def test_chat_accepts_large_client_detector_payload_safely(self):
        det = {"overall_verdict": "likely_fake", "max_fake_score": 0.9,
               "faces": [{"files_data": {"overlay": "A" * 200000}}]}
        res = self.client.post("/api/agent/chat", json={"messages": [{"role": "user", "content": "الصورة مفبركة"}], "detector_result": det})
        self.assertEqual(res.status_code, 200)
        self.assertIn("108", sse_text(res))


if __name__ == "__main__":
    unittest.main()
