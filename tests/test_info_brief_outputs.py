import unittest
from subprocess import CompletedProcess
from pathlib import Path
from unittest.mock import patch

from backend.notifications.feishu_sender import _build_message as build_feishu_message
from backend.notifications.feishu_sender import prepare_story_deep_dive_docs
from backend.notifications.feishu_sender import send_daily_report_feishu
from backend.notifications.email_sender import build_daily_report_email_preview
from backend.outputs.daily_digest import _build_markdown
from backend.scripts.preview_feishu_output import attach_preview_doc_links
from backend.analysis import prompts


class DummyArticle:
    def __init__(self, title, url, source="hn", relevance_score=9, is_analyzed=True):
        self.title = title
        self.url = url
        self.source = source
        self.relevance_score = relevance_score
        self.is_analyzed = is_analyzed
        self.content = "Long source content."
        self.analyses = []


class DummyAnalysis:
    def __init__(self, phase, summary):
        self.phase = phase
        self.summary = summary


class DummyDemand:
    def __init__(self, description, audience="builders", commercial_value=6, solvability=6):
        self.description = description
        self.audience = audience
        self.commercial_value = commercial_value
        self.solvability = solvability


class InfoBriefOutputTests(unittest.TestCase):
    def setUp(self):
        self.report_path = Path("/tmp/review/report.md")
        self.synthesis = {
            "executive_summary": "这是一段真正的中文摘要，聚焦今天最重要的 AI 资讯。",
            "top_stories": [
                {
                    "title": "Open source model update",
                    "key_takeaway": "核心提炼：开源模型能力继续提升，但真正有价值的是部署门槛开始下降。",
                    "why_important": "这条新闻说明开源模型能力继续提升。",
                    "url": "https://example.com/story",
                    "deep_dive_doc_url": "https://feishu.cn/docx/story-1",
                }
            ],
            "emerging_trends": [
                {
                    "trend": "开源推理成本下降",
                    "evidence": "多篇文章都在讨论更高效的部署。",
                    "implication": "更多团队会尝试私有化部署。",
                }
            ],
        }
        self.articles = [DummyArticle("Open source model update", "https://example.com/story")]
        self.articles[0].analyses = [DummyAnalysis(2, "这是一篇中文详细分析。")]
        self.demands = [DummyDemand("Need easier AI deployment")]

    def test_feishu_message_excludes_cost_and_local_paths(self):
        message = build_feishu_message(
            date_str="2026-03-22",
            synthesis=self.synthesis,
            markdown="# report",
            report_path=self.report_path,
            total_cost=12.34,
            doc_url="https://feishu.cn/docx/daily",
        )

        self.assertIn("中文摘要:", message)
        self.assertNotIn("成本", message)
        self.assertNotIn("Cost", message)
        self.assertNotIn(str(self.report_path), message)
        self.assertIn("原文", message)
        self.assertIn("详解", message)

    def test_feishu_message_includes_story_core_takeaway(self):
        message = build_feishu_message(
            date_str="2026-03-22",
            synthesis=self.synthesis,
            markdown="# report",
            report_path=self.report_path,
            total_cost=0.0,
            doc_url="https://feishu.cn/docx/daily",
        )

        self.assertIn("核心提炼", message)
        self.assertIn("部署门槛开始下降", message)

    def test_daily_markdown_omits_demand_and_decision_sections(self):
        markdown = _build_markdown(
            date_str="2026-03-22",
            articles=self.articles,
            demands=self.demands,
            synthesis=self.synthesis,
            total_cost=9.99,
        )

        self.assertNotIn("Demand Signals", markdown)
        self.assertNotIn("AI Decision Ideas", markdown)
        self.assertNotIn("Suggested Next Actions", markdown)
        self.assertNotIn("Cost:", markdown)
        self.assertNotIn("Collected:", markdown)

    def test_top_story_renders_original_and_feishu_doc_links(self):
        markdown = _build_markdown(
            date_str="2026-03-22",
            articles=self.articles,
            demands=[],
            synthesis=self.synthesis,
            total_cost=0.0,
        )

        self.assertIn("原文链接", markdown)
        self.assertIn("中文详解", markdown)
        self.assertIn("https://example.com/story", markdown)
        self.assertIn("https://feishu.cn/docx/story-1", markdown)

    def test_email_preview_excludes_cost_and_decision_sections(self):
        preview = build_daily_report_email_preview(
            date_str="2026-03-22",
            synthesis=self.synthesis,
            markdown="# report",
            report_path=self.report_path,
            total_cost=5.67,
            recipients=["preview@example.com"],
        )
        body = preview["body"]
        self.assertNotIn("Cost:", body)
        self.assertNotIn("AI Decision Ideas", body)
        self.assertNotIn(str(self.report_path), body)

    def test_translation_prompt_demands_fluent_chinese_rewrite(self):
        prompt = prompts.PHASE4_FULL_TRANSLATION_PROMPT
        self.assertIn("fluent Simplified Chinese", prompt)
        self.assertIn("not a literal translation", prompt)
        self.assertIn("technology editor", prompt)

    def test_preview_doc_links_fill_missing_story_links(self):
        synthesis = {
            "top_stories": [
                {"title": "Story A", "url": "https://example.com/a"},
                {"title": "Story B", "url": "https://example.com/b", "deep_dive_doc_url": "https://feishu.cn/docx/existing"},
            ]
        }
        attach_preview_doc_links(synthesis)
        self.assertEqual("https://feishu.cn/docx/preview-story-1", synthesis["top_stories"][0]["deep_dive_doc_url"])
        self.assertEqual("https://feishu.cn/docx/existing", synthesis["top_stories"][1]["deep_dive_doc_url"])

    @patch("backend.notifications.feishu_sender._resolve_target", return_value="user:test")
    @patch("backend.notifications.feishu_sender._publish_markdown_doc_via_openclaw", return_value=None)
    @patch("backend.notifications.feishu_sender.generate_story_deep_dive_markdown", return_value="# deep dive")
    def test_story_doc_publish_failure_keeps_original_link(self, _mock_markdown, _mock_publish, _mock_target):
        synthesis = {
            "executive_summary": self.synthesis["executive_summary"],
            "top_stories": [
                {
                    "title": "Open source model update",
                    "why_important": "这条新闻说明开源模型能力继续提升。",
                    "url": "https://example.com/story",
                }
            ],
            "emerging_trends": [],
        }
        result = prepare_story_deep_dive_docs(
            date_str="2026-03-22",
            synthesis=synthesis,
            articles=self.articles,
            claude=object(),
            dry_run=False,
        )
        story = synthesis["top_stories"][0]

        self.assertEqual({"story_docs": []}, result)
        self.assertEqual("https://example.com/story", story["url"])
        self.assertEqual("", story.get("deep_dive_doc_url", ""))

    @patch("backend.notifications.feishu_sender._publish_report_doc_via_openclaw", return_value=None)
    @patch("backend.notifications.feishu_sender._resolve_target", return_value="user:test")
    @patch("backend.notifications.feishu_sender.subprocess.run")
    def test_feishu_send_falls_back_to_agent_chat_when_direct_send_needs_app_credentials(
        self,
        mock_run,
        _mock_target,
        _mock_publish_doc,
    ):
        mock_run.side_effect = [
            CompletedProcess(
                args=[],
                returncode=1,
                stdout="",
                stderr="Error: LarkClient[default]: appId and appSecret are required",
            ),
            CompletedProcess(
                args=[],
                returncode=0,
                stdout='{"status":"ok","result":{"payloads":[{"text":"AI 资讯简报 2026-03-23"}]}}',
                stderr="",
            ),
        ]

        ok = send_daily_report_feishu(
            date_str="2026-03-23",
            synthesis=self.synthesis,
            markdown="# report",
            report_path=self.report_path,
            total_cost=0.0,
            dry_run=False,
        )

        self.assertTrue(ok)
        self.assertEqual(2, mock_run.call_count)
        second_command = mock_run.call_args_list[1].args[0]
        self.assertEqual("openclaw", second_command[0])
        self.assertEqual("agent", second_command[1])
        self.assertIn("--deliver", second_command)
        self.assertIn("--reply-channel", second_command)
        self.assertIn("feishu", second_command)
        self.assertIn("--reply-to", second_command)
        self.assertIn("user:test", second_command)


if __name__ == "__main__":
    unittest.main()
