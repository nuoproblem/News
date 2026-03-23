"""数据标准化：将 RawArticle 转为数据库记录"""

import json
from backend.collectors.base import RawArticle


def normalize_to_dict(article: RawArticle) -> dict:
    """将 RawArticle 转为可直接存库的 dict"""
    return {
        "source": article.source,
        "source_id": article.source_id,
        "url": article.url.strip(),
        "title": article.title.strip()[:500],
        "content": (article.content or "").strip()[:10000],
        "author": (article.author or "").strip()[:200],
        "score": article.score,
        "comment_count": article.comment_count,
        "published_at": article.published_at,
        "metadata_json": json.dumps(article.metadata) if article.metadata else None,
    }


def normalize_batch(articles: list[RawArticle]) -> list[dict]:
    """批量标准化"""
    return [normalize_to_dict(a) for a in articles]
