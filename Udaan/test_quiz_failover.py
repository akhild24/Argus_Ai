"""Offline regression tests for Udaan's quiz generation and fallback paths.

Put this beside Udaan/main.py. From the Udaan directory, use your usual
backend environment and run "python test_quiz_failover.py -v".

These are controlled simulations. They test the quiz handler and model routing
with scripted HTTP responses. They do not measure live availability, actual
Gemini output quality, token consumption, or user engagement.
"""
import importlib.util
import json
import os
import sys
import unittest
from pathlib import Path
from types import ModuleType
from unittest.mock import AsyncMock, Mock, patch

import httpx

HERE = Path(__file__).resolve().parent
MODELS = ("primary", "backup-1", "backup-2")
QUIZ = {
    "question": "What is the value of 2 + 3?",
    "options": [
        {"id": "a", "text": "4"},
        {"id": "b", "text": "5"},
        {"id": "c", "text": "6"},
        {"id": "d", "text": "7"},
    ],
    "correct_answer": "b",
    "explanation": "Adding three to two gives five.",
}


def load_quiz_backend():
    """Import local topic and quiz logic without database or auth setup."""
    path = HERE / "main.py"
    if not path.is_file():
        raise FileNotFoundError("Put test_quiz_failover.py in Udaan beside main.py.")
    database = ModuleType("database")
    database.get_user_by_id = AsyncMock(return_value={"profile": {}})
    for name in ("create_user", "get_user_by_email", "update_user_progress"):
        setattr(database, name, AsyncMock(side_effect=AssertionError(name)))
    auth = ModuleType("auth")
    auth.decode_token = Mock(return_value="offline-user")
    auth.oauth2_scheme = lambda: "offline-token"
    for name in ("create_access_token", "hash_password", "verify_password"):
        setattr(auth, name, Mock(side_effect=AssertionError(name)))

    isolated_env = {
        "GEMINI_API_KEY": "offline-placeholder",
        "GEMINI_MODELS": ",".join(MODELS),
        "GEMINI_API_BASE_URL": "https://example.invalid",
        "GEMINI_RECENT_WINDOW": "12",
        "GEMINI_TIMEOUT_SECONDS": "1",
    }
    spec = importlib.util.spec_from_file_location("udaan_quiz_under_test", path)
    module = importlib.util.module_from_spec(spec)
    stubs = {"database": database, "auth": auth, spec.name: module}
    with (
        patch.dict(os.environ, isolated_env),
        patch.dict(sys.modules, stubs),
        patch.object(sys, "path", [str(HERE), *sys.path]),
        patch("dotenv.load_dotenv", return_value=False),
    ):
        spec.loader.exec_module(module)
    return module


class QuizFailover(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.backend = load_quiz_backend()

    async def check_route(self, steps, expected_model):
        backend = self.backend
        backend.recent_ai_outputs.clear()
        calls = []

        def respond(req):
            model = req.url.path.split("/")[-1].split(":")[0]
            calls.append(model)
            if len(calls) > len(steps):
                return httpx.Response(500)
            step = steps[len(calls) - 1]
            if step == "timeout":
                raise httpx.ReadTimeout("Simulated timeout", request=req)
            if step == 429:
                return httpx.Response(429, json={"error": {"code": 429}})
            text = "" if step == "empty" else json.dumps(QUIZ)
            return httpx.Response(200, json={
                "candidates": [{"content": {"parts": [{"text": text}]}}]
            })

        real_client = httpx.AsyncClient

        def offline_client(*args, **kwargs):
            kwargs.update(transport=httpx.MockTransport(respond), trust_env=False)
            return real_client(*args, **kwargs)

        quiz = backend.QuizRequest(topic="Addition", level="beginner", language="English")
        with patch.object(backend.httpx, "AsyncClient", side_effect=offline_client):
            result = await backend.generate_quiz(quiz, token="offline-token")

        self.assertEqual(calls, list(MODELS[:len(steps)]))
        self.assertEqual(len(result.options), 4)
        self.assertIn(result.correct_answer, [option.id for option in result.options])
        if expected_model is None:
            self.assertEqual(result.source, "fallback")
            self.assertNotIn(result.model, MODELS)
            self.assertNotEqual(result.question, QUIZ["question"])
        else:
            self.assertEqual(result.source, "ai")
            self.assertEqual(result.model, expected_model)
            self.assertEqual(result.question, QUIZ["question"])
            self.assertEqual(result.correct_answer, QUIZ["correct_answer"])

    async def test_primary_success_stops_after_one_call(self):
        await self.check_route([200], "primary")

    async def test_first_429_uses_first_backup(self):
        await self.check_route([429, 200], "backup-1")

    async def test_two_429s_use_second_backup(self):
        await self.check_route([429, 429, 200], "backup-2")

    async def test_three_429s_return_labelled_local_template(self):
        await self.check_route([429, 429, 429], None)

    async def test_timeout_uses_first_backup(self):
        await self.check_route(["timeout", 200], "backup-1")

    async def test_blank_generation_uses_first_backup(self):
        await self.check_route(["empty", 200], "backup-1")


if __name__ == "__main__":
    unittest.main()
