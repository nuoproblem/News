"""信息源质量审计脚本，不调用 LLM。"""

import argparse
import asyncio
import logging
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Dict, List

project_root = Path(__file__).resolve().parents[2]
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from backend.collectors.base import RawArticle
from backend.collectors.registry import get_all_collectors
from backend.config import KNOWLEDGE_BASE_DIR
from backend.processing.deduplicator import normalize_url
from backend.config import REDDIT_CLIENT_ID, REDDIT_CLIENT_SECRET


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logger = logging.getLogger(__name__)


@dataclass
class SourceMetrics:
    source: str
    total: int = 0
    empty_title: int = 0
    empty_content: int = 0
    missing_published_at: int = 0
    fresh_7d: int = 0
    unique_urls: int = 0
    status: str = "ok"
    note: str = ""
    articles: List[RawArticle] = field(default_factory=list)

    def as_row(self) -> List[str]:
        return [
            self.source,
            self.status,
            str(self.total),
            f"{rate(self.empty_title, self.total):.1%}",
            f"{rate(self.empty_content, self.total):.1%}",
            f"{rate(self.missing_published_at, self.total):.1%}",
            f"{rate(self.fresh_7d, self.total):.1%}",
            f"{rate(self.unique_urls, self.total):.1%}",
            self.note,
        ]


def rate(part: int, total: int) -> float:
    if total <= 0:
        return 0.0
    return part / total


async def collect_all() -> Dict[str, SourceMetrics]:
    metrics: Dict[str, SourceMetrics] = {}
    collectors = get_all_collectors()
    now = datetime.now(timezone.utc)
    fresh_threshold = now - timedelta(days=7)

    for collector in collectors:
        source = collector.name
        result = SourceMetrics(source=source)
        try:
            articles = await collector.collect()
            result.articles = articles
            result.total = len(articles)

            seen_urls = set()
            for article in articles:
                if not (article.title or "").strip():
                    result.empty_title += 1
                if not (article.content or "").strip():
                    result.empty_content += 1
                if article.published_at is None:
                    result.missing_published_at += 1
                else:
                    published_at = article.published_at
                    if published_at.tzinfo is None:
                        published_at = published_at.replace(tzinfo=timezone.utc)
                    else:
                        published_at = published_at.astimezone(timezone.utc)
                    if published_at >= fresh_threshold:
                        result.fresh_7d += 1

                norm_url = normalize_url(article.url)
                if norm_url not in seen_urls:
                    seen_urls.add(norm_url)

            result.unique_urls = len(seen_urls)
            if result.total == 0:
                result.note = "no articles"
            elif source == "reddit" and result.total == 0:
                result.note = "credentials missing or source skipped"
        except Exception as exc:
            result.status = "error"
            result.note = str(exc)
            logger.warning("[%s] audit failed: %s", source, exc)

        if source == "reddit" and result.total == 0:
            if not (REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET):
                result.status = "skipped"
                result.note = "credentials missing"
            elif result.status == "ok":
                result.status = "empty"
                result.note = "no items returned"
        elif result.total == 0 and result.status == "ok":
            result.status = "empty"

        metrics[source] = result

    return metrics


def build_console_table(rows: List[List[str]]) -> str:
    widths = [0] * len(rows[0])
    for row in rows:
        for i, value in enumerate(row):
            widths[i] = max(widths[i], len(value))

    lines = []
    for idx, row in enumerate(rows):
        padded = [value.ljust(widths[i]) for i, value in enumerate(row)]
        lines.append(" | ".join(padded))
        if idx == 0:
            lines.append("-+-".join("-" * width for width in widths))
    return "\n".join(lines)


def build_markdown(metrics: Dict[str, SourceMetrics]) -> str:
    header = [
        "| Source | Status | Count | Empty Title | Empty Content | Missing Published | Fresh 7d | Unique URL Ratio | Note |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    body = []
    for source in sorted(metrics.keys()):
        row = metrics[source].as_row()
        body.append("| " + " | ".join(row) + " |")

    total_count = sum(m.total for m in metrics.values())
    total_unique = sum(m.unique_urls for m in metrics.values())
    total_empty_title = sum(m.empty_title for m in metrics.values())
    total_empty_content = sum(m.empty_content for m in metrics.values())
    total_missing_published = sum(m.missing_published_at for m in metrics.values())
    total_fresh = sum(m.fresh_7d for m in metrics.values())

    summary = [
        "",
        "## Summary",
        f"- Total articles: {total_count}",
        f"- Unique URL ratio: {rate(total_unique, total_count):.1%}",
        f"- Empty title rate: {rate(total_empty_title, total_count):.1%}",
        f"- Empty content rate: {rate(total_empty_content, total_count):.1%}",
        f"- Missing published_at rate: {rate(total_missing_published, total_count):.1%}",
        f"- Fresh 7d rate: {rate(total_fresh, total_count):.1%}",
    ]
    return "\n".join(header + body + summary)


def write_markdown_report(markdown: str) -> Path:
    quality_dir = KNOWLEDGE_BASE_DIR / "quality"
    quality_dir.mkdir(parents=True, exist_ok=True)
    report_path = quality_dir / f"source_quality_{datetime.now(timezone.utc).strftime('%Y-%m-%d')}.md"
    report_path.write_text(markdown, encoding="utf-8")
    return report_path


async def run(save_markdown: bool = False) -> int:
    metrics = await collect_all()
    rows = [[
        "Source",
        "Status",
        "Count",
        "Empty Title",
        "Empty Content",
        "Missing Published",
        "Fresh 7d",
        "Unique URL Ratio",
        "Note",
    ]]
    for source in sorted(metrics.keys()):
        rows.append(metrics[source].as_row())

    print(build_console_table(rows))

    markdown = build_markdown(metrics)
    if save_markdown:
        report_path = write_markdown_report(markdown)
        print(f"\nmarkdown saved: {report_path}")

    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Audit collector source quality without LLM calls.")
    parser.add_argument(
        "--save-markdown",
        action="store_true",
        help="Save a markdown report into knowledge_base/quality/",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    raise SystemExit(asyncio.run(run(save_markdown=args.save_markdown)))


if __name__ == "__main__":
    main()
