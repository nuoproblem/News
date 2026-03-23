"""阶段3：每日综合分析"""

import logging
from datetime import datetime, timezone
from typing import Optional

from backend.storage.models import Article, Demand
from backend.processing.signal_ranker import score_article_signal
from .claude_client import ClaudeClient
from .prompts import PHASE3_DAILY_SYNTHESIS_PROMPT

logger = logging.getLogger(__name__)


def daily_synthesis(
    articles: list[Article],
    demands: list[Demand],
    claude: ClaudeClient,
    date_str: str,
) -> Optional[dict]:
    """阶段 3：每日综合分析"""
    if not articles:
        logger.warning("没有已分析的文章，跳过每日综合")
        return None

    articles_summary = _build_articles_summary(articles)
    prompt = PHASE3_DAILY_SYNTHESIS_PROMPT.format(
        date=date_str,
        articles_summary=articles_summary or "No articles analyzed today.",
    )

    result = claude.call(prompt, max_tokens=3072, purpose="phase3_daily_synthesis")

    if not result or not result.get("json"):
        return _fallback_synthesis(articles, demands)

    payload = result["json"]
    if isinstance(payload, dict):
        return _normalize_synthesis(payload, articles, demands)
    if isinstance(payload, list):
        return _fallback_synthesis(articles, demands)
    return _fallback_synthesis(articles, demands)


def _build_articles_summary(articles: list[Article]) -> str:
    lines = []
    for article in _rank_articles(articles)[:12]:
        signal = score_article_signal(article)
        phase1 = [an for an in article.analyses if an.phase == 1]
        phase2 = [an for an in article.analyses if an.phase == 2]
        summary = ""
        if phase2 and phase2[0].summary:
            summary = phase2[0].summary
        elif phase1 and phase1[0].summary:
            summary = phase1[0].summary

        lines.append(
            f"- [{article.source}] {article.title}\n"
            f"  relevance: {article.relevance_score}\n"
            f"  freshness: {signal['freshness']}\n"
            f"  usefulness: {signal['usefulness']}\n"
            f"  summary: {summary}\n"
            f"  url: {article.url}"
        )
    return "\n".join(lines)


def _build_demands_summary(demands: list[Demand]) -> str:
    lines = []
    for demand in _rank_demands(demands)[:10]:
        lines.append(
            f"- {demand.description}\n"
            f"  audience: {demand.audience}\n"
            f"  value: {demand.commercial_value}\n"
            f"  solvability: {demand.solvability}\n"
            f"  reasoning: {demand.reasoning or ''}"
        )
    return "\n".join(lines)


def _rank_articles(articles: list[Article]) -> list[Article]:
    return sorted(
        articles,
        key=lambda article: (
            score_article_signal(article)["final"],
            article.relevance_score or 0,
            _published_timestamp(article.published_at),
            article.score or 0,
        ),
        reverse=True,
    )


def _rank_demands(demands: list[Demand]) -> list[Demand]:
    return sorted(
        demands,
        key=lambda demand: (
            (demand.commercial_value or 0) + (demand.solvability or 0),
            demand.commercial_value or 0,
        ),
        reverse=True,
    )


def _published_timestamp(value) -> int:
    if not value:
        return 0
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return int(value.astimezone(timezone.utc).timestamp())


def _article_summary(article: Article) -> str:
    phase2 = [an for an in article.analyses if an.phase == 2]
    if phase2 and phase2[0].summary:
        return phase2[0].summary
    phase1 = [an for an in article.analyses if an.phase == 1]
    if phase1 and phase1[0].summary:
        return phase1[0].summary
    if article.content:
        return article.content[:180]
    return ""


def _normalize_synthesis(payload: dict, articles: list[Article], demands: list[Demand]) -> dict:
    top_stories = payload.get("top_stories") or payload.get("supporting_stories") or payload.get("top_5_stories") or []
    emerging_trends = payload.get("emerging_trends") or []

    normalized_top_stories = []
    for item in top_stories:
        if not isinstance(item, dict):
            continue
        normalized_top_stories.append(_normalize_story(item, articles))

    executive_summary = payload.get("executive_summary") or payload.get("summary") or ""
    if not executive_summary:
        executive_summary = _fallback_executive_summary(articles, demands)

    normalized = {
        "executive_summary": executive_summary,
        "top_stories": normalized_top_stories,
        "supporting_stories": normalized_top_stories,
        "emerging_trends": emerging_trends,
        "top_opportunities": [],
        "today_actions": [],
    }
    normalized["top_5_stories"] = normalized_top_stories
    normalized["best_opportunities"] = []
    return normalized


