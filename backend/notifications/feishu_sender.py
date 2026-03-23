"""飞书推送（通过 OpenClaw 链路）"""

import json
import logging
import re
import subprocess
from pathlib import Path
from typing import Optional

from backend.analysis.translator import generate_story_deep_dive_markdown
from backend.config import (
    FEISHU_AUTO_DISCOVER_TARGET,
    FEISHU_AGENT_DELIVER_FALLBACK,
    FEISHU_AGENT_TIMEOUT_SECONDS,
    FEISHU_DOC_LINK_CONTENT_MAX_CHARS,
    FEISHU_DOC_LINK_ENABLED,
    FEISHU_DOC_LINK_TIMEOUT_SECONDS,
    FEISHU_DRY_RUN,
    FEISHU_MESSAGE_MAX_CHARS,
    FEISHU_PUSH_ENABLED,
    FEISHU_TARGET,
)

logger = logging.getLogger(__name__)


def send_daily_report_feishu(
    date_str: str,
    synthesis: Optional[dict],
    markdown: str,
    report_path: Path,
    total_cost: float,
    dry_run: Optional[bool] = None,
) -> bool:
    """发送飞书推送，使用 OpenClaw 已配置链路。"""
    if not FEISHU_PUSH_ENABLED:
        logger.info("飞书推送已关闭（FEISHU_PUSH_ENABLED=false）")
        return False

    effective_dry_run = FEISHU_DRY_RUN if dry_run is None else dry_run
    target = _resolve_target()
    if not target:
        logger.warning("飞书推送跳过：未找到可用目标（请配置 FEISHU_TARGET 或确保 OpenClaw directory 可发现联系人）")
        return False

    doc_url = None
    if not effective_dry_run and FEISHU_DOC_LINK_ENABLED:
        doc_url = _publish_report_doc_via_openclaw(
            target=target,
            date_str=date_str,
            markdown=markdown,
        )

    message = _build_message(date_str, synthesis, markdown, report_path, total_cost, doc_url)
    command = [
        "openclaw",
        "message",
        "send",
        "--channel",
        "feishu",
        "--target",
        target,
        "--message",
        message,
    ]
    if effective_dry_run:
        command.append("--dry-run")

    try:
        proc = subprocess.run(
            command,
            check=False,
            capture_output=True,
            text=True,
        )
        output = (proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")
        if proc.returncode == 0:
            logger.info("飞书推送成功: target=%s dry_run=%s", target, effective_dry_run)
            logger.debug("飞书推送输出: %s", output.strip())
            return True
        if (
            not effective_dry_run
            and FEISHU_AGENT_DELIVER_FALLBACK
            and _should_try_agent_deliver_fallback(output)
        ):
            logger.warning("飞书 message send 不可用，尝试 agent chat 兜底发送")
            fallback_ok = _send_via_agent_chat(target=target, message=message)
            if fallback_ok:
                return True
        logger.error("飞书推送失败: code=%s output=%s", proc.returncode, output.strip())
        return False
    except Exception as exc:
        logger.error("飞书推送异常: %s", exc, exc_info=True)
        return False


def _resolve_target() -> Optional[str]:
    if FEISHU_TARGET:
        return FEISHU_TARGET.strip()
    if not FEISHU_AUTO_DISCOVER_TARGET:
        return None

    peer_target = _discover_first_peer_target()
    if peer_target:
        logger.info("飞书目标自动发现成功: %s", peer_target)
        return peer_target

    group_target = _discover_first_group_target()
    if group_target:
        logger.info("飞书群目标自动发现成功: %s", group_target)
        return group_target

    return None


def _discover_first_peer_target() -> Optional[str]:
    data = _run_directory_json(["openclaw", "directory", "peers", "list", "--channel", "feishu", "--limit", "1", "--json"])
    if not isinstance(data, list) or not data:
        return None
    first = data[0]
    if not isinstance(first, dict):
        return None
    peer_id = (first.get("id") or "").strip()
    if not peer_id:
        return None
    if peer_id.startswith("user:") or peer_id.startswith("chat:"):
        return peer_id
    return f"user:{peer_id}"


def _discover_first_group_target() -> Optional[str]:
    data = _run_directory_json(["openclaw", "directory", "groups", "list", "--channel", "feishu", "--limit", "1", "--json"])
    if not isinstance(data, list) or not data:
        return None
    first = data[0]
    if not isinstance(first, dict):
        return None
    group_id = (first.get("id") or "").strip()
    if not group_id:
        return None
    if group_id.startswith("chat:") or group_id.startswith("user:"):
        return group_id
    return f"chat:{group_id}"


def _run_directory_json(command: list[str]):
    try:
        proc = subprocess.run(
            command,
            check=False,
            capture_output=True,
            text=True,
        )
    except Exception:
        return None

    if proc.returncode != 0:
        return None

    return _extract_first_json((proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else ""))


def _extract_first_json(raw_text: str):
    decoder = json.JSONDecoder()
    for idx, ch in enumerate(raw_text):
        if ch not in ("[", "{"):
            continue
        snippet = raw_text[idx:]
        try:
            parsed, _end = decoder.raw_decode(snippet)
            return parsed
        except json.JSONDecodeError:
            continue
    return None


def _build_message(
    date_str: str,
    synthesis: Optional[dict],
    markdown: str,
    report_path: Path,
    total_cost: float,
    doc_url: Optional[str],
) -> str:
    lines = [
        f"AI资讯简报 {date_str}",
    ]

    summary = _extract_chinese_summary(markdown=markdown, synthesis=synthesis)
    if summary:
        lines.append("")
        lines.append("中文摘要:")
        lines.append(summary[:300])

    stories = _get_top_stories(synthesis)
    if stories:
        lines.append("")
        lines.append("头条故事:")
        for idx, story in enumerate(stories[:5], 1):
            title = story.get("title", "N/A")
            lines.append(f"{idx}. {title}")
            takeaway = (story.get("key_takeaway") or story.get("summary") or story.get("why_important") or "").strip()
            if takeaway:
                lines.append(f"   核心提炼: {takeaway}")
            if story.get("url"):
                lines.append(f"   原文: {story['url']}")
            if story.get("deep_dive_doc_url"):
                lines.append(f"   详解: {story['deep_dive_doc_url']}")

    lines.append("")
    if doc_url:
        lines.append(f"飞书文档（全文）: {doc_url}")
    else:
        lines.append("飞书文档（全文）: 暂不可用（请先完成飞书 OAuth 授权）")

    text = "\n".join(lines).strip()
    if len(text) > FEISHU_MESSAGE_MAX_CHARS:
        return text[:FEISHU_MESSAGE_MAX_CHARS - 3] + "..."
    return text


def _should_try_agent_deliver_fallback(output: str) -> bool:
    text = (output or "").lower()
    patterns = [
        "appid and appsecret are required",
        "no feishu accounts configured",
        "账号 default 配置不完整",
        "larkclient[default]: appid and appsecret are required",
    ]
    return any(pattern in text for pattern in patterns)


def _send_via_agent_chat(target: str, message: str) -> bool:
    relay_prompt = (
        "你是消息转发器。请严格逐字输出 <payload> 标签内文本，不要添加任何前后缀或解释。\n"
        "<payload>\n"
        f"{message}\n"
        "</payload>"
    )
    command = [
        "openclaw",
        "agent",
        "--agent",
        "main",
        "--message",
        relay_prompt,
        "--deliver",
        "--reply-channel",
        "feishu",
        "--reply-to",
        target,
        "--thinking",
        "off",
        "--timeout",
        str(FEISHU_AGENT_TIMEOUT_SECONDS),
        "--json",
    ]
    try:
        proc = subprocess.run(
            command,
            check=False,
            capture_output=True,
            text=True,
        )
        output = (proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")
        if proc.returncode != 0:
            logger.error("飞书 agent chat 兜底失败: code=%s output=%s", proc.returncode, output.strip())
            return False
        parsed = _extract_first_json(output)
        if isinstance(parsed, dict) and str(parsed.get("status", "")).lower() == "ok":
            logger.info("飞书推送成功（agent chat 兜底）: target=%s", target)
            return True
        logger.error("飞书 agent chat 返回非成功状态: output=%s", output.strip())
        return False
    except Exception as exc:
        logger.error("飞书 agent chat 兜底异常: %s", exc, exc_info=True)
        return False


def _extract_chinese_summary(markdown: str, synthesis: Optional[dict]) -> str:
    if synthesis:
        summary = (synthesis.get("executive_summary") or "").strip()
        if summary:
            return summary
    section = _extract_markdown_section(markdown, heading="## 执行摘要")
    if not section:
        section = _extract_markdown_section(markdown, heading="## 今日摘要")
    if section:
        compact = " ".join(line.strip() for line in section.splitlines() if line.strip())
        if compact:
            return compact
    return ""


def _extract_markdown_section(markdown: str, heading: str) -> str:
    lines = markdown.splitlines()
    in_section = False
    captured: list[str] = []
    for line in lines:
        stripped = line.strip()
        if stripped == heading:
            in_section = True
            continue
        if in_section and stripped.startswith("## "):
            break
        if in_section:
            captured.append(line)
    return "\n".join(captured).strip()


def _publish_report_doc_via_openclaw(target: str, date_str: str, markdown: str) -> Optional[str]:
    return _publish_markdown_doc_via_openclaw(
        target=target,
        doc_title=f"AI资讯简报 {date_str}",
        markdown=markdown,
    )


def _publish_markdown_doc_via_openclaw(target: str, doc_title: str, markdown: str) -> Optional[str]:
    doc_content = markdown[:FEISHU_DOC_LINK_CONTENT_MAX_CHARS]
    relay_prompt = (
        "你是飞书文档发布助手。请调用 feishu_create_doc 工具创建文档。\n"
        "要求：\n"
        "1) 标题使用给定 title。\n"
        "2) 内容使用给定 content。\n"
        "3) 最终仅返回 JSON，格式为：{\"status\":\"ok\",\"url\":\"<doc_url>\"}。\n"
        "4) 若权限不足或未授权，返回 JSON：{\"status\":\"auth_required\",\"message\":\"...\"}。\n\n"
        f"title: {doc_title}\n"
        "content:\n"
        "<content>\n"
        f"{doc_content}\n"
        "</content>"
    )
    command = [
        "openclaw",
        "agent",
        "--channel",
        "feishu",
        "--to",
        target,
        "--message",
        relay_prompt,
        "--timeout",
        str(FEISHU_DOC_LINK_TIMEOUT_SECONDS),
        "--json",
    ]
    try:
        proc = subprocess.run(
            command,
            check=False,
            capture_output=True,
            text=True,
        )
        output = (proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")
        if proc.returncode != 0:
            logger.error("飞书文档创建失败: code=%s output=%s", proc.returncode, output.strip())
            return None

        outer = _extract_first_json(output)
        payload_text = _extract_agent_payload_text(outer)
        if not payload_text:
            logger.warning("飞书文档创建返回空响应")
            return None

        payload_json = _extract_first_json(payload_text)
        if isinstance(payload_json, dict):
            status = str(payload_json.get("status", "")).strip().lower()
            if status == "ok":
                url = str(payload_json.get("url", "")).strip()
                if url:
                    logger.info("飞书文档创建成功: %s", url)
                    return url
            if status == "auth_required":
                logger.warning("飞书文档创建需要 OAuth 授权: %s", payload_json.get("message", ""))
                return None

        url_match = re.search(r"https?://[^\s)>]+", payload_text)
        if url_match:
            url = url_match.group(0)
            logger.info("飞书文档链接提取成功: %s", url)
            return url

        if "oauth" in payload_text.lower() or "授权" in payload_text:
            logger.warning("飞书文档创建需要 OAuth 授权: %s", payload_text.strip())
            return None
        logger.warning("飞书文档创建返回无法识别: %s", payload_text.strip())
        return None
    except Exception as exc:
        logger.error("飞书文档创建异常: %s", exc, exc_info=True)
        return None


def prepare_story_deep_dive_docs(
    date_str: str,
    synthesis: Optional[dict],
    articles: list,
    claude,
    dry_run: Optional[bool] = None,
) -> dict:
    """为头条故事生成单独飞书详解文档，并把链接回写到 synthesis。"""
    if not synthesis:
        return {"story_docs": []}

    effective_dry_run = FEISHU_DRY_RUN if dry_run is None else dry_run
    stories = _get_top_stories(synthesis)
    if not stories:
        return {"story_docs": []}

    target = _resolve_target()
    if not target or effective_dry_run or not FEISHU_DOC_LINK_ENABLED:
        return {"story_docs": []}

    created = []
    for story in stories[:5]:
        article = _find_matching_article_for_story(story, articles)
        if article:
            story.setdefault("source", getattr(article, "source", ""))
            story.setdefault("summary", _best_story_summary(article, story))
            story.setdefault("article_excerpt", ((getattr(article, "content", "") or "")[:2000]))
        story_markdown = generate_story_deep_dive_markdown(story=story, claude=claude, date_str=date_str)
        doc_url = _publish_markdown_doc_via_openclaw(
            target=target,
            doc_title=f"头条详解｜{story.get('title', 'AI资讯')}",
            markdown=story_markdown,
        )
        if doc_url:
            story["deep_dive_doc_url"] = doc_url
            created.append({
                "title": story.get("title", ""),
                "url": story.get("url", ""),
                "deep_dive_doc_url": doc_url,
            })
    return {"story_docs": created}


def _get_top_stories(synthesis: Optional[dict]) -> list[dict]:
    if not synthesis:
        return []
    stories = synthesis.get("top_stories") or synthesis.get("supporting_stories") or synthesis.get("top_5_stories") or []
    return [item for item in stories if isinstance(item, dict)]


def _find_matching_article_for_story(story: dict, articles: list):
    url = (story.get("url") or "").strip()
    title = (story.get("title") or "").strip()
    for article in articles:
        if url and getattr(article, "url", "") == url:
            return article
    for article in articles:
        if title and getattr(article, "title", "") == title:
            return article
    return None


def _best_story_summary(article, story: dict) -> str:
    if story.get("summary"):
        return story["summary"]
    analyses = getattr(article, "analyses", []) or []
    for analysis in analyses:
        if getattr(analysis, "phase", None) == 2 and getattr(analysis, "summary", ""):
            return analysis.summary
    for analysis in analyses:
        if getattr(analysis, "phase", None) == 1 and getattr(analysis, "summary", ""):
            return analysis.summary
    return (getattr(article, "content", "") or "")[:300]


def _extract_agent_payload_text(outer: object) -> str:
    if not isinstance(outer, dict):
        return ""
    result = outer.get("result")
    if not isinstance(result, dict):
        return ""
    payloads = result.get("payloads")
    if not isinstance(payloads, list) or not payloads:
        return ""
    first = payloads[0]
    if not isinstance(first, dict):
        return ""
    return str(first.get("text", "") or "").strip()
