"""URL 去重"""

import logging
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

logger = logging.getLogger(__name__)

TRACKING_QUERY_KEYS = {
    "fbclid",
    "gclid",
    "igshid",
    "mc_cid",
    "mc_eid",
    "ref",
    "ref_src",
    "ref_url",
    "spm",
}
TRACKING_QUERY_PREFIXES = ("utm_",)


def normalize_url(url: str) -> str:
    """标准化 URL，用于跨来源去重和持久去重一致性"""
    if not url:
        return ""

    parsed = urlparse(url)
    scheme = (parsed.scheme or "https").lower()
    netloc = (parsed.netloc or "").lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]

    if scheme == "https" and netloc.endswith(":443"):
        netloc = netloc[:-4]
    if scheme == "http" and netloc.endswith(":80"):
        netloc = netloc[:-3]

    path = parsed.path or ""
    path = path.rstrip("/")
    if not path:
        path = "/"

    kept_query_params = []
    for key, value in parse_qsl(parsed.query, keep_blank_values=False):
        key_lower = key.lower()
        if key_lower in TRACKING_QUERY_KEYS:
            continue
        if any(key_lower.startswith(prefix) for prefix in TRACKING_QUERY_PREFIXES):
            continue
        kept_query_params.append((key, value))
    kept_query_params.sort()
    query = urlencode(kept_query_params, doseq=True)

    return urlunparse((scheme, netloc, path, "", query, ""))


def deduplicate_articles(articles: list[dict]) -> list[dict]:
    """按规范化 URL 去重（内存中）并统一写回 URL"""
    seen_urls = set()
    unique = []
    dropped_invalid = 0

    for article in articles:
        norm = normalize_url(article.get("url", ""))
        if not norm:
            dropped_invalid += 1
            continue

        if norm not in seen_urls:
            seen_urls.add(norm)
            article["url"] = norm
            unique.append(article)

    removed = len(articles) - len(unique)
    removed_duplicates = removed - dropped_invalid
    if removed_duplicates > 0 or dropped_invalid > 0:
        logger.info(
            "去重完成: 输入=%s 保留=%s, 重复移除=%s, 无效URL移除=%s",
            len(articles),
            len(unique),
            max(removed_duplicates, 0),
            dropped_invalid,
        )

    return unique
