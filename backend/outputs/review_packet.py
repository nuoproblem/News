"""审阅产物输出：每轮保存可审阅文件包"""

import json
from datetime import datetime, timezone
from pathlib import Path

from backend.config import KNOWLEDGE_BASE_DIR


def save_review_packet(
    date_str: str,
    markdown: str,
    email_preview: dict,
    extra_metadata: dict = None,
) -> Path:
    """保存本轮审阅包（日报 + 邮件预览 + 元信息）"""
    review_root = KNOWLEDGE_BASE_DIR / "review"
    review_root.mkdir(parents=True, exist_ok=True)

    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_dir = review_root / f"{date_str}_{run_id}"
    run_dir.mkdir(parents=True, exist_ok=True)

    report_path = run_dir / "report.md"
    report_path.write_text(markdown, encoding="utf-8")

    email_preview_path = run_dir / "email_preview.txt"
    email_preview_path.write_text(_format_email_preview(email_preview), encoding="utf-8")

    metadata = {
        "date": date_str,
        "run_id": run_id,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "files": {
            "report_markdown": str(report_path),
            "email_preview": str(email_preview_path),
        },
        "email_subject": email_preview.get("subject", ""),
        "email_to": email_preview.get("to", ""),
    }
    if extra_metadata:
        metadata.update(extra_metadata)
    metadata_path = run_dir / "metadata.json"
    metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")

    return run_dir


def _format_email_preview(email_preview: dict) -> str:
    subject = email_preview.get("subject", "")
    to = email_preview.get("to", "")
    sender = email_preview.get("from", "")
    body = email_preview.get("body", "")

    return (
        f"Subject: {subject}\n"
        f"From: {sender}\n"
        f"To: {to}\n"
        "\n"
        f"{body}"
    )
