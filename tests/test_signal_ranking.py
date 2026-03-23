import unittest
from datetime import datetime, timedelta, timezone

from backend.collectors.base import RawArticle
from backend.collectors.github_issue_collector import GitHubIssueCollector
from backend.analysis import prompts
from backend.processing.signal_ranker import rank_raw_articles, score_raw_article_signal


class SignalRankingTests(unittest.TestCase):
    def test_discussion_item_beats_hardware_item(self):
        now = datetime.now(timezone.utc)
        discussion = RawArticle(
            title="Users complain about AI coding tool privacy defaults",
            url="https://github.com/org/repo/issues/1",
            source="github_issues",
            content="Multiple users say prompts are sent externally by default. Top comments discuss workarounds, privacy concerns, and founder-friendly alternatives.",
            score=40,
            comment_count=24,
            published_at=now - timedelta(hours=6),
            metadata={"source_type": "discussion", "domain": "github.com"},
        )
        hardware = RawArticle(
            title="New AI server rack with extreme VRAM capacity",
            url="https://news.example.com/hardware",
            source="rss",
            content="A news report summarizing hardware specs, throughput, and benchmark claims for enterprise inference clusters.",
            score=80,
            comment_count=0,
            published_at=now - timedelta(hours=2),
            metadata={"source_type": "news", "domain": "news.example.com"},
        )

        ranked = rank_raw_articles([hardware, discussion])
        self.assertEqual("github_issues", ranked[0].source)

    def test_news_domain_is_downranked_vs_personal_discussion(self):
        now = datetime.now(timezone.utc)
        news = RawArticle(
            title="AI company launch covered by media",
            url="https://techcrunch.com/example",
            source="rss",
            content="A news article summarizing the launch.",
            score=70,
            comment_count=0,
            published_at=now - timedelta(hours=3),
            metadata={"source_type": "news", "domain": "techcrunch.com"},
        )
        discussion = RawArticle(
            title="HN thread on why the launch will not help solo builders",
            url="https://news.ycombinator.com/item?id=1",
            source="hackernews",
            content="Story: launch link\\nTop comments:\\n- founders discuss why pricing and workflow are still broken\\n- users share what they actually need",
            score=35,
            comment_count=18,
            published_at=now - timedelta(hours=5),
            metadata={"source_type": "discussion", "domain": "news.ycombinator.com"},
        )

        news_score = score_raw_article_signal(news)
        discussion_score = score_raw_article_signal(discussion)
        self.assertGreater(discussion_score["usefulness"], news_score["usefulness"])
        self.assertGreater(discussion_score["final"], news_score["final"])

    def test_weakly_ai_related_discussion_loses_to_ai_builder_discussion(self):
        now = datetime.now(timezone.utc)
        weak_discussion = RawArticle(
            title="Peter Thiel discussion where one comment mentions AI",
            url="https://news.ycombinator.com/item?id=2",
            source="hackernews",
            content="Top comments:\n- people debate ideology and personality\n- one comment wonders if talking to AI changed him",
            score=45,
            comment_count=22,
            published_at=now - timedelta(hours=4),
            metadata={"source_type": "discussion", "domain": "news.ycombinator.com"},
        )
        ai_builder_discussion = RawArticle(
            title="Users complain AI coding tools still break local-first workflows",
            url="https://github.com/org/repo/issues/2",
            source="github_issues",
            content="Issue: small teams need local inference, privacy-safe defaults, and better debugging.\nTop comments:\n- current AI coding workflows fail on customer data privacy\n- founders share workarounds and missing features",
            score=28,
            comment_count=9,
            published_at=now - timedelta(hours=8),
            metadata={"source_type": "discussion", "domain": "github.com"},
        )

        weak_score = score_raw_article_signal(weak_discussion)
        strong_score = score_raw_article_signal(ai_builder_discussion)
        self.assertGreater(strong_score["usefulness"], weak_score["usefulness"])
        self.assertGreater(strong_score["final"], weak_score["final"])

    def test_github_issue_collector_merges_body_and_comments(self):
        collector = GitHubIssueCollector()
        issue = {
            "id": 1,
            "html_url": "https://github.com/org/repo/issues/1",
            "title": "Need local-first AI workflow",
            "body": "As a solo founder I need local inference and privacy-safe defaults.",
            "user": {"login": "alice"},
            "comments": 12,
            "updated_at": "2026-03-22T10:00:00Z",
            "repository_url": "https://api.github.com/repos/org/repo",
            "repository_url_resolved": "org/repo",
        }
        comments = [
            {"body": "Same issue here. We cannot send customer data to third-party APIs."},
            {"body": "Current tools make local setup too hard for small teams."},
        ]

        article = collector._build_article_from_issue(issue, comments, "llm user feedback")
        self.assertEqual("github_issues", article.source)
        self.assertIn("Issue:", article.content)
        self.assertIn("Top comments:", article.content)
        self.assertIn("Current tools make local setup too hard", article.content)
        self.assertEqual(12, article.comment_count)

    def test_github_issue_collector_skips_non_ai_issue(self):
        collector = GitHubIssueCollector()
        issue = {
            "id": 2,
            "html_url": "https://github.com/org/repo/issues/2",
            "title": "Receipt export crashes on iOS",
            "body": "CSV export fails when there are more than 100 receipts attached to a trip.",
            "user": {"login": "bob"},
            "comments": 9,
            "updated_at": "2026-03-22T11:00:00Z",
            "repository_url": "https://api.github.com/repos/org/repo",
            "repository_url_resolved": "org/repo",
        }
        comments = [
            {"body": "Same problem here after the last iPhone update."},
            {"body": "The workaround is exporting one month at a time."},
        ]

        article = collector._build_article_from_issue(issue, comments, "llm user feedback")
        self.assertIsNone(article)

    def test_phase3_prompt_prefers_discussion_over_hardware_news(self):
        prompt = prompts.PHASE3_DAILY_SYNTHESIS_PROMPT
        self.assertIn("freshness", prompt.lower())
        self.assertIn("usefulness", prompt.lower())
        self.assertIn("discussion", prompt.lower())
        self.assertIn("hardware-heavy", prompt.lower())


if __name__ == "__main__":
    unittest.main()
