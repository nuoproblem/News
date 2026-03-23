"""GitHub AI 趋势采集器"""

import logging
import math
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import httpx

from backend.config import (
    AI_KEYWORDS,
    GITHUB_LOOKBACK_DAYS,
    GITHUB_MAX_QUERIES_WITH_TOKEN,
    GITHUB_MAX_QUERIES_WITHOUT_TOKEN,
    GITHUB_MIN_STARS,
    GITHUB_PER_PAGE,
    GITHUB_SEARCH_QUERIES,
    GITHUB_TOKEN,
    GITHUB_USER_AGENT,
)
from .base import BaseCollector, RawArticle

logger = logging.getLogger(__name__)

GITHUB_SEARCH_API = "https://api.github.com/search/repositories"
GITHUB_API_VERSION = "2022-11-28"
GITHUB_SCORE_MAX_STARS = 50000
GITHUB_SCORE_ACTIVITY_WINDOW_DAYS = 180


class GitHubCollector(BaseCollector):
    name = "github"

    async def collect(self) -> list[RawArticle]:
        queries = self._effective_queries()
        if not queries:
            logger.warning("GitHub 采集跳过: 未配置搜索关键词")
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
                search_query = self._build_query(query, cutoff_date)
                try:
                    payload = await self._search_repositories(client, headers, search_query)
                    items = payload.get("items", []) if isinstance(payload, dict) else []
                    parsed = self._parse_items(items, query)
                    articles.extend(parsed)
                    if not parsed:
                        logger.info("GitHub query 无可用条目: %s", query)
                except httpx.HTTPStatusError as exc:
                    self._log_http_error(exc, query)
                except Exception as exc:
                    logger.warning("GitHub 采集失败: query=%s, err=%s", query, exc)

        unique_articles = self._deduplicate(articles)
        filtered = self.filter_by_keywords(unique_articles, AI_KEYWORDS)
        self.log_result(len(unique_articles), len(filtered))
        return filtered

    def _effective_queries(self) -> list[str]:
        limit = GITHUB_MAX_QUERIES_WITH_TOKEN if GITHUB_TOKEN else GITHUB_MAX_QUERIES_WITHOUT_TOKEN
        return GITHUB_SEARCH_QUERIES[:limit]

    def _build_query(self, base_query: str, cutoff_date: str) -> str:
        return f"{base_query} stars:>{GITHUB_MIN_STARS} pushed:>{cutoff_date}"

    async def _search_repositories(
        self,
        client: httpx.AsyncClient,
        headers: dict[str, str],
        query: str,
    ) -> dict[str, Any]:
        resp = await client.get(
            GITHUB_SEARCH_API,
            params={
                "q": query,
                "sort": "updated",
                "order": "desc",
                "per_page": GITHUB_PER_PAGE,
            },
            headers=headers,
        )
        resp.raise_for_status()
        return resp.json()

    def _parse_items(self, items: list[dict[str, Any]], query: str) -> list[RawArticle]:
        articles: list[RawArticle] = []

        for item in items:
            repo_id = item.get("id")
            full_name = item.get("full_name") or item.get("name") or ""
            html_url = item.get("html_url") or ""
            description = (item.get("description") or "").strip()
            topics = item.get("topics") or []
            language = item.get("language") or ""
            if not full_name or not html_url:
                continue

            content_parts = [description] if description else []
            if topics:
                content_parts.append("Topics: " + ", ".join(topics))
            content_parts.append(f"Language: {language}" if language else "")
            content = "\n".join(part for part in content_parts if part)
            stars = item.get("stargazers_count", 0) or 0
            forks = item.get("forks_count", 0) or 0
            watchers = item.get("watchers_count", 0) or 0
            pushed_at = self._parse_datetime(item.get("pushed_at"))
            updated_at = self._parse_datetime(item.get("updated_at"))
            activity_at = pushed_at or updated_at
            score = self._calculate_score(stars, forks, watchers, activity_at)

            articles.append(
                RawArticle(
                    title=full_name,
                    url=html_url,
                    source="github",
                    content=content,
                    author=(item.get("owner") or {}).get("login", ""),
                    score=score,
                    comment_count=item.get("open_issues_count", 0) or 0,
                    published_at=activity_at,
                    source_id=str(repo_id or full_name),
                    metadata={
                        "query": query,
                        "topics": topics,
                        "language": language,
                        "stars": stars,
                        "forks": forks,
                        "watchers": watchers,
                        "open_issues": item.get("open_issues_count", 0) or 0,
                        "license": (item.get("license") or {}).get("spdx_id"),
                        "homepage": item.get("homepage"),
                        "pushed_at": item.get("pushed_at"),
                        "updated_at": item.get("updated_at"),
                        "activity_score": score,
                        "domain": "github.com",
                        "source_type": "repository",
                    },
                )
            )

        return articles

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

    def _calculate_score(
        self,
        stars: int,
        forks: int,
        watchers: int,
        activity_at: Optional[datetime],
    ) -> int:
        now = datetime.now(timezone.utc)
        age_days = GITHUB_SCORE_ACTIVITY_WINDOW_DAYS
        if activity_at:
            delta = now - activity_at.astimezone(timezone.utc)
            age_days = max(delta.days, 0)

        stars_component = min(math.log10(stars + 1) / math.log10(GITHUB_SCORE_MAX_STARS + 1), 1.0)
        forks_component = min(math.log10(forks + 1) / math.log10(1000 + 1), 1.0)
        watchers_component = min(math.log10(watchers + 1) / math.log10(1000 + 1), 1.0)
        recency_component = max(0.0, 1.0 - (age_days / GITHUB_SCORE_ACTIVITY_WINDOW_DAYS))

        score = (
            stars_component * 55
            + recency_component * 30
            + forks_component * 10
            + watchers_component * 5
        )
        return int(round(max(0.0, min(score, 100.0))))

    def _deduplicate(self, articles: list[RawArticle]) -> list[RawArticle]:
        seen: set[str] = set()
        unique: list[RawArticle] = []
        for article in articles:
            key = article.source_id or article.url
            if key in seen:
                continue
            seen.add(key)
            unique.append(article)
        removed = len(articles) - len(unique)
        if removed:
            logger.info("GitHub 去重移除 %s 篇重复仓库", removed)
        return unique

    def _log_http_error(self, exc: httpx.HTTPStatusError, query: str) -> None:
        response = exc.response
        status = response.status_code
        remaining = response.headers.get("X-RateLimit-Remaining")
        reset = response.headers.get("X-RateLimit-Reset")
        message = response.text[:200].replace("\n", " ") if response.text else ""
        if status in (403, 429):
            logger.warning(
                "GitHub 采集受限: query=%s status=%s remaining=%s reset=%s detail=%s",
                query,
                status,
                remaining,
                reset,
                message,
            )
        else:
            logger.warning(
                "GitHub 采集失败: query=%s status=%s detail=%s",
                query,
                status,
                message,
            )
