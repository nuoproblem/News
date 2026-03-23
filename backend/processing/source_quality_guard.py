"""信息源质量守卫：低质量来源自动降权抽样"""

import logging
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone

from backend.collectors.base import RawArticle
from backend.config import (
    SOURCE_QUALITY_DOWNSAMPLE_RATIO,
    SOURCE_QUALITY_MAX_EMPTY_CONTENT_RATE,
    SOURCE_QUALITY_MAX_EMPTY_TITLE_RATE,
    SOURCE_QUALITY_MIN_ITEMS,
    SOURCE_QUALITY_MIN_KEEP,
)

logger = logging.getLogger(__name__)


@dataclass
class SourceQualityMetrics:
    source: str
    total: int
    empty_title: int
    empty_content: int

    @property
    def empty_title_rate(self) -> float:
        if self.total <= 0:
            return 0.0
        return self.empty_title / self.total

    @property
    def empty_content_rate(self) -> float:
        if self.total <= 0:
            return 0.0
        return self.empty_content / self.total


def apply_source_quality_guard(raw_articles: list[RawArticle]) -> list[RawArticle]:
    """按来源评估采集质量，低质量来源自动降权（保留高质量子集）"""
    if not raw_articles:
        return []

    grouped: dict[str, list[RawArticle]] = defaultdict(list)
    for article in raw_articles:
        grouped[article.source].append(article)

    guarded: list[RawArticle] = []
    total_before = len(raw_articles)
    total_after = 0

    for source, articles in grouped.items():
        metrics = _compute_metrics(source, articles)
        if _should_downsample(metrics):
            kept = _downsample_articles(articles)
            guarded.extend(kept)
            total_after += len(kept)
            logger.warning(
                "[source_quality_guard] source=%s quality low, downsample %s -> %s "
                "(empty_title=%.1f%%, empty_content=%.1f%%)",
                source,
                len(articles),
                len(kept),
                metrics.empty_title_rate * 100,
                metrics.empty_content_rate * 100,
            )
        else:
            guarded.extend(articles)
            total_after += len(articles)

    if total_after < total_before:
        logger.info("[source_quality_guard] 质控降权后: %s -> %s", total_before, total_after)

    return guarded


def _compute_metrics(source: str, articles: list[RawArticle]) -> SourceQualityMetrics:
    empty_title = 0
    empty_content = 0
    for article in articles:
        if not (article.title or "").strip():
            empty_title += 1
        if not (article.content or "").strip():
            empty_content += 1
    return SourceQualityMetrics(
        source=source,
        total=len(articles),
        empty_title=empty_title,
        empty_content=empty_content,
    )


def _should_downsample(metrics: SourceQualityMetrics) -> bool:
    if metrics.total < SOURCE_QUALITY_MIN_ITEMS:
        return False
    if metrics.empty_title_rate > SOURCE_QUALITY_MAX_EMPTY_TITLE_RATE:
        return True
    if metrics.empty_content_rate > SOURCE_QUALITY_MAX_EMPTY_CONTENT_RATE:
        return True
    return False


def _downsample_articles(articles: list[RawArticle]) -> list[RawArticle]:
    ratio = min(max(SOURCE_QUALITY_DOWNSAMPLE_RATIO, 0.1), 1.0)
    keep_n = int(round(len(articles) * ratio))
    keep_n = max(SOURCE_QUALITY_MIN_KEEP, keep_n)
    keep_n = min(len(articles), keep_n)

    ranked = sorted(articles, key=_quality_rank, reverse=True)
    return ranked[:keep_n]


def _quality_rank(article: RawArticle):
    has_title = 1 if (article.title or "").strip() else 0
    has_content = 1 if (article.content or "").strip() else 0
    has_url = 1 if (article.url or "").strip() else 0
    content_len = len((article.content or "").strip())
    score = article.score or 0
    published_ts = _to_timestamp(article.published_at)

    return (
        has_url,
        has_title,
        has_content,
        content_len,
        score,
        published_ts,
    )


def _to_timestamp(value):
    if not value:
        return 0
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return int(value.timestamp())
    return 0
