"""邮件推送"""

import logging
import smtplib
import ssl
from email.message import EmailMessage
from pathlib import Path
from typing import Iterable, Optional

from backend.config import (
    EMAIL_DRY_RUN,
    EMAIL_FROM,
    EMAIL_SUBJECT_PREFIX,
    EMAIL_TO,
    SMTP_HOST,
    SMTP_PASSWORD,
    SMTP_PORT,
    SMTP_TIMEOUT,
    SMTP_USE_SSL,
    SMTP_USE_TLS,
    SMTP_USER,
)

logger = logging.getLogger(__name__)
DEFAULT_EXCERPT_LIMIT = 1200
PREVIEW_RECIPIENT = "preview@example.com"


def send_daily_report_email(
    date_str: str,
    synthesis: Optional[dict],
    markdown: str,
    report_path: Path,
    total_cost: float,
    dry_run: Optional[bool] = None,
) -> bool:
    """发送每日报告邮件；配置不齐全或 dry-run 时优雅跳过。"""
    dry_run = EMAIL_DRY_RUN if dry_run is None else dry_run
    recipients = _recipients()

    if dry_run:
        preview = build_daily_report_email_preview(
            date_str,
            synthesis,
            markdown,
            report_path,
            total_cost,
            recipients=recipients or [PREVIEW_RECIPIENT],
        )
        logger.info(
            "邮件推送 dry-run: subject=%s to=%s\n%s",
            preview["subject"],
            preview["to"],
            preview["body"][:1200],
        )
        return True

    if not _is_configured():
        logger.info("邮件推送跳过: SMTP/收件人配置不完整")
        return False

    message = _build_message(
        date_str,
        synthesis,
        markdown,
        report_path,
        total_cost,
        recipients=recipients,
    )

    context = ssl.create_default_context()
    try:
        if SMTP_USE_SSL:
            smtp = smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=SMTP_TIMEOUT, context=context)
        else:
            smtp = smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=SMTP_TIMEOUT)

        with smtp as server:
            server.ehlo()
            if SMTP_USE_TLS and not SMTP_USE_SSL:
                server.starttls(context=context)
                server.ehlo()
            if SMTP_USER and SMTP_PASSWORD:
                server.login(SMTP_USER, SMTP_PASSWORD)
            server.send_message(message)

        logger.info("邮件推送成功: to=%s subject=%s", message["To"], message["Subject"])
        return True
    except Exception as exc:
        logger.error("邮件推送失败: %s", exc, exc_info=True)
        return False


def _is_configured() -> bool:
    return bool(SMTP_HOST and SMTP_PORT and SMTP_USER and SMTP_PASSWORD and _recipients())


def _recipients() -> list[str]:
    return [item.strip() for item in EMAIL_TO.split(",") if item.strip()]


def _sender() -> str:
    return EMAIL_FROM or SMTP_USER or "idea_generator@localhost"


def _build_message(
    date_str: str,
    synthesis: Optional[dict],
    markdown: str,
    report_path: Path,
    total_cost: float,
    recipients: Iterable[str],
) -> EmailMessage:
    message = EmailMessage()
    message["Subject"] = f"{EMAIL_SUBJECT_PREFIX} {date_str}"
    message["From"] = _sender()
    message["To"] = ", ".join(recipients)

    executive_summary = _get_executive_summary(synthesis)
    top_stories = _get_top_stories(synthesis)
    opportunities = _get_top_opportunities(synthesis)
    today_actions = _get_today_actions(synthesis)
    excerpt = _build_excerpt(markdown)

    body_lines = [
        f"Date: {date_str}",
        "",
        "Chinese Summary",
        executive_summary or "No executive summary available.",
        "",
        "Top Stories",
    ]

    if top_stories:
        for story in top_stories[:8]:
            body_lines.extend(_format_story(story))
            body_lines.append("")
    else:
        body_lines.append("No high-signal stories extracted today.")
        body_lines.append("")

    body_lines.extend([
        "Report Excerpt",
        excerpt,
    ])

    message.set_content("\n".join(body_lines))
    return message


def build_daily_report_email_preview(
    date_str: str,
    synthesis: Optional[dict],
    markdown: str,
    report_path: Path,
    total_cost: float,
    recipients: Optional[Iterable[str]] = None,
) -> dict:
    """构建邮件预览（不发送），用于审阅输出。"""
    resolved_recipients = list(recipients) if recipients else (_recipients() or [PREVIEW_RECIPIENT])
    message = _build_message(
        date_str=date_str,
        synthesis=synthesis,
        markdown=markdown,
        report_path=report_path,
        total_cost=total_cost,
        recipients=resolved_recipients,
    )
    return {
        "subject": message.get("Subject", ""),
        "to": message.get("To", ""),
        "from": message.get("From", ""),
        "body": message.get_content(),
    }


def _get_executive_summary(synthesis: Optional[dict]) -> str:
    if not synthesis:
        return ""
    return (synthesis.get("executive_summary") or synthesis.get("summary") or "").strip()


def _get_top_opportunities(synthesis: Optional[dict]) -> list[dict]:
    if not synthesis:
        return []
    return []


def _get_top_stories(synthesis: Optional[dict]) -> list[dict]:
    if not synthesis:
        return []
    stories = synthesis.get("top_stories") or synthesis.get("supporting_stories") or synthesis.get("top_5_stories") or []
    return [item for item in stories if isinstance(item, dict)]


def _get_today_actions(synthesis: Optional[dict]) -> list[str]:
    if not synthesis:
        return []
    return []


def _format_opportunity(opportunity: dict) -> list[str]:
    lines = []
    priority = opportunity.get("priority", "")
    title = opportunity.get("opportunity", "")
    audience = opportunity.get("target_audience", "")
    why_now = opportunity.get("why_now", "")
    next_action = opportunity.get("next_action", "")
    evidence = opportunity.get("evidence", "")
    evidence_urls = opportunity.get("evidence_urls") or []
    if isinstance(evidence_urls, str):
        evidence_urls = [evidence_urls]
    confidence = opportunity.get("confidence", "")
    commercial_value = opportunity.get("commercial_value", "")

    header = f"- #{priority} {title}" if priority else f"- {title}"
    lines.append(header)
    if audience:
        lines.append(f"  Audience: {audience}")
    if why_now:
        lines.append(f"  Why now: {why_now}")
    if next_action:
        lines.append(f"  Next action: {next_action}")
    if evidence:
        lines.append(f"  Evidence: {evidence}")
    if evidence_urls:
        lines.append(f"  Sources: {', '.join(evidence_urls)}")
    if commercial_value != "":
        lines.append(f"  Value: {commercial_value}/10")
    if confidence != "":
        lines.append(f"  Confidence: {confidence}/10")
    return lines


def _format_story(story: dict) -> list[str]:
    lines = []
    title = story.get("title", "")
    why_important = story.get("why_important", "")
    url = story.get("url", "")
    lines.append(f"- {title}")
    if why_important:
        lines.append(f"  Why important: {why_important}")
    if url:
        lines.append(f"  Source: {url}")
    if story.get("deep_dive_doc_url"):
        lines.append(f"  Deep dive: {story['deep_dive_doc_url']}")
    return lines


def _build_excerpt(markdown: str) -> str:
    excerpt = markdown.strip()
    if len(excerpt) <= DEFAULT_EXCERPT_LIMIT:
        return excerpt
    return excerpt[:DEFAULT_EXCERPT_LIMIT].rstrip() + "..."
