"""RSS 采集器"""

import logging
import asyncio
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Optional
from urllib.parse import urlparse

import feedparser
import httpx

from backend.config import AI_KEYWORDS, RSS_FEEDS, RSS_MAX_ITEMS
from .base import BaseCollector, RawArticle

logger = logging.getLogger(__name__)
RSS_TIMEOUT = httpx.Timeout(20.0, connect=5.0)
RSS_RETRY_LIMIT = 3


class RssCollector(BaseCollector):
    name = "rss"

    async def collect(self) -> list[RawArticle]:
        headers = {"User-Agent": "idea_generator/1.0 (+rss)"}
        articles: list[RawArticle] = []

        async with httpx.AsyncClient(timeout=RSS_TIMEOUT, follow_redirects=True) as client:
            for feed_url in RSS_FEEDS:
                try:
                    feed_text = await self._request_feed(client, feed_url, headers)
                    if not feed_text:
                        logger.warning("[%s] RSS feed 无有效响应: %s", self.name, feed_url)
                        continue
                    parsed_articles = self._parse_feed(feed_url, feed_text)
                    articles.extend(parsed_articles)
                    if not parsed_articles:
                        logger.info("[%s] RSS feed 无可用条目: %s", self.name, feed_url)
                except Exception as e:
                    logger.warning("[%s] 抓取 RSS feed 失败: %s, err=%s", self.name, feed_url, e)

        filtered = self.filter_by_keywords(articles, AI_KEYWORDS)
        self.log_result(len(articles), len(filtered))
        return filtered

    async def _request_feed(self, client: httpx.AsyncClient, feed_url: str, headers: dict) -> str:
        last_exc = None
        for attempt in range(1, RSS_RETRY_LIMIT + 1):
            try:
                resp = await client.get(feed_url, headers=headers)
                resp.raise_for_status()
                return resp.text
            except (httpx.HTTPError, ValueError) as exc:
                last_exc = exc
                if attempt < RSS_RETRY_LIMIT:
                    logger.warning(
                        "[%s] RSS 重试 %s/%s: feed=%s err=%s",
                        self.name,
                        attempt,
                        RSS_RETRY_LIMIT,
                        feed_url,
                        exc,
                    )
                    await asyncio.sleep(0.5 * attempt)
                else:
                    logger.warning("[%s] RSS 最终失败: feed=%s err=%s", self.name, feed_url, exc)
        if last_exc:
            raise last_exc
        return ""

    def _parse_feed(self, feed_url: str, feed_text: str) -> list[RawArticle]:
        parsed = feedparser.parse(feed_text)
        if getattr(parsed, "bozo", False):
            bozo_exception = getattr(parsed, "bozo_exception", None)
            logger.warning("[%s] RSS feed 解析异常: %s, err=%s", self.name, feed_url, bozo_exception)
        entries = parsed.entries[:RSS_MAX_ITEMS]
        feed_title = parsed.feed.get("title", "")
        parsed_url = urlparse(feed_url)
        feed_domain = parsed_url.netloc or feed_url

        articles: list[RawArticle] = []
        for entry in entries:
            try:
                title = (entry.get("title") or "").strip()
                url = (entry.get("link") or "").strip()
                if not title or not url:
                    continue

                summary = (entry.get("summary") or "").strip()
                if not summary and entry.get("content"):
                    content_list = entry.get("content") or []
                    if content_list:
                        first_content = content_list[0]
                        summary = (first_content.get("value") or "").strip()

                author = (entry.get("author") or "").strip()
                source_id = str((entry.get("id") or url).strip())
                published_at = self._parse_datetime(entry)
                tags = [tag.get("term", "") for tag in entry.get("tags", []) if tag.get("term")]

                articles.append(
                    RawArticle(
                        title=title,
                        url=url,
                        source="rss",
                        content=summary,
                        author=author,
                        score=0,
                        comment_count=0,
                        published_at=published_at,
                        source_id=source_id,
                        metadata={
                            "feed_url": feed_url,
                            "feed_title": feed_title,
                            "feed_domain": feed_domain,
                            "domain": feed_domain,
                            "source_type": "news",
                            "tags": tags,
                        },
                    )
                )
            except Exception as exc:
                logger.warning("[%s] RSS 条目解析失败: feed=%s err=%s", self.name, feed_url, exc)

        return articles

    def _parse_datetime(self, entry: dict) -> Optional[datetime]:
        for key in ("published", "updated", "created"):
            raw = entry.get(key)
            if not raw:
                continue

            dt = self._try_parse_datetime(raw)
            if dt:
                return dt

        return None

    def _try_parse_datetime(self, raw: str) -> Optional[datetime]:
        try:
            dt = parsedate_to_datetime(raw)
            if dt.tzinfo is None:
                return dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc)
        except (TypeError, ValueError):
            pass

        try:
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                return dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc)
        except ValueError:
            return None