def _fallback_synthesis(articles: list[Article], demands: list[Demand]) -> dict:
    ranked_articles = _rank_articles(articles)

    return {
        "executive_summary": _fallback_executive_summary(articles, demands),
        "supporting_stories": [
            _story_from_article(article)
            for article in ranked_articles[:3]
        ],
        "top_stories": [
            _story_from_article(article)
            for article in ranked_articles[:5]
        ],
        "emerging_trends": [],
        "today_actions": [],
        "top_5_stories": [
            _story_from_article(article)
            for article in ranked_articles[:3]
        ],
        "top_opportunities": [],
        "best_opportunities": [],
    }


def _normalize_opportunity(item: dict, priority: int) -> dict:
    if not isinstance(item, dict):
        return {}

    evidence_urls = item.get("evidence_urls") or []
    if isinstance(evidence_urls, str):
        evidence_urls = [evidence_urls]
    evidence_urls = [url for url in evidence_urls if url]

    return {
        "priority": item.get("priority", priority),
        "opportunity": item.get("opportunity") or item.get("title", ""),
        "why_now": item.get("why_now", ""),
        "next_action": item.get("next_action", ""),
        "evidence_urls": evidence_urls,
        "evidence": item.get("evidence", ""),
        "target_audience": item.get("target_audience", ""),
        "commercial_value": item.get("commercial_value", 0),
        "confidence": item.get("confidence", 0),
    }


def _normalize_story(item: dict, articles: list[Article]) -> dict:
    article = _find_matching_article(item, articles)
    article_summary = _article_summary(article) if article else ""
    key_takeaway = item.get("key_takeaway") or item.get("summary") or article_summary
    return {
        "title": item.get("title") or (article.title if article else ""),
        "source": item.get("source") or (article.source if article else ""),
        "key_takeaway": key_takeaway,
        "why_important": item.get("why_important") or item.get("why_now") or article_summary,
        "summary": item.get("summary") or article_summary,
        "url": item.get("url") or (article.url if article else ""),
        "deep_dive_doc_url": item.get("deep_dive_doc_url", ""),
        "article_excerpt": (article.content or "")[:2000] if article and article.content else "",
    }


def _story_from_article(article: Article) -> dict:
    summary = _article_summary(article)
    return {
        "title": article.title,
        "source": article.source,
        "key_takeaway": summary,
        "why_important": summary or "这条信息值得关注。",
        "summary": summary,
        "url": article.url,
        "deep_dive_doc_url": "",
        "article_excerpt": (article.content or "")[:2000] if article.content else "",
    }


def _find_matching_article(item: dict, articles: list[Article]) -> Optional[Article]:
    url = (item.get("url") or "").strip()
    title = (item.get("title") or "").strip()
    for article in articles:
        if url and article.url == url:
            return article
    for article in articles:
        if title and article.title == title:
            return article
    return None


def _derive_actions_from_opportunities(opportunities: list[dict]) -> list[str]:
    actions = []
    for opp in opportunities[:3]:
        action = opp.get("next_action") or opp.get("opportunity", "")
        if action:
            actions.append(action)
    return actions


def _fallback_executive_summary(articles: list[Article], demands: list[Demand]) -> str:
    top_sources = []
    for article in _rank_articles(articles)[:3]:
        top_sources.append(article.source)
    sources_text = "、".join(dict.fromkeys(top_sources)) if top_sources else "现有信息源"
    return (
        f"今天最值得关注的 AI 资讯主要来自 {sources_text}。"
        "以下内容聚焦高质量头条与趋势观察，帮助你快速掌握真正重要的变化。"
    )


def _difficulty_from_score(commercial_value: float, confidence: float) -> str:
    score = (commercial_value or 0) + (confidence or 0)
    if score >= 16:
        return "high"
    if score >= 10:
        return "medium"
    return "low"
