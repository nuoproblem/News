"""Markdown 知识库文件管理"""

import logging
from pathlib import Path

from backend.config import KNOWLEDGE_BASE_DIR

logger = logging.getLogger(__name__)


def save_daily_report(date_str: str, markdown: str):
    """保存每日报告到知识库"""
    daily_dir = KNOWLEDGE_BASE_DIR / "daily"
    daily_dir.mkdir(parents=True, exist_ok=True)

    filepath = daily_dir / f"{date_str}.md"
    filepath.write_text(markdown, encoding="utf-8")
    logger.info(f"每日报告已保存: {filepath}")
    return filepath


def save_deep_dive(slug: str, markdown: str):
    """保存深度分析报告"""
    deep_dir = KNOWLEDGE_BASE_DIR / "deep_dives"
    deep_dir.mkdir(parents=True, exist_ok=True)

    filepath = deep_dir / f"{slug}.md"
    filepath.write_text(markdown, encoding="utf-8")
    logger.info(f"深度分析已保存: {filepath}")
    return filepath
