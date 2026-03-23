"""Reddit 采集器"""

import logging
from datetime import datetime, timezone
from typing import Optional

import httpx

from backend.config import (
    AI_KEYWORDS,
    REDDIT_CLIENT_ID,
    REDDIT_CLIENT_SECRET,
    REDDIT_POST_LIMIT,
    REDDIT_SUBREDDITS,
    REDDIT_USER_AGENT,
)
from .base import BaseCollector, RawArticle

logger = logging.getLogger(__name__)

REDDIT_OAUTH_BASE = "https://oauth.reddit.com"
REDDIT_TOKEN_URL = "https://www.reddit.com/api/v1/access_token"
REDDIT_PUBLIC_BASE = "https://www.reddit.com"
REDDIT_SETUP_HINT = (
    "配置 Reddit API 后再重试: 在 Reddit App 控制台创建 script/installed 应用，"
    "设置 REDDIT_CLIENT_ID、REDDIT_CLIENT_SECRET 和 REDDIT_USER_AGENT。"
)


class RedditCollector(BaseCollector):
    name = "reddit"

    async def collect(self) -> list[RawArticle]:
        if not self._has_valid_credentials():
            logger.warning("Reddit 采集跳过: 缺少 OAuth 凭证。%s", REDDIT_SETUP_HINT)
            return []

        headers = {"User-Agent": REDDIT_USER_AGENT}
        articles: list[RawArticle] = []

        async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
            access_token = await self._get_access_token(client)
            if not access_token:
                logger.warning("Reddit 采集跳过: OAuth token 获取失败。%s", REDDIT_SETUP_HINT)
                return []

            headers["Authorization"] = f"bearer {access_token}"
            for subreddit in REDDIT_SUBREDDITS:
                try:
                    payload = await self._fetch_hot_posts(
                        client=client,
                        subreddit=subreddit,
                        headers=headers,
                    )
                    articles.extend(self._parse_posts(payload, subreddit))
                except Exception as e:
                    logger.warning(f"抓取 r/{subreddit} 失败: {e}")

        filtered = self.filter_by_keywords(articles, AI_KEYWORDS)
        self.log_result(len(articles), len(filtered))
        return filtered

    def _has_valid_credentials(self) -> bool:
        return bool(REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET)

    async def _get_access_token(self, client: httpx.AsyncClient) -> Optional[str]:
        try:
            resp = await client.post(
                REDDIT_TOKEN_URL,
                data={"grant_type": "client_credentials"},
                auth=(REDDIT_CLIENT_ID, REDDIT_CLIENT_SECRET),
                headers={"User-Agent": REDDIT_USER_AGENT},
            )
            resp.raise_for_status()
            token = resp.json().get("access_token")
            if not token:
                logger.warning("Reddit OAuth 未返回 access_token。%s", REDDIT_SETUP_HINT)
            return token
        except Exception as e:
            logger.warning("获取 Reddit OAuth token 失败: %s。%s", e, REDDIT_SETUP_HINT)
            return None

    async def _fetch_hot_posts(
        self,
        client: httpx.AsyncClient,
        subreddit: str,
        headers: dict,
    ) -> dict:
        url = f"{REDDIT_OAUTH_BASE}/r/{subreddit}/hot"

        resp = await client.get(
            url,
            params={"limit": REDDIT_POST_LIMIT, "raw_json": 1},
            headers=headers,
        )
        resp.raise_for_status()
        return resp.json()

    def _parse_posts(self, payload: dict, subreddit: str) -> list[RawArticle]:
        articles: list[RawArticle] = []
        children = payload.get("data", {}).get("children", [])

        for child in children:
            data = child.get("data", {})
            title = (data.get("title") or "").strip()
            if not title:
                continue

            permalink = data.get("permalink", "")
            target_url = data.get("url_overridden_by_dest") or data.get("url") or ""
            if target_url.startswith("/"):
                target_url = f"{REDDIT_PUBLIC_BASE}{target_url}"
            if not target_url and permalink:
                target_url = f"{REDDIT_PUBLIC_BASE}{permalink}"
            if not target_url:
                continue

            created_utc = data.get("created_utc")
            published_at = None
            if created_utc:
                published_at = datetime.fromtimestamp(created_utc, tz=timezone.utc)

            source_id = data.get("name") or data.get("id") or ""
            content = data.get("selftext", "") or ""

            articles.append(
                RawArticle(
                    title=title,
                    url=target_url,
                    source="reddit",
                    content=content,
                    author=data.get("author", ""),
                    score=data.get("score", 0),
                    comment_count=data.get("num_comments", 0),
                    published_at=published_at,
                    source_id=str(source_id),
                    metadata={
                        "subreddit": subreddit,
                        "permalink": f"{REDDIT_PUBLIC_BASE}{permalink}",
                        "over_18": data.get("over_18", False),
                    },
                )
            )

        return articles
