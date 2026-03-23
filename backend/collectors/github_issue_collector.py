"""GitHub issue discussion collector."""

import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import httpx

from backend.config import (
    GITHUB_ISSUE_COMMENTS_LIMIT,
    GITHUB_ISSUE_PER_PAGE,
    GITHUB_ISSUE_SEARCH_QUERIES,
    GITHUB_LOOKBACK_DAYS,
    GITHUB_MAX_QUERIES_WITHOUT_TOKEN,
    GITHUB_MAX_QUERIES_WITH_TOKEN,
    GITHUB_TOKEN,
    GITHUB_USER_AGENT,
    AI_KEYWORDS,
)
from .base import BaseCollector, RawArticle

logger = logging.getLogger(__name__)

GITHUB_ISSUES_API = "https://api.github.com/search/issues"
GITHUB_API_VERSION = "2022-11-28"


class GitHubIssueCollector(BaseCollector):
    name = "github_issues"

    async def collect(self) -> list[RawArticle]:
        queries = self._effective_queries()
        if not queries:
            return []

        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": GITHUB_USER_AGENT,
            "X-GitHub-Api-Version": GITHUB_API_VERSION,
        }
        if GITHUB_TOKEN:
            headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"

        cutoff_date = (datetime.now(timezone.utc) - timedelta(days=GITHUB_LOOKBACK_DAYS)).date().isoformat()
        articles: list[RawArticle] = []

        async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
            for query in queries:
                search_query = f"{query} is:issue comments:>=3 updated:>{cutoff_date}"
                try:
                    payload = await self._search_issues(client, headers, search_query)
                    items = payload.get("items", []) if isinstance(payload, dict) else []
                    for item in items:
                        comments = await self._fetch_comments(client, headers, item)
                        article = self._build_article_from_issue(item, comments, query)
                        if article:
                            articles.append(article)
                except Exception as exc:
                    logger.warning("GitHub issues 采集失败: query=%s err=%s", query, exc)

        filtered = self.filter_by_keywords(articles, [])
        self.log_result(len(articles), len(filtered) if filtered else len(articles))
        return filtered or articles

    def _effective_queries(self) -> list[str]:
        limit = GITHUB_MAX_QUERIES_WITH_TOKEN if GITHUB_TOKEN else GITHUB_MAX_QUERIES_WITHOUT_TOKEN
        return GITHUB_ISSUE_SEARCH_QUERIES[:limit]

    async def _search_issues(self, client: httpx.AsyncClient, headers: dict[str, str], query: str) -> dict[str, Any]:
        resp = await client.get(
            GITHUB_ISSUES_API,
            params={"q": query, "sort": "updated", "order": "desc", "per_page": GITHUB_ISSUE_PER_PAGE},
            headers=headers,
        )
        resp.raise_for_status()
        return resp.json()

    async def _fetch_comments(self, client: httpx.AsyncClient, headers: dict[str, str], item: dict[str, Any]) -> list[dict[str, Any]]:
        comments_url = item.get("comments_url")
        if not comments_url or not item.get("comments"):
            return []
        resp = await client.get(comments_url, params={"per_page": GITHUB_ISSUE_COMMENTS_LIMIT}, headers=headers)
        resp.raise_for_status()
        payload = resp.json()
        return payload if isinstance(payload, list) else []

    def _build_article_from_issue(self, item: dict[str, Any], comments: list[dict[str, Any]], query: str) -> Optional[RawArticle]:
        title = (item.get("title") or "").strip()
        url = (item.get("html_url") or "").strip()
        if not title or not url:
            return None

        body = (item.get("body") or "").strip()
        comment_bits = []
        for comment in comments[:GITHUB_ISSUE_COMMENTS_LIMIT]:
            text = (comment.get("body") or "").strip()
            if text:
                comment_bits.append(text[:400])

        content_parts = []
        if body:
            content_parts.append(f"Issue: {body[:1500]}")
        if comment_bits:
            content_parts.append("Top comments:")
            content_parts.extend(f"- {text}" for text in comment_bits)

        full_text = "\n".join([title, body, *comment_bits]).strip()
        if not self._is_ai_relevant_issue(full_text, query):
            return None

        published_at = self._parse_datetime(item.get("updated_at"))
        repository_name = self._extract_repo_name(item)
        return RawArticle(
            title=title,
            url=url,
            source="github_issues",
            content="\n".join(content_parts).strip(),
            author=((item.get("user") or {}).get("login") or "").strip(),
            score=min(int(item.get("comments", 0) or 0) * 4, 100),
            comment_count=int(item.get("comments", 0) or 0),
            published_at=published_at,
            source_id=str(item.get("id") or url),
            metadata={
                "source_type": "discussion",
                "domain": "github.com",
                "query": query,
                "repository": repository_name,
                "comments": int(item.get("comments", 0) or 0),
            },
        )

    def _extract_repo_name(self, item: dict[str, Any]) -> str:
        repo_url = (item.get("repository_url") or "").strip()
        if "/repos/" in repo_url:
            return repo_url.split("/repos/", 1)[1]
        return (item.get("repository_url_resolved") or "").strip()

    def _parse_datetime(self, raw: Optional[str]) -> Optional[datetime]:
        if not raw:
            return None
        try:
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError:
            return None
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)

    def _is_ai_relevant_issue(self, text: str, query: str) -> bool:
        haystack = text.lower()
        for keyword in AI_KEYWORDS:
            if _contains_keyword(haystack, keyword):
                return True

        # Allow a few compact terms that do not appear in the default keyword list.
        if re.search(r"\b(ai|llm|rag|agentic|copilot|prompt|embedding|inference)\b", haystack):
            return True

        # Query words can slightly help only when the issue already contains technical AI-adjacent language.
        query_lower = query.lower()
        return any(token in query_lower for token in ("llm", "ai", "rag", "agent")) and bool(
            re.search(r"\b(model|prompt|privacy|local|inference|agent|embedding)\b", haystack)
        )


def _contains_keyword(text: str, keyword: str) -> bool:
    term = keyword.lower().strip()
    if not term:
        return False
    if re.fullmatch(r"[a-z0-9.+#-]+", term):
        return bool(re.search(rf"(?<![a-z0-9]){re.escape(term)}(?![a-z0-9])", text))
    return term in text
