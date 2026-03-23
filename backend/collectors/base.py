"""采集器基类"""

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class RawArticle:
    """统一的原始文章格式"""
    title: str
    url: str
    source: str
    content: str = ""
    author: str = ""
    score: int = 0
    comment_count: int = 0
    published_at: Optional[datetime] = None
    source_id: str = ""
    metadata: dict = field(default_factory=dict)


class BaseCollector(ABC):
    """采集器基类，所有信息源采集器继承此类"""

    name: str = "base"

    @abstractmethod
    async def collect(self) -> list[RawArticle]:
        """执行采集，返回标准化文章列表"""
        ...

    def filter_by_keywords(self, articles: list[RawArticle], keywords: list[str]) -> list[RawArticle]:
        """按 AI 关键词过滤"""
        filtered = []
        for article in articles:
            text = f"{article.title} {article.content}".lower()
            if any(kw in text for kw in keywords):
                filtered.append(article)
        return filtered

    def log_result(self, total: int, filtered: int):
        logger.info(f"[{self.name}] 采集 {total} 篇，过滤后 {filtered} 篇")
