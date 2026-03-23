"""Discussion-first signal scoring."""

import json
import re
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse

from backend.config import AI_KEYWORDS
from backend.collectors.base import RawArticle

CENTRAL_NEWS_DOMAINS = {
    "techcrunch.com",
    "www.techcrunch.com",
    "theverge.com",
    "www.theverge.com",
    "venturebeat.com",
    "www.venturebeat.com",
    "technologyreview.com",
    "www.technologyreview.com",
}
HARDWARE_KEYWORDS = {
    "gpu", "vram", "server rack", "server", "hardware", "cluster", "chip", "chips",
    "h100", "h200", "gb200", "nvlink", "memory bandwidth", "inference cluster",
}
USEFUL_DISCUSSION_PATTERNS = {
    "complain", "need", "wish", "problem", "pain", "friction", "workaround", "privacy",
    "default", "local", "small team", "solo", "founder", "cannot", "can't",
}


def score_raw_article_signal(article: RawArticle) -> dict[str, float]:
    text = f"{article.title} {article.content}".lower()
    meta = article.metadata or {}
    freshness = _freshness_score(article.published_at, article.comment_count, meta)
    usefulness = _usefulness_score(text, meta)
    final = round((freshness * 0.45) + (usefulness * 0.55), 2)
    return {"freshness": freshness, "usefulness": usefulness, "final": final}


def rank_raw_articles(articles: list[RawArticle]) -> list[RawArticle]:
    return sorted(
        articles,
        key=lambda article: (
            score_raw_article_signal(article)["final"],
            article.comment_count or 0,
            article.score or 0,
        ),
        reverse=True,
    )


def score_article_signal(article: Any) -> dict[str, float]:
    meta = _article_metadata(article)
    text = f"{getattr(article, 'title', '')} {getattr(article, 'content', '')}".lower()
    freshness = _freshness_score(getattr(article, "published_at", None), getattr(article, "comment_count", 0), meta)
    usefulness = _usefulness_score(text, meta)
    final = round((freshness * 0.45) + (usefulness * 0.55), 2)
    return {"freshness": freshness, "usefulness": usefulness, "final": final}


def _freshness_score(published_at, comment_count: int, meta: dict[str, Any]) -> float:
    now = datetime.now(timezone.utc)
    age_hours = 168.0
    if published_at:
        if published_at.tzinfo is None:
            published_at = published_at.replace(tzinfo=timezone.utc)
        age_hours = max((now - published_at.astimezone(timezone.utc)).total_seconds() / 3600.0, 0.0)
    recency = max(0.0, 100.0 - min(age_hours, 168.0) * 0.5)
    discussion_bonus = min(float(comment_count or 0) * 1.2, 25.0)
    source_bonus = 10.0 if str(meta.get("source_type", "")).lower() == "discussion" else 0.0
    return round(min(recency + discussion_bonus + source_bonus, 100.0), 2)


def _usefulness_score(text: str, meta: dict[str, Any]) -> float:
    domain = str(meta.get("domain", "")).lower()
    source_type = str(meta.get("source_type", "")).lower()
    discussion_hits = sum(1 for kw in USEFUL_DISCUSSION_PATTERNS if kw in text)
    hardware_hits = sum(1 for kw in HARDWARE_KEYWORDS if kw in text)
    ai_relevance = _ai_relevance_score(text)
    score = 35.0 + min(discussion_hits * 8.0, 40.0)
    if source_type == "discussion":
        score += 20.0
    score += ai_relevance
    if domain in CENTRAL_NEWS_DOMAINS or source_type == "news":
        score -= 18.0
    if hardware_hits >= 2:
        score -= 22.0
    elif hardware_hits == 1:
        score -= 10.0
    if ai_relevance <= -10.0 and source_type == "discussion":
        score -= 18.0
    if "solo" in text or "founder" in text or "small team" in text:
        score += 12.0
    return round(max(0.0, min(score, 100.0)), 2)


def _article_metadata(article: Any) -> dict[str, Any]:
    raw = getattr(article, "metadata_json", None)
    data = {}
    if raw:
        try:
            data = json.loads(raw)
        except Exception:
            data = {}
    domain = str(data.get("domain") or data.get("feed_domain") or urlparse(getattr(article, "url", "")).netloc).lower()
    data["domain"] = domain
    data["source_type"] = data.get("source_type") or _default_source_type(getattr(article, "source", ""), domain)
    return data


def _default_source_type(source: str, domain: str) -> str:
    if source in {"hackernews", "github_issues", "reddit"}:
        return "discussion"
    if source == "rss" or domain in CENTRAL_NEWS_DOMAINS:
        return "news"
    if source == "github":
        return "repository"
    return "other"


def _ai_relevance_score(text: str) -> float:
    if not text:
        return -15.0

    haystack = text.lower()
    keyword_hits = sum(1 for keyword in AI_KEYWORDS if _contains_keyword(haystack, keyword))
    compact_hits = len(re.findall(r"\b(ai|llm|rag|agent|agentic|model|inference|prompt|embedding|copilot)\b", haystack))
    total_hits = keyword_hits + compact_hits
    if total_hits >= 3:
        return 14.0
    if total_hits >= 1:
        return 6.0
    return -15.0


def _contains_keyword(text: str, keyword: str) -> bool:
    term = keyword.lower().strip()
    if not term:
        return False
    if re.fullmatch(r"[a-z0-9.+#-]+", term):
        return bool(re.search(rf"(?<![a-z0-9]){re.escape(term)}(?![a-z0-9])", text))
    return term in text
