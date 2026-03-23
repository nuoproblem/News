"""采集器注册表"""

from .base import BaseCollector
from .hackernews import HackerNewsCollector
from .arxiv_collector import ArxivCollector
from .github_collector import GitHubCollector
from .github_issue_collector import GitHubIssueCollector
from .reddit_collector import RedditCollector
from .rss_collector import RssCollector

# 所有可用采集器
COLLECTORS: dict[str, type[BaseCollector]] = {
    "hackernews": HackerNewsCollector,
    "arxiv": ArxivCollector,
    "github": GitHubCollector,
    "github_issues": GitHubIssueCollector,
    "reddit": RedditCollector,
    "rss": RssCollector,
}


def get_all_collectors() -> list[BaseCollector]:
    """返回所有采集器实例"""
    return [cls() for cls in COLLECTORS.values()]


def get_collector(name: str) -> BaseCollector:
    """按名称获取采集器实例"""
    cls = COLLECTORS.get(name)
    if not cls:
        raise ValueError(f"未知采集器: {name}，可用: {list(COLLECTORS.keys())}")
    return cls()
