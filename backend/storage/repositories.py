"""数据库 CRUD 操作"""

from datetime import datetime, timezone, timedelta
from typing import Optional
from sqlalchemy.orm import Session

from .models import Article, Analysis, Demand, Tag, DailyReport, ApiUsageLog


class ArticleRepo:
    def __init__(self, session: Session):
        self.session = session

    def exists_by_url(self, url: str) -> bool:
        return self.session.query(Article).filter_by(url=url).first() is not None

    def create(self, **kwargs) -> Article:
        article = Article(**kwargs)
        self.session.add(article)
        self.session.commit()
        return article

    def bulk_create(self, articles_data: list[dict]) -> list[Article]:
        articles = []
        for data in articles_data:
            if not self.exists_by_url(data["url"]):
                article = Article(**data)
                self.session.add(article)
                articles.append(article)
        self.session.commit()
        return articles

    def get_unanalyzed(self, limit: int = 50) -> list[Article]:
        return (
            self.session.query(Article)
            .filter_by(is_analyzed=False)
            .order_by(Article.score.desc())
            .limit(limit)
            .all()
        )

    def get_today_articles(self) -> list[Article]:
        today = datetime.now(timezone.utc).date()
        return (
            self.session.query(Article)
            .filter(Article.collected_at >= datetime(today.year, today.month, today.day, tzinfo=timezone.utc))
            .all()
        )

    def get_analyzed_today(self) -> list[Article]:
        today = datetime.now(timezone.utc).date()
        return (
            self.session.query(Article)
            .filter(
                Article.collected_at >= datetime(today.year, today.month, today.day, tzinfo=timezone.utc),
                Article.is_analyzed == True,
            )
            .order_by(Article.relevance_score.desc())
            .all()
        )

    def mark_analyzed(self, article_id: int, relevance_score: float):
        article = self.session.query(Article).get(article_id)
        if article:
            article.is_analyzed = True
            article.relevance_score = relevance_score
            self.session.commit()


class AnalysisRepo:
    def __init__(self, session: Session):
        self.session = session

    def create(self, **kwargs) -> Analysis:
        analysis = Analysis(**kwargs)
        self.session.add(analysis)
        self.session.commit()
        return analysis

    def get_by_article(self, article_id: int, phase: int = None) -> list[Analysis]:
        q = self.session.query(Analysis).filter_by(article_id=article_id)
        if phase:
            q = q.filter_by(phase=phase)
        return q.all()


class DemandRepo:
    def __init__(self, session: Session):
        self.session = session

    def create(self, **kwargs) -> Demand:
        demand = Demand(**kwargs)
        self.session.add(demand)
        self.session.commit()
        return demand

    def bulk_create(self, demands_data: list[dict]) -> list[Demand]:
        demands = []
        for data in demands_data:
            demand = Demand(**data)
            self.session.add(demand)
            demands.append(demand)
        self.session.commit()
        return demands

    def get_top_demands(self, limit: int = 10) -> list[Demand]:
        return (
            self.session.query(Demand)
            .order_by(
                (Demand.commercial_value + Demand.solvability).desc()
            )
            .limit(limit)
            .all()
        )

    def get_today_demands(self) -> list[Demand]:
        today = datetime.now(timezone.utc).date()
        return (
            self.session.query(Demand)
            .filter(Demand.created_at >= datetime(today.year, today.month, today.day, tzinfo=timezone.utc))
            .order_by(Demand.commercial_value.desc())
            .all()
        )


class DailyReportRepo:
    def __init__(self, session: Session):
        self.session = session

    def create(self, **kwargs) -> DailyReport:
        report = DailyReport(**kwargs)
        self.session.add(report)
        self.session.commit()
        return report

    def get_by_date(self, date_str: str) -> Optional[DailyReport]:
        return self.session.query(DailyReport).filter_by(date=date_str).first()

    def upsert(self, date_str: str, **kwargs) -> DailyReport:
        report = self.get_by_date(date_str)
        if report:
            for k, v in kwargs.items():
                setattr(report, k, v)
            self.session.commit()
        else:
            report = self.create(date=date_str, **kwargs)
        return report


class ApiUsageRepo:
    def __init__(self, session: Session):
        self.session = session

    def log(self, model: str, input_tokens: int, output_tokens: int, cost: float, purpose: str):
        entry = ApiUsageLog(
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost=cost,
            purpose=purpose,
        )
        self.session.add(entry)
        self.session.commit()

    def get_today_cost(self) -> float:
        today = datetime.now(timezone.utc).date()
        result = self.session.query(ApiUsageLog).filter(
            ApiUsageLog.created_at >= datetime(today.year, today.month, today.day, tzinfo=timezone.utc)
        ).all()
        return sum(r.cost for r in result)
