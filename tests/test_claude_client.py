import unittest
from unittest.mock import patch

from backend.analysis.claude_client import ClaudeClient


class DummyUsageRepo:
    def __init__(self):
        self.entries = []

    def get_today_cost(self):
        return 0.0

    def log(self, **kwargs):
        self.entries.append(kwargs)


class FakeUsage:
    def __init__(self, prompt_tokens=10, completion_tokens=5):
        self.prompt_tokens = prompt_tokens
        self.completion_tokens = completion_tokens


class FakeMessage:
    def __init__(self, content):
        self.content = content


class FakeChoice:
    def __init__(self, content):
        self.message = FakeMessage(content)


class FakeResponse:
    def __init__(self, content='{"ok": true}'):
        self.choices = [FakeChoice(content)]
        self.usage = FakeUsage()


class FakeCompletions:
    def __init__(self, side_effects):
        self.side_effects = list(side_effects)
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        effect = self.side_effects.pop(0)
        if isinstance(effect, Exception):
            raise effect
        return effect


class FakeClient:
    def __init__(self, side_effects):
        self.chat = type("Chat", (), {"completions": FakeCompletions(side_effects)})()


class ClaudeClientTests(unittest.TestCase):
    def test_phase1_screening_prefers_bulk_model_as_primary(self):
        repo = DummyUsageRepo()
        fake_client = FakeClient([FakeResponse('{"screened": true}')])
        client = ClaudeClient(api_usage_repo=repo, client=fake_client)

        result = client.call("hello", purpose="phase1_screening")

        self.assertEqual({"screened": True}, result["json"])
        self.assertEqual("MiniMax-M2.5", fake_client.chat.completions.calls[0]["model"])

    def test_phase2_deep_analysis_prefers_bulk_model_as_primary(self):
        repo = DummyUsageRepo()
        fake_client = FakeClient([FakeResponse('{"deep": true}')])
        client = ClaudeClient(api_usage_repo=repo, client=fake_client)

        result = client.call("hello", purpose="phase2_deep_analysis")

        self.assertEqual({"deep": True}, result["json"])
        self.assertEqual("MiniMax-M2.5", fake_client.chat.completions.calls[0]["model"])

    def test_retries_timeout_then_succeeds(self):
        repo = DummyUsageRepo()
        fake_client = FakeClient([TimeoutError("slow"), FakeResponse('{"answer": 1}')])
        client = ClaudeClient(api_usage_repo=repo, client=fake_client)

        result = client.call("hello", purpose="phase3_daily_synthesis")

        self.assertEqual(2, len(fake_client.chat.completions.calls))
        self.assertEqual({"answer": 1}, result["json"])
        self.assertEqual(1, len(repo.entries))

    def test_long_task_falls_back_to_fallback_model_after_retry_failures(self):
        repo = DummyUsageRepo()
        fake_client = FakeClient([
            TimeoutError("first"),
            TimeoutError("second"),
            FakeResponse('{"fallback": true}'),
        ])
        client = ClaudeClient(api_usage_repo=repo, client=fake_client)

        result = client.call("hello", purpose="phase4_full_translation")

        self.assertEqual({"fallback": True}, result["json"])
        self.assertEqual("MiniMax-M2.5", fake_client.chat.completions.calls[-1]["model"])

    def test_phase1_screening_retries_on_bulk_model_then_succeeds(self):
        repo = DummyUsageRepo()
        fake_client = FakeClient([
            TimeoutError("first"),
            FakeResponse('{"screened": true}'),
        ])
        client = ClaudeClient(api_usage_repo=repo, client=fake_client)

        result = client.call("hello", purpose="phase1_screening")

        self.assertEqual({"screened": True}, result["json"])
        self.assertEqual(2, len(fake_client.chat.completions.calls))
        self.assertTrue(all(call["model"] == "MiniMax-M2.5" for call in fake_client.chat.completions.calls))

    def test_phase2_deep_analysis_retries_on_bulk_model_then_succeeds(self):
        repo = DummyUsageRepo()
        fake_client = FakeClient([
            TimeoutError("first"),
            FakeResponse('{"deep": true}'),
        ])
        client = ClaudeClient(api_usage_repo=repo, client=fake_client)

        result = client.call("hello", purpose="phase2_deep_analysis")

        self.assertEqual({"deep": True}, result["json"])
        self.assertEqual(2, len(fake_client.chat.completions.calls))
        self.assertTrue(all(call["model"] == "MiniMax-M2.5" for call in fake_client.chat.completions.calls))

    def test_returns_none_after_primary_and_fallback_fail_fast(self):
        repo = DummyUsageRepo()
        fake_client = FakeClient([
            TimeoutError("first"),
            TimeoutError("second"),
            TimeoutError("fallback"),
        ])
        client = ClaudeClient(api_usage_repo=repo, client=fake_client)

        result = client.call("hello", purpose="phase4_full_translation")

        self.assertIsNone(result)
        self.assertEqual(3, len(fake_client.chat.completions.calls))

    @patch("backend.analysis.claude_client.LLM_MODEL", "qwen3.5-plus")
    @patch("backend.analysis.claude_client.LLM_BASE_URL", "https://coding.dashscope.aliyuncs.com/v1")
    @patch("backend.analysis.claude_client.LLM_API_KEY", "sk-api-test")
    def test_defaults_keep_qwen_primary(self):
        client = ClaudeClient(api_usage_repo=DummyUsageRepo(), client=FakeClient([FakeResponse()]))

        self.assertEqual("qwen3.5-plus", client.default_model)
        self.assertEqual("https://coding.dashscope.aliyuncs.com/v1", client.base_url)


if __name__ == "__main__":
    unittest.main()
