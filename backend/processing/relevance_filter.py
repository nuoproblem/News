"""关键词预筛选"""

import logging
from backend.config import AI_KEYWORDS

logger = logging.getLogger(__name__)


def keyword_relevance_score(title: str, content: str) -> int:
    """基于关键词命中数给出粗略相关性分数 (0-10)"""
    text = f"{title} {content}".lower()
    hits = sum(1 for kw in AI_KEYWORDS if kw in text)
    # 映射到 0-10
    if hits >= 5:
        return 10
    elif hits >= 3:
        return 8
    elif hits >= 2:
        return 6
    elif hits >= 1:
        return 4
    return 0


def pre_filter(articles: list[dict], min_score: int = 2) -> list[dict]:
    """预筛选：至少包含 min_score 个关键词命中的文章才保留"""
    filtered = []
    for article in articles:
        score = keyword_relevance_score(article.get("title", ""), article.get("content", ""))
        if score >= min_score:
            filtered.append(article)
    removed = len(articles) - len(filtered)
    if removed:
        logger.info(f"预筛选移除 {removed} 篇低相关性文章")
    return filtered
