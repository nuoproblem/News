"""Preview the current Feishu output format without collecting new data or sending messages."""

import argparse
from datetime import datetime, timezone
from pathlib import Path
import json

from backend.analysis.claude_client import ClaudeClient
from backend.analysis.translator import translate_full_report
from backend.analysis.value_scorer import daily_synthesis
from backend.config import DATABASE_PATH
from backend.notifications.feishu_sender import _build_message
from backend.outputs.daily_digest import generate_daily_digest
from backend.storage.models import Article, Demand, init_db
from backend.storage.repositories import ApiUsageRepo
from backend.analysis.value_scorer import _fallback_synthesis


PREVIEW_DIR = Path("review_outputs/feishu_preview")


class _PreviewReportRepo:
    def upsert(self, *args, **kwargs):
        return None


def attach_preview_doc_links(synthesis: dict) -> dict:
    stories = synthesis.get("top_stories") or []
    for idx, story in enumerate(stories, 1):
        if not isinstance(story, dict):
            continue
        if not story.get("deep_dive_doc_url"):
            story["deep_dive_doc_url"] = f"https://feishu.cn/docx/preview-story-{idx}"
    return synthesis


def _get_preview_articles(session, limit: int = 8):
    articles = (
        session.query(Article)
        .filter(Article.is_analyzed == True)
        .order_by(Article.collected_at.desc())
        .limit(limit)
        .all()
    )
    return list(reversed(articles))


def _get_preview_demands(session, limit: int = 8):
    return (
        session.query(Demand)
        .order_by(Demand.created_at.desc())
        .limit(limit)
        .all()
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-llm", action="store_true", help="Use local fallback synthesis only, without model calls.")
    args = parser.parse_args()

    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    SessionFactory = init_db(str(DATABASE_PATH))
    session = SessionFactory()
    try:
        articles = _get_preview_articles(session)
        demands = _get_preview_demands(session)
        if not articles:
            raise SystemExit("No analyzed articles available for preview.")

        preview_date = (
            articles[-1].collected_at.astimezone(timezone.utc).strftime("%Y-%m-%d")
            if articles[-1].collected_at
            else datetime.now(timezone.utc).strftime("%Y-%m-%d")
        )
        claude = None if args.skip_llm else ClaudeClient(api_usage_repo=ApiUsageRepo(session))
        synthesis = (
            _fallback_synthesis(articles, demands)
            if args.skip_llm
            else (daily_synthesis(articles, demands, claude, preview_date) or {})
        )
        attach_preview_doc_links(synthesis)

        markdown = generate_daily_digest(
            date_str=preview_date,
            articles=articles,
            demands=demands,
            synthesis=synthesis,
            total_cost=0.0,
            report_repo=_PreviewReportRepo(),
        )
        if not args.skip_llm and claude is not None:
            markdown = translate_full_report(markdown, claude)
        message = _build_message(
            date_str=preview_date,
            synthesis=synthesis,
            markdown=markdown,
            report_path=Path("/preview/not-used.md"),
            total_cost=0.0,
            doc_url="https://feishu.cn/docx/preview-daily",
        )

        PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
        (PREVIEW_DIR / "feishu_message_preview.txt").write_text(message, encoding="utf-8")
        (PREVIEW_DIR / "daily_doc_preview.md").write_text(markdown, encoding="utf-8")
        (PREVIEW_DIR / "synthesis_preview.json").write_text(
            json.dumps(synthesis, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        (PREVIEW_DIR / "preview_mode.txt").write_text(
            "skip_llm\n" if args.skip_llm else "full_llm\n",
            encoding="utf-8",
        )

        print(f"Saved message preview: {PREVIEW_DIR / 'feishu_message_preview.txt'}")
        print(f"Saved daily doc preview: {PREVIEW_DIR / 'daily_doc_preview.md'}")
        print(f"Saved synthesis preview: {PREVIEW_DIR / 'synthesis_preview.json'}")
    finally:
        session.close()


if __name__ == "__main__":
    main()
