"""HackerNews 采集器"""

import logging
import asyncio
import html
import re
from datetime import datetime, timezone

import httpx

from backend.config import (
    AI_KEYWORDS,
    HACKERNEWS_COMMENT_LIMIT,
    HACKERNEWS_CONTENT_MIN_CHARS,
    HACKERNEWS_TOP_N,
)
from .base import BaseCollector, RawArticle

logger = logging.getLogger(__name__)

HN_API = "https://hacker-news.firebaseio.com/v0"
HN_TIMEOUT = httpx.Timeout(15.0, connect=5.0)
HN_RETRY_LIMIT = 3
HN_CONCURRENCY = 8


class HackerNewsCollector(BaseCollector):
    name = "hackernews"

    async def collect(self) -> list[RawArticle]:
        async with httpx.AsyncClient(timeout=HN_TIMEOUT) as client:
            story_ids = await self._fetch_top_story_ids(client)
            if not story_ids:
                logger.warning("[%s] 未获取到 top stories", self.name)
                return []

            semaphore = asyncio.Semaphore(HN_CONCURRENCY)
            tasks = [self._fetch_story(client, story_id, semaphore) for story_id in story_ids]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            articles = []
            for result in results:
                if isinstance(result, RawArticle):
                    articles.append(result)
                elif isinstance(result, Exception):
                    logger.warning("[%s] 单篇故事解析失败: %s", self.name, result)

        filtered = self.filter_by_keywords(articles, AI_KEYWORDS)
        self.log_result(len(articles), len(filtered))
        return filtered

    async def _fetch_top_story_ids(self, client: httpx.AsyncClient) -> list[int]:
        resp = await self._request_json(client, f"{HN_API}/topstories.json")
        if not isinstance(resp, list):
            logger.warning("[%s] topstories 响应格式异常: %s", self.name, type(resp).__name__)
            return []
        return [story_id for story_id in resp[:HACKERNEWS_TOP_N] if isinstance(story_id, int)]

    async def _fetch_story(self, client: httpx.AsyncClient, story_id: int, semaphore: asyncio.Semaphore):
        async with semaphore:
            item = await self._request_json(client, f"{HN_API}/item/{story_id}.json")
        if not isinstance(item, dict):
            return None
        if item.get("type") != "story":
            return None

        url = item.get("url", f"https://news.ycombinator.com/item?id={story_id}")
        try:
            published_at = datetime.fromtimestamp(int(item.get("time", 0)), tz=timezone.utc)
        except (TypeError, ValueError, OSError):
            published_at = None

        content = await self._build_content(item, client)

        return RawArticle(
            title=item.get("title", ""),
            url=url,
            source="hackernews",
            content=content,
            author=item.get("by", ""),
            score=item.get("score", 0),
            comment_count=item.get("descendants", 0),
            published_at=published_at,
            source_id=str(story_id),
            metadata={
                "source_type": "discussion",
                "domain": "news.ycombinator.com",
            },
        )

    async def _build_content(self, item: dict, client: httpx.AsyncClient) -> str:
        story_text = self._clean_html_text(item.get("text", ""))
        content_parts = []
        if story_text:
            content_parts.append(f"Story: {story_text}")

        if len(story_text) < HACKERNEWS_CONTENT_MIN_CHARS:
            comments = await self._fetch_comment_snippets(client, item.get("kids", [])[:HACKERNEWS_COMMENT_LIMIT])
            if comments:
                content_parts.append("Top comments:")
                content_parts.extend(f"- {comment}" for comment in comments)

        return "\n".join(content_parts).strip()

    async def _fetch_comment_snippets(self, client: httpx.AsyncClient, comment_ids: list[int]) -> list[str]:
        snippets: list[str] = []
        for comment_id in comment_ids:
            try:
                comment = await self._request_json(client, f"{HN_API}/item/{comment_id}.json")
            except Exception as exc:
                logger.warning("[%s] 评论抓取失败: id=%s err=%s", self.name, comment_id, exc)
                continue

            if not isinstance(comment, dict):
                continue
            if comment.get("type") != "comment":
                continue
            if comment.get("dead") or comment.get("deleted"):
                continue

            text = self._clean_html_text(comment.get("text", ""))
            if text:
                snippets.append(text[:400])

        return snippets

    def _clean_html_text(self, raw: str) -> str:
        if not raw:
            return ""
        text = raw.replace("<p>", "\n").replace("</p>", "\n")
        text = re.sub(r"<[^>]+>", " ", text)
        text = html.unescape(text)
        text = text.replace("\xa0", " ")
        text = re.sub(r"\s+", " ", text)
        return text.strip()

    async def _request_json(self, client: httpx.AsyncClient, url: str):
        last_exc = None
        for attempt in range(1, HN_RETRY_LIMIT + 1):
            try:
                resp = await client.get(url)
                resp.raise_for_status()
                return resp.json()
            except (httpx.HTTPError, ValueError) as exc:
                last_exc = exc
                if attempt < HN_RETRY_LIMIT:
                    logger.warning(
                        "[%s] 请求失败重试 %s/%s: url=%s err=%s",
                        self.name,
                        attempt,
                        HN_RETRY_LIMIT,
                        url,
                        exc,
                    )
                    await asyncio.sleep(0.5 * attempt)
                else:
                    logger.warning("[%s] 请求最终失败: url=%s err=%s", self.name, url, exc)
        if last_exc:
            raise last_exc
        raise RuntimeError(f"request failed: {url}")
