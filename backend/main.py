"""FastAPI 入口"""

import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional
from zoneinfo import ZoneInfo

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from backend.config import (
    DATABASE_PATH,
    LOG_LEVEL,
    SCHEDULER_DAILY_HOUR,
    SCHEDULER_DAILY_MINUTE,
    SCHEDULER_ENABLED,
    SCHEDULER_TIMEZONE,
)
from backend.storage.models import init_db

logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger(__name__)

# 全局 Session 工厂
SessionFactory = None
pipeline_lock: Optional[asyncio.Lock] = None
job_scheduler: Optional[AsyncIOScheduler] = None


async def _trigger_pipeline_once(trigger: str):
    """触发单次流水线，防止重入。"""
    global pipeline_lock
    if pipeline_lock is None:
        pipeline_lock = asyncio.Lock()

    if pipeline_lock.locked():
        logger.warning("流水线触发被跳过：已有任务运行中（trigger=%s）", trigger)
        return

    async with pipeline_lock:
        logger.info("流水线触发开始: trigger=%s", trigger)
        from backend.scheduler.jobs import run_daily_pipeline
        await run_daily_pipeline()
        logger.info("流水线触发结束: trigger=%s", trigger)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global SessionFactory, pipeline_lock, job_scheduler
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    SessionFactory = init_db(str(DATABASE_PATH))
    pipeline_lock = asyncio.Lock()

    if SCHEDULER_ENABLED:
        tz = ZoneInfo(SCHEDULER_TIMEZONE)
        job_scheduler = AsyncIOScheduler(timezone=tz)
        job_scheduler.add_job(
            _trigger_pipeline_once,
            trigger=CronTrigger(
                hour=SCHEDULER_DAILY_HOUR,
                minute=SCHEDULER_DAILY_MINUTE,
                timezone=tz,
            ),
            args=["cron_daily_9am_bjt"],
            id="daily_pipeline_bjt_9am",
            replace_existing=True,
            coalesce=True,
            max_instances=1,
            misfire_grace_time=1800,
        )
        job_scheduler.start()
        logger.info(
            "定时任务已启动：每天 %02d:%02d (%s)",
            SCHEDULER_DAILY_HOUR,
            SCHEDULER_DAILY_MINUTE,
            SCHEDULER_TIMEZONE,
        )

    yield
    if job_scheduler:
        job_scheduler.shutdown(wait=False)


app = FastAPI(title="AI Intelligence System", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_session():
    session = SessionFactory()
    try:
        yield session
    finally:
        session.close()


# --- API Routes ---

@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/articles")
def list_articles(
    source: str = None,
    min_relevance: float = None,
    limit: int = 50,
    session: Session = Depends(get_session),
):
    from backend.storage.models import Article
    q = session.query(Article).order_by(Article.collected_at.desc())
    if source:
        q = q.filter(Article.source == source)
    if min_relevance:
        q = q.filter(Article.relevance_score >= min_relevance)
    articles = q.limit(limit).all()
    return [
        {
            "id": a.id,
            "title": a.title,
            "url": a.url,
            "source": a.source,
            "score": a.score,
            "relevance_score": a.relevance_score,
            "published_at": a.published_at.isoformat() if a.published_at else None,
            "collected_at": a.collected_at.isoformat() if a.collected_at else None,
            "is_analyzed": a.is_analyzed,
        }
        for a in articles
    ]


@app.get("/api/demands")
def list_demands(limit: int = 20, session: Session = Depends(get_session)):
    from backend.storage.repositories import DemandRepo
    demands = DemandRepo(session).get_top_demands(limit)
    return [
        {
            "id": d.id,
            "description": d.description,
            "demand_type": d.demand_type,
            "audience": d.audience,
            "commercial_value": d.commercial_value,
            "solvability": d.solvability,
            "article_id": d.article_id,
        }
        for d in demands
    ]


@app.get("/api/reports/{date_str}")
def get_report(date_str: str, session: Session = Depends(get_session)):
    from backend.storage.repositories import DailyReportRepo
    report = DailyReportRepo(session).get_by_date(date_str)
    if not report:
        return {"error": "Report not found"}
    return {
        "date": report.date,
        "article_count": report.article_count,
        "analyzed_count": report.analyzed_count,
        "total_cost": report.total_cost,
        "full_markdown": report.full_markdown,
    }


@app.post("/api/pipeline/run")
async def trigger_pipeline():
    """手动触发采集分析流水线"""
    asyncio.create_task(_trigger_pipeline_once("manual_api"))
    return {"status": "pipeline started"}


@app.get("/api/stats")
def get_stats(session: Session = Depends(get_session)):
    from backend.storage.models import Article, Demand
    from backend.storage.repositories import ApiUsageRepo
    total_articles = session.query(Article).count()
    analyzed_articles = session.query(Article).filter(Article.is_analyzed == True).count()
    total_demands = session.query(Demand).count()
    today_cost = ApiUsageRepo(session).get_today_cost()
    return {
        "total_articles": total_articles,
        "analyzed_articles": analyzed_articles,
        "total_demands": total_demands,
        "today_cost": today_cost,
    }
