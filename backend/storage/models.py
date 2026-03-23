"""数据库模型定义"""

from datetime import datetime, timezone
from sqlalchemy import (
    Column, Integer, String, Text, Float, DateTime, Boolean,
    ForeignKey, Table, create_engine
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

Base = declarative_base()

# 文章-标签多对多关联表
article_tags = Table(
    "article_tags", Base.metadata,
    Column("article_id", Integer, ForeignKey("articles.id"), primary_key=True),
    Column("tag_id", Integer, ForeignKey("tags.id"), primary_key=True),
)


class Article(Base):
    __tablename__ = "articles"

    id = Column(Integer, primary_key=True)
    source = Column(String(50), nullable=False, index=True)
    source_id = Column(String(200))
    url = Column(String(500), unique=True, nullable=False)
    title = Column(String(500), nullable=False)
    content = Column(Text)
    author = Column(String(200))
    score = Column(Integer, default=0)
    comment_count = Column(Integer, default=0)
    published_at = Column(DateTime)
    collected_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    relevance_score = Column(Float)
    is_analyzed = Column(Boolean, default=False)
    metadata_json = Column(Text)

    analyses = relationship("Analysis", back_populates="article")
    demands = relationship("Demand", back_populates="article")
    tags = relationship("Tag", secondary=article_tags, back_populates="articles")


class Analysis(Base):
    __tablename__ = "analyses"

    id = Column(Integer, primary_key=True)
    article_id = Column(Integer, ForeignKey("articles.id"), nullable=False)
    phase = Column(Integer, nullable=False)  # 1=初筛, 2=深度分析
    summary = Column(Text)
    insights = Column(Text)
    category = Column(String(100))
    model_used = Column(String(50))
    input_tokens = Column(Integer, default=0)
    output_tokens = Column(Integer, default=0)
    cost = Column(Float, default=0.0)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    raw_response = Column(Text)

    article = relationship("Article", back_populates="analyses")


class Demand(Base):
    __tablename__ = "demands"

    id = Column(Integer, primary_key=True)
    article_id = Column(Integer, ForeignKey("articles.id"), nullable=False)
    description = Column(Text, nullable=False)
    demand_type = Column(String(50))  # explicit / implicit
    audience = Column(String(200))
    commercial_value = Column(Float)
    solvability = Column(Float)
    reasoning = Column(Text)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    article = relationship("Article", back_populates="demands")


class Tag(Base):
    __tablename__ = "tags"

    id = Column(Integer, primary_key=True)
    name = Column(String(100), unique=True, nullable=False)

    articles = relationship("Article", secondary=article_tags, back_populates="tags")


class DailyReport(Base):
    __tablename__ = "daily_reports"

    id = Column(Integer, primary_key=True)
    date = Column(String(10), unique=True, nullable=False)  # YYYY-MM-DD
    top_stories = Column(Text)
    trends = Column(Text)
    top_demands = Column(Text)
    full_markdown = Column(Text)
    article_count = Column(Integer, default=0)
    analyzed_count = Column(Integer, default=0)
    total_cost = Column(Float, default=0.0)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class ApiUsageLog(Base):
    __tablename__ = "api_usage_log"

    id = Column(Integer, primary_key=True)
    model = Column(String(50), nullable=False)
    input_tokens = Column(Integer, default=0)
    output_tokens = Column(Integer, default=0)
    cost = Column(Float, default=0.0)
    purpose = Column(String(100))
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


def init_db(db_path: str) -> sessionmaker:
    """初始化数据库，返回 Session 工厂"""
    engine = create_engine(f"sqlite:///{db_path}", echo=False)
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)
