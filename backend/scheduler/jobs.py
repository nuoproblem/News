"""每日流水线编排"""

import asyncio
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

# 确保项目根目录在 sys.path
project_root = Path(__file__).parent.parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from backend.config import DATABASE_PATH
from backend.storage.models import init_db
from backend.storage.repositories import (
    ArticleRepo, AnalysisRepo, DemandRepo, DailyReportRepo, ApiUsageRepo,
)
from backend.collectors.registry import get_all_collectors
from backend.analysis.claude_client import ClaudeClient
from backend.analysis.summarizer import screen_articles
from backend.analysis.demand_extractor import deep_analyze_articles
from backend.analysis.value_scorer import daily_synthesis
from backend.analysis.translator import translate_full_report
from backend.outputs.daily_digest import generate_daily_digest
from backend.outputs.markdown_kb import save_daily_report
from backend.outputs.review_packet import save_review_packet
from backend.notifications.email_sender import (
    build_daily_report_email_preview,
    send_daily_report_email,
)
from backend.notifications.feishu_sender import send_daily_report_feishu
from backend.notifications.feishu_sender import prepare_story_deep_dive_docs

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


async def run_collection():
    """步骤1: 从所有信息源采集数据"""
    collectors = get_all_collectors()
    all_articles = []

    for collector in collectors:
        try:
            logger.info(f"开始采集: {collector.name}")
            articles = await collector.collect()
            all_articles.extend(articles)
            logger.info(f"{collector.name} 采集完成: {len(articles)} 篇")
        except Exception as e:
            logger.error(f"{collector.name} 采集失败: {e}")

    return all_articles


def run_processing(raw_articles, article_repo: ArticleRepo):
    """步骤2: 质量守卫 + 标准化 + 去重 + 存库"""
    from backend.processing.normalizer import normalize_batch
    from backend.processing.deduplicator import deduplicate_articles
    from backend.processing.source_quality_guard import apply_source_quality_guard

    quality_guarded = apply_source_quality_guard(raw_articles)
    normalized = normalize_batch(quality_guarded)
    unique = deduplicate_articles(normalized)
    saved = article_repo.bulk_create(unique)
    logger.info(
        "处理完成: 采集 %s → 质控 %s → 标准化 %s → 去重 %s → 新增入库 %s",
        len(raw_articles),
        len(quality_guarded),
        len(normalized),
        len(unique),
        len(saved),
    )
    return saved


def run_analysis(session, claude: ClaudeClient):
    """步骤3: AI 三阶段分析"""
    article_repo = ArticleRepo(session)
    analysis_repo = AnalysisRepo(session)
    demand_repo = DemandRepo(session)

    # 获取未分析的文章
    unanalyzed = article_repo.get_unanalyzed(limit=50)
    if not unanalyzed:
        logger.info("没有待分析的文章")
        return [], []

    logger.info(f"开始分析 {len(unanalyzed)} 篇文章")

    # 阶段1: 初筛
    high_relevance = screen_articles(unanalyzed, claude, analysis_repo, article_repo)

    # 阶段2: 深度分析
    if high_relevance:
        deep_analyze_articles(high_relevance, claude, analysis_repo, demand_repo)

    # 获取今日需求
    demands = demand_repo.get_today_demands()

    return high_relevance, demands


def run_output(session, articles, demands, claude: ClaudeClient, total_cost: float):
    """步骤4: 生成报告和知识库"""
    report_repo = DailyReportRepo(session)
    date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    # 阶段3: 每日综合
    synthesis = daily_synthesis(articles, demands, claude, date_str)
    doc_metadata = prepare_story_deep_dive_docs(
        date_str=date_str,
        synthesis=synthesis,
        articles=articles,
        claude=claude,
    )

    # 生成 Markdown 报告
    markdown_en = generate_daily_digest(date_str, articles, demands, synthesis, total_cost, report_repo)
    markdown_zh = translate_full_report(markdown_en, claude)

    if markdown_zh != markdown_en:
        report_repo.upsert(date_str, full_markdown=markdown_zh)
        logger.info("阶段4翻译完成: 英文报告已统一翻译为中文")

    # 保存到知识库
    filepath = save_daily_report(date_str, markdown_zh)
    logger.info(f"每日报告已生成: {filepath}")

    email_preview = build_daily_report_email_preview(
        date_str=date_str,
        synthesis=synthesis,
        markdown=markdown_zh,
        report_path=filepath,
        total_cost=total_cost,
    )
    review_dir = save_review_packet(
        date_str=date_str,
        markdown=markdown_zh,
        email_preview=email_preview,
        extra_metadata=doc_metadata,
    )
    logger.info("审阅产物已保存: %s", review_dir)

    send_daily_report_email(
        date_str=date_str,
        synthesis=synthesis,
        markdown=markdown_zh,
        report_path=filepath,
        total_cost=total_cost,
    )
    send_daily_report_feishu(
        date_str=date_str,
        synthesis=synthesis,
        markdown=markdown_zh,
        report_path=filepath,
        total_cost=total_cost,
    )

    return markdown_zh


async def run_daily_pipeline():
    """运行完整的每日流水线"""
    logger.info("=" * 60)
    logger.info("每日采集分析流水线启动")
    logger.info("=" * 60)

    # 初始化数据库
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    SessionFactory = init_db(str(DATABASE_PATH))
    session = SessionFactory()

    try:
        api_usage_repo = ApiUsageRepo(session)
        claude = ClaudeClient(api_usage_repo=api_usage_repo)

        # 步骤1: 采集
        logger.info("📥 步骤1: 数据采集")
        raw_articles = await run_collection()
        if not raw_articles:
            logger.warning("未采集到任何文章，流水线结束")
            return

        # 步骤2: 处理
        logger.info("⚙️ 步骤2: 数据处理")
        article_repo = ArticleRepo(session)
        saved_articles = run_processing(raw_articles, article_repo)

        # 步骤3: 分析
        logger.info("🧠 步骤3: AI 分析")
        analyzed_articles, demands = run_analysis(session, claude)

        # 步骤4: 输出
        logger.info("📊 步骤4: 生成报告")
        # 获取所有今日文章（包括之前入库的）
        all_today = article_repo.get_analyzed_today()
        today_demands = DemandRepo(session).get_today_demands()
        total_cost = api_usage_repo.get_today_cost()

        markdown = run_output(session, all_today, today_demands, claude, total_cost)

        logger.info("=" * 60)
        logger.info(f"流水线完成! 采集 {len(raw_articles)} 篇, 分析 {len(analyzed_articles)} 篇, 提取 {len(demands)} 个需求, 花费 ${total_cost:.4f}")
        logger.info("=" * 60)

    except Exception as e:
        logger.error(f"流水线执行失败: {e}", exc_info=True)
    finally:
        session.close()


def main():
    """入口点：手动触发或定时调用"""
    asyncio.run(run_daily_pipeline())


if __name__ == "__main__":
    main()
