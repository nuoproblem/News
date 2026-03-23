"""阶段2：深度分析 + 需求提取"""

import json
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Optional

from backend.config import DAILY_COST_LIMIT, PHASE2_BATCH_SIZE, PHASE2_MAX_WORKERS, PHASE2_PARALLEL_ENABLED
from backend.storage.models import Article
from backend.storage.repositories import AnalysisRepo, DemandRepo
from .claude_client import ClaudeClient
from .prompts import PHASE2_DEEP_ANALYSIS_PROMPT

logger = logging.getLogger(__name__)


def deep_analyze_articles(
    articles: list[Article],
    claude: ClaudeClient,
    analysis_repo: AnalysisRepo,
    demand_repo: DemandRepo,
):
    """阶段 2：对高分文章做深度分析和需求提取"""
    if not articles:
        logger.info("阶段2深度分析完成: 0 篇")
        return

    if not PHASE2_PARALLEL_ENABLED or PHASE2_MAX_WORKERS <= 1 or len(articles) <= 1:
        success_count = _run_sequential(articles, claude, analysis_repo, demand_repo)
        logger.info("阶段2深度分析完成: %s 篇（成功 %s，串行）", len(articles), success_count)
        return

    success_count = _run_parallel(articles, claude, analysis_repo, demand_repo)
    logger.info(
        "阶段2深度分析完成: %s 篇（成功 %s，并行 workers=%s batch=%s）",
        len(articles),
        success_count,
        max(1, PHASE2_MAX_WORKERS),
        max(1, PHASE2_BATCH_SIZE),
    )


def _run_sequential(
    articles: list[Article],
    claude: ClaudeClient,
    analysis_repo: AnalysisRepo,
    demand_repo: DemandRepo,
) -> int:
    success_count = 0
    for article in articles:
        if _budget_exceeded(claude):
            logger.warning("阶段2提前停止：预算已达上限（串行）")
            break
        result = _analyze_single(article, claude)
        if not result:
            continue
        _persist_analysis_result(
            article=article,
            result=result,
            claude=claude,
            analysis_repo=analysis_repo,
            demand_repo=demand_repo,
            should_log_usage=False,  # 顺序调用已由 ClaudeClient 内部记录用量
        )
        success_count += 1
    return success_count


def _run_parallel(
    articles: list[Article],
    claude: ClaudeClient,
    analysis_repo: AnalysisRepo,
    demand_repo: DemandRepo,
) -> int:
    max_workers = max(1, min(PHASE2_MAX_WORKERS, len(articles)))
    batch_size = max(max_workers, PHASE2_BATCH_SIZE)
    success_count = 0

    for start in range(0, len(articles), batch_size):
        if _budget_exceeded(claude):
            logger.warning("阶段2提前停止：预算已达上限（并行）")
            break

        batch = articles[start:start + batch_size]
        ordered_results: list[tuple[Article, dict]] = []
        order_index = {id(article): idx for idx, article in enumerate(batch)}

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_map = {
                executor.submit(_analyze_single_with_ephemeral_client, article, claude.default_model): article
                for article in batch
            }
            for future in as_completed(future_map):
                article = future_map[future]
                try:
                    result = future.result()
                except Exception as exc:
                    logger.error("阶段2并行任务异常: article_id=%s error=%s", article.id, exc)
                    continue
                if not result:
                    continue
                ordered_results.append((article, result))

        ordered_results.sort(key=lambda item: order_index.get(id(item[0]), 0))
        for article, result in ordered_results:
            _persist_analysis_result(
                article=article,
                result=result,
                claude=claude,
                analysis_repo=analysis_repo,
                demand_repo=demand_repo,
                should_log_usage=True,  # 并发子客户端不会自动写库，这里补记
            )
            success_count += 1

    return success_count


def _budget_exceeded(claude: ClaudeClient) -> bool:
    if not claude.api_usage_repo:
        return False
    today_cost = claude.api_usage_repo.get_today_cost()
    return today_cost >= DAILY_COST_LIMIT


def _persist_analysis_result(
    article: Article,
    result: dict,
    claude: ClaudeClient,
    analysis_repo: AnalysisRepo,
    demand_repo: DemandRepo,
    should_log_usage: bool,
) -> None:
    model_used = result.get("_model") or claude.default_model

    analysis_repo.create(
        article_id=article.id,
        phase=2,
        summary=result.get("summary", ""),
        insights=json.dumps(result.get("key_insights", [])),
        category=result.get("category", "other"),
        model_used=model_used,
        input_tokens=result.get("_input_tokens", 0),
        output_tokens=result.get("_output_tokens", 0),
        cost=result.get("_cost", 0),
        raw_response=json.dumps(result),
    )

    if should_log_usage and claude.api_usage_repo:
        claude.api_usage_repo.log(
            model=model_used,
            input_tokens=result.get("_input_tokens", 0),
            output_tokens=result.get("_output_tokens", 0),
            cost=result.get("_cost", 0),
            purpose="phase2_deep_analysis",
        )

    for demand_data in result.get("demands", []):
        demand_repo.create(
            article_id=article.id,
            description=demand_data.get("description", ""),
            demand_type=demand_data.get("demand_type", "implicit"),
            audience=demand_data.get("audience", ""),
            commercial_value=demand_data.get("commercial_value", 0),
            solvability=demand_data.get("solvability", 0),
            reasoning=json.dumps({
                "commercial": demand_data.get("commercial_value_reasoning", ""),
                "solvability": demand_data.get("solvability_reasoning", ""),
            }),
        )


def _analyze_single_with_ephemeral_client(article: Article, model: str) -> Optional[dict]:
    worker_claude = ClaudeClient(api_usage_repo=None)
    worker_claude.default_model = model
    return _analyze_single(article, worker_claude)


def _analyze_single(article: Article, claude: ClaudeClient) -> Optional[dict]:
    """对单篇文章做深度分析"""
    prompt = PHASE2_DEEP_ANALYSIS_PROMPT.format(
        title=article.title,
        source=article.source,
        content=(article.content or "")[:3000],
    )

    result = claude.call(prompt, purpose="phase2_deep_analysis")

    if result and result["json"]:
        data = result["json"]
        data["_input_tokens"] = result["input_tokens"]
        data["_output_tokens"] = result["output_tokens"]
        data["_cost"] = result["cost"]
        data["_model"] = result.get("model", claude.default_model)
        return data
    return None
