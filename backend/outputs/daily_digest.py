"""每日摘要生成"""

import json
import logging
from datetime import datetime, timezone
from typing import Optional

from backend.storage.models import Article, Demand
from backend.storage.repositories import DailyReportRepo

logger = logging.getLogger(__name__)


def generate_daily_digest(
    date_str: str,
    articles: list[Article],
    demands: list[Demand],
    synthesis: Optional[dict],
    total_cost: float,
    report_repo: DailyReportRepo,
) -> str:
    """生成每日 Markdown 报告并存库，返回 Markdown 内容"""

    md = _build_markdown(date_str, articles, demands, synthesis, total_cost)

    # 存库
    report_repo.upsert(
        date_str,
        top_stories=json.dumps(_safe_list(synthesis, "top_stories", "supporting_stories", "top_5_stories")),
        trends=json.dumps(_safe_list(synthesis, "emerging_trends")),
        top_demands=json.dumps([]),
        full_markdown=md,
        article_count=len(articles),
        analyzed_count=len([a for a in articles if a.is_analyzed]),
        total_cost=total_cost,
    )

    return md


def _build_markdown(
    date_str: str,
    articles: list[Article],
    demands: list[Demand],
    synthesis: Optional[dict],
    total_cost: float,
) -> str:
    lines = [f"# AI 资讯高质量简报 - {date_str}\n"]
    analyzed = [a for a in articles if a.is_analyzed]

    if synthesis and synthesis.get("executive_summary"):
        lines.append("## 今日摘要\n")
        lines.append(synthesis["executive_summary"] + "\n")

    top_stories = _safe_list(synthesis, "top_stories", "supporting_stories", "top_5_stories")
    if top_stories:
        lines.append("## 头条故事\n")
        for story in top_stories[:8]:
            title = story.get("title", "N/A")
            lines.append(f"### {title}")
            source = story.get("source")
            if source:
                lines.append(f"- 来源: {source}")
            if story.get("why_important"):
                lines.append(f"- 为什么重要: {story['why_important']}")
            if story.get("summary"):
                lines.append(f"- 中文概览: {story['summary']}")
            if story.get("url"):
                lines.append(f"- 原文链接: {story['url']}")
            if story.get("deep_dive_doc_url"):
                lines.append(f"- 中文详解: {story['deep_dive_doc_url']}")
            lines.append("")

    trends = _safe_list(synthesis, "emerging_trends")
    if trends:
        lines.append("## 趋势观察\n")
        for trend in trends[:3]:
            lines.append(f"### {trend.get('trend', '')}")
            if trend.get("evidence"):
                lines.append(f"- 证据: {trend['evidence']}")
            if trend.get("implication"):
                lines.append(f"- 含义: {trend['implication']}")
        lines.append("")

    if analyzed:
        lines.append("## 信息来源\n")
        for a in analyzed[:5]:
            lines.append(f"- [{a.source}] [{a.title}]({a.url})")
        lines.append("")

    lines.append(f"\n---\n*生成时间 {datetime.now(timezone.utc).isoformat()}*\n")

    return "\n".join(lines)


def _safe_list(synthesis: Optional[dict], *keys: str) -> list:
    if not synthesis:
        return []
    for key in keys:
        value = synthesis.get(key)
        if isinstance(value, list):
            return value
    return []


def _format_opportunity(opportunity: dict) -> list[str]:
    if not isinstance(opportunity, dict):
        return []

    priority = opportunity.get("priority", "")
    title = opportunity.get("opportunity") or opportunity.get("title") or "N/A"
    why_now = opportunity.get("why_now") or opportunity.get("why_important") or ""
    next_action = opportunity.get("next_action") or ""
    evidence = opportunity.get("evidence") or ""
    evidence_urls = opportunity.get("evidence_urls") or []
    if isinstance(evidence_urls, str):
        evidence_urls = [evidence_urls]
    evidence_urls = [url for url in evidence_urls if url]

    heading = f"### {priority}. {title}" if priority not in ("", None) else f"### {title}"
    lines = [heading, ""]
    if why_now:
        lines.append(f"- Why now: {why_now}")
    if next_action:
        lines.append(f"- Next action: {next_action}")
    audience = opportunity.get("target_audience", "")
    if audience:
        lines.append(f"- Audience: {audience}")
    if evidence:
        lines.append(f"- Evidence: {evidence}")
    if evidence_urls:
        for url in evidence_urls[:3]:
            lines.append(f"- Evidence URL: {url}")
    lines.append("")
    return lines
