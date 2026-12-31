import os
import tempfile
import unittest
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient
from app.main import app
from app.advice import infer


class AdviceTest(unittest.TestCase):
    def test_review_and_usage(self):
        with (
            tempfile.TemporaryDirectory() as t,
            patch.dict(
                os.environ,
                GENKA_SQLITE=t + "/test.db",
                GENKA_USER="admin",
                GENKA_PASSWORD="test",
                GENKA_AI_PROVIDER="off",
                GENKA_AI_MODEL="fake",
            ),
            TestClient(app, headers={"X-Genka-Request": "1"}) as c,
        ):
            c.auth = ("admin", "test")
            url = "/api/advice"
            body = {"period": "2026-01"}

            def status():
                return c.get(url, params=body).json()

            self.assertIsNone(status()["provider"])
            self.assertEqual(c.post(url, json=body).status_code, 503)
            os.environ["GENKA_AI_PROVIDER"] = "ollama"
            self.assertEqual(c.post(url, json=body).status_code, 422)
            c.post("/api/demo", params=body).raise_for_status()
            self.assertEqual(c.get("/api/latest-month").json(), body)
            with patch("app.advice.infer", return_value=(120, 45, "講評")) as mock:
                for _ in range(2):
                    self.assertEqual(c.post(url, json=body).json()["text"], "講評")
                mock.assert_called_once()
                self.assertNotIn("D-001", mock.call_args.args[-1])
                self.assertEqual(status()["review"], "講評")
                self.assertEqual(
                    c.post(url, json=dict(body, question=" ")).status_code, 422
                )
                c.post(url, json=dict(body, question="改善点は？")).raise_for_status()
                self.assertEqual(status()["usage"]["incoming"], 240)
                self.assertEqual(status()["usage"]["outgoing"], 90)
                c.put(
                    "/api/companies", json=dict(code="OTHER", name="架空", closing=3)
                ).raise_for_status()
                other = c.get(url, params=dict(body, company="OTHER")).json()
                self.assertIsNone(other["review"])
                self.assertEqual(other["usage"]["incoming"], 0)
                c.put(
                    "/api/expenses/2026-01", json=dict(body, fixed_sga=10, interest=4)
                ).raise_for_status()
                self.assertIsNone(status()["review"])
                mock.side_effect = httpx.TimeoutException("secret")
                self.assertEqual(c.post(url, json=body).status_code, 502)
                self.assertEqual(status()["usage"]["pending"], 0)
                os.environ["GENKA_AI_MONTHLY_TOKENS"] = "350"
                self.assertEqual(c.post(url, json=body).status_code, 429)
                os.environ.update(GENKA_PASSWORD="", GENKA_ALLOW_BLANK_ADMIN="1")
                c.auth = ("admin", "")
                self.assertEqual(c.post(url, json=body).status_code, 403)

    def test_providers(self):
        with (
            patch.dict(os.environ, OPENAI_API_KEY="test"),
            patch("httpx.Client.post") as post,
        ):
            response = post.return_value.raise_for_status.return_value
            response.json.return_value = dict(
                status="completed",
                usage=dict(input_tokens=20, output_tokens=3),
                output=[dict(content=[dict(type="output_text", text="回答")])],
            )
            self.assertEqual(infer("openai", "model", "質問"), (20, 3, "回答"))
            self.assertFalse(post.call_args.kwargs["json"]["store"])
            response.json.return_value = dict(
                done=True, prompt_eval_count=10, eval_count=4, response="要点"
            )
            self.assertEqual(infer("ollama", "model", "質問"), (10, 4, "要点"))
            self.assertNotIn("headers", post.call_args.kwargs)
