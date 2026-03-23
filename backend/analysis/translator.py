"""阶段4：完整报告统一翻译（英 -> 中）"""

import logging
from typing import Optional

from backend.config import TRANSLATE_FULL_REPORT_TO_ZH
from .claude_client import ClaudeClient
from .prompts import PHASE4_FULL_TRANSLATION_PROMPT, PHASE4_STORY_DEEP_DIVE_PROMPT

logger = logging.getLogger(__name__)


def translate_full_report(markdown_text: str, claude: ClaudeClient) -> str:
    """统一润色整份报告为自然中文，失败时回退原文"""
    if not markdown_text.strip():
        return markdown_text
    if not TRANSLATE_FULL_REPORT_TO_ZH:
        return markdown_text

    prompt = PHASE4_FULL_TRANSLATION_PROMPT.format(markdown_text=markdown_text[:25000])
    result = claude.call(
        prompt=prompt,
        max_tokens=6144,
        purpose="phase4_full_translation",
    )
    translated = _extract_translated_text(result)
    if translated:
        return translated

    logger.warning("阶段4翻译失败，回退英文原文")
    return markdown_text


def generate_story_deep_dive_markdown(story: dict, claude: ClaudeClient, date_str: str) -> str:
    """为单条头条生成中文详解文档。失败时返回一个最小可用 markdown。"""
    prompt = PHASE4_STORY_DEEP_DIVE_PROMPT.format(
        date=date_str,
        title=story.get("title", ""),
        source=story.get("source", ""),
        url=story.get("url", ""),
        why_important=story.get("why_important", ""),
        summary=story.get("summary", ""),
        article_excerpt=(story.get("article_excerpt", "") or "")[:6000],
    )
    result = claude.call(
        prompt=prompt,
        max_tokens=4096,
        purpose="phase4_story_deep_dive",
    )
    generated = _extract_translated_text(result)
    if generated:
        return generated

    return (
        f"# {story.get('title', '头条故事')}\n\n"
        "## 原文信息\n"
        f"- 来源: {story.get('source', '')}\n"
        f"- 原文链接: {story.get('url', '')}\n\n"
        "## 中文详解\n"
        f"{story.get('summary', '')}\n\n"
        "## 关键信号\n"
        f"- {story.get('why_important', '')}\n"
    )


def _extract_translated_text(result: Optional[dict]) -> Optional[str]:
    if not result:
        return None
    text = (result.get("text") or "").strip()
    if not text:
        return None
    return text
