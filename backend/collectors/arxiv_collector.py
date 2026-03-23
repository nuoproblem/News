"""ArXiv 采集器"""

import logging
import asyncio
from datetime import datetime, timezone

import httpx
import xml.etree.ElementTree as ET

from backend.config import ARXIV_MAX_RESULTS
from .base import BaseCollector, RawArticle

logger = logging.getLogger(__name__)

ARXIV_API = "https://export.arxiv.org/api/query"
ARXIV_CATEGORIES = ["cs.AI", "cs.CL", "cs.LG"]
ATOM_NS = "{http://www.w3.org/2005/Atom}"
ARXIV_TIMEOUT = httpx.Timeout(20.0, connect=5.0)
ARXIV_RETRY_LIMIT = 3


class ArxivCollector(BaseCollector):
    name = "arxiv"

    async def collect(self) -> list[RawArticle]:
        # 构建查询：过去的 AI 相关论文
        cat_query = " OR ".join(f"cat:{cat}" for cat in ARXIV_CATEGORIES)
        params = {
            "search_query": cat_query,
            "start": 0,
            "max_results": ARXIV_MAX_RESULTS,
            "sortBy": "submittedDate",
            "sortOrder": "descending",
        }

        async with httpx.AsyncClient(timeout=ARXIV_TIMEOUT, follow_redirects=True, headers={"User-Agent": "idea_generator/1.0 (+arxiv)"}) as client:
            resp_text = await self._request_feed(client, params)
            if not resp_text:
                logger.warning("[%s] 未获取到有效响应", self.name)
                return []

        articles = self._parse_atom(resp_text)
        self.log_result(len(articles), len(articles))
        return articles

    async def _request_feed(self, client: httpx.AsyncClient, params: dict) -> str:
        last_exc = None
        for attempt in range(1, ARXIV_RETRY_LIMIT + 1):
            try:
                resp = await client.get(ARXIV_API, params=params)
                resp.raise_for_status()
                return resp.text
            except (httpx.HTTPError, ValueError) as exc:
                last_exc = exc
                if attempt < ARXIV_RETRY_LIMIT:
                    logger.warning(
                        "[%s] arXiv 请求失败重试 %s/%s: err=%s",
                        self.name,
                        attempt,
                        ARXIV_RETRY_LIMIT,
                        exc,
                    )
                    await asyncio.sleep(0.5 * attempt)
                else:
                    logger.warning("[%s] arXiv 请求最终失败: err=%s", self.name, exc)
        if last_exc:
            raise last_exc
        return ""

    def _parse_atom(self, xml_text: str) -> list[RawArticle]:
        try:
            root = ET.fromstring(xml_text)
        except ET.ParseError as exc:
            logger.warning("[%s] Atom 解析失败: %s", self.name, exc)
            return []

        articles = []

        for entry in root.findall(f"{ATOM_NS}entry"):
            try:
                title = entry.findtext(f"{ATOM_NS}title", "").strip().replace("\n", " ")
                summary = entry.findtext(f"{ATOM_NS}summary", "").strip()
                published = entry.findtext(f"{ATOM_NS}published", "")

                # 获取论文链接
                url = ""
                for link in entry.findall(f"{ATOM_NS}link"):
                    if link.get("type") == "text/html":
                        url = link.get("href", "")
                        break
                if not url:
                    url = entry.findtext(f"{ATOM_NS}id", "")

                # 作者
                authors = []
                for author in entry.findall(f"{ATOM_NS}author"):
                    name = author.findtext(f"{ATOM_NS}name", "")
                    if name:
                        authors.append(name)

                # 分类标签
                categories = []
                for cat in entry.findall(f"{ATOM_NS}category"):
                    term = cat.get("term", "")
                    if term:
                        categories.append(term)

                # 解析发布时间
                pub_dt = None
                if published:
                    try:
                        pub_dt = datetime.fromisoformat(published.replace("Z", "+00:00"))
                    except ValueError:
                        pass

                articles.append(RawArticle(
                    title=title,
                    url=url,
                    source="arxiv",
                    content=summary,
                    author=", ".join(authors[:3]),
                    score=0,
                    published_at=pub_dt,
                    source_id=url.split("/")[-1] if url else "",
                    metadata={"categories": categories},
                ))
            except Exception as exc:
                logger.warning("[%s] 解析单篇 arXiv 条目失败: %s", self.name, exc)

        return articles
