"""阶段1：初筛分析（Haiku 批处理）"""

import json
import logging
from typing import Optional

from backend.storage.models import Article
from backend.storage.repositories import AnalysisRepo, ArticleRepo
from .claude_client import ClaudeClient
from .prompts import PHASE1_SCREENING_PROMPT

logger = logging.getLogger(__name__)
BATCH_SIZE = 10


def screen_articles(
    articles: list[Article],
    claude: ClaudeClient,
    analysis_repo: AnalysisRepo,
    article_repo: ArticleRepo,
) -> list[Article]:
    """阶段 1 初筛：批量评估文章相关性，返回高分文章"""
    high_relevance = []

    # 分批处理
    for i in range(0, len(articles), BATCH_SIZE):
        batch = articles[i:i + BATCH_SIZE]
        result = _screen_batch(batch, claude)
        if not result:
            continue

        for item in result:
            idx = item.get("index", 0)
            if idx >= len(batch):
                continue
            article = batch[idx]
            relevance = item.get("relevance_score", 0)

            # 保存分析结果
            analysis_repo.create(
                article_id=article.id,
                phase=1,
                summary=item.get("one_line_summary", ""),
                category=item.get("category", "other"),
                model_used=claude.default_model,
                raw_response=json.dumps(item),
            )

            # 更新文章的相关性分数
            article_repo.mark_analyzed(article.id, relevance)

            if relevance >= 7:
                article.relevance_score = relevance
                high_relevance.append(article)

    logger.info(f"阶段1初筛完成: {len(articles)} 篇 → {len(high_relevance)} 篇高相关性")
    return high_relevance


def _screen_batch(batch: list[Article], claude: ClaudeClient) -> Optional[list[dict]]:
    """对一批文章进行初筛"""
    articles_text = ""
    for i, article in enumerate(batch):
        content_preview = (article.content or "")[:500]
        articles_text += f"\n---\n[{i}] Title: {article.title}\nSource: {article.source}\nContent: {content_preview}\n"

    prompt = PHASE1_SCREENING_PROMPT.format(articles_text=articles_text)
    result = claude.call(prompt, purpose="phase1_screening")

    if result and result["json"]:
        return result["json"]
    return None
