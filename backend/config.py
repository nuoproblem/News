"""配置管理"""

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()


def _parse_csv_env(key: str, default: str) -> list[str]:
    """解析逗号分隔的环境变量"""
    raw = os.getenv(key, default)
    return [item.strip() for item in raw.split(",") if item.strip()]

# 项目根目录
PROJECT_ROOT = Path(__file__).parent.parent

# LLM API（OpenAI 兼容）
# 优先使用通用配置；若未设置则回退到历史 DashScope 配置，避免老环境立刻失效。
LLM_API_KEY = os.getenv("LLM_API_KEY", "") or os.getenv("MINIMAX_API_KEY", "") or os.getenv("DASHSCOPE_API_KEY", "")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "") or os.getenv("MINIMAX_BASE_URL", "") or os.getenv("DASHSCOPE_BASE_URL", "https://coding.dashscope.aliyuncs.com/v1")
LLM_MODEL = os.getenv("LLM_MODEL", "qwen3.5-plus")
LLM_FALLBACK_MODEL = os.getenv("LLM_FALLBACK_MODEL", "MiniMax-M2.5")
LLM_TIMEOUT_SECONDS = float(os.getenv("LLM_TIMEOUT_SECONDS", "45"))
LLM_MAX_RETRIES = int(os.getenv("LLM_MAX_RETRIES", "1"))
LLM_LONG_TASK_MAX_TOKENS = int(os.getenv("LLM_LONG_TASK_MAX_TOKENS", "2048"))

# 数据库
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{PROJECT_ROOT}/data/idea_generator.db")
DATABASE_PATH = PROJECT_ROOT / "data" / "idea_generator.db"

# 知识库输出目录
KNOWLEDGE_BASE_DIR = PROJECT_ROOT / "knowledge_base"

# 分析配置
RELEVANCE_THRESHOLD = int(os.getenv("RELEVANCE_THRESHOLD", "7"))
DAILY_COST_LIMIT = float(os.getenv("DAILY_COST_LIMIT", "2.0"))
TRANSLATE_FULL_REPORT_TO_ZH = os.getenv("TRANSLATE_FULL_REPORT_TO_ZH", "true").lower() in ("1", "true", "yes", "on")
PHASE2_PARALLEL_ENABLED = os.getenv("PHASE2_PARALLEL_ENABLED", "true").lower() in ("1", "true", "yes", "on")
PHASE2_MAX_WORKERS = int(os.getenv("PHASE2_MAX_WORKERS", "4"))
PHASE2_BATCH_SIZE = int(os.getenv("PHASE2_BATCH_SIZE", "8"))

# 信息源质量守卫（低质量来源自动降权）
SOURCE_QUALITY_MIN_ITEMS = int(os.getenv("SOURCE_QUALITY_MIN_ITEMS", "8"))
SOURCE_QUALITY_MAX_EMPTY_TITLE_RATE = float(os.getenv("SOURCE_QUALITY_MAX_EMPTY_TITLE_RATE", "0.05"))
SOURCE_QUALITY_MAX_EMPTY_CONTENT_RATE = float(os.getenv("SOURCE_QUALITY_MAX_EMPTY_CONTENT_RATE", "0.35"))
SOURCE_QUALITY_DOWNSAMPLE_RATIO = float(os.getenv("SOURCE_QUALITY_DOWNSAMPLE_RATIO", "0.5"))
SOURCE_QUALITY_MIN_KEEP = int(os.getenv("SOURCE_QUALITY_MIN_KEEP", "3"))

# 采集配置
HACKERNEWS_TOP_N = int(os.getenv("HACKERNEWS_TOP_N", "60"))
HACKERNEWS_COMMENT_LIMIT = int(os.getenv("HACKERNEWS_COMMENT_LIMIT", "3"))
HACKERNEWS_CONTENT_MIN_CHARS = int(os.getenv("HACKERNEWS_CONTENT_MIN_CHARS", "120"))
ARXIV_MAX_RESULTS = int(os.getenv("ARXIV_MAX_RESULTS", "30"))
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")
GITHUB_USER_AGENT = os.getenv("GITHUB_USER_AGENT", "idea_generator/1.0")
GITHUB_LOOKBACK_DAYS = int(os.getenv("GITHUB_LOOKBACK_DAYS", "180"))
GITHUB_PER_PAGE = int(os.getenv("GITHUB_PER_PAGE", "10"))
GITHUB_MAX_QUERIES_WITH_TOKEN = int(os.getenv("GITHUB_MAX_QUERIES_WITH_TOKEN", "4"))
GITHUB_MAX_QUERIES_WITHOUT_TOKEN = int(os.getenv("GITHUB_MAX_QUERIES_WITHOUT_TOKEN", "1"))
GITHUB_MIN_STARS = int(os.getenv("GITHUB_MIN_STARS", "10"))
GITHUB_SEARCH_QUERIES = _parse_csv_env(
    "GITHUB_SEARCH_QUERIES",
    "topic:artificial-intelligence,topic:llm,topic:machine-learning,topic:generative-ai",
)
GITHUB_ISSUE_SEARCH_QUERIES = _parse_csv_env(
    "GITHUB_ISSUE_SEARCH_QUERIES",
    "llm user feedback,ai coding privacy,local ai setup pain,rag issue,agent workflow complaint",
)
GITHUB_ISSUE_PER_PAGE = int(os.getenv("GITHUB_ISSUE_PER_PAGE", "10"))
GITHUB_ISSUE_COMMENTS_LIMIT = int(os.getenv("GITHUB_ISSUE_COMMENTS_LIMIT", "3"))

# AI 关键词过滤
AI_KEYWORDS = [
    "ai", "artificial intelligence", "machine learning", "deep learning",
    "llm", "large language model", "gpt", "claude", "gemini", "chatgpt",
    "neural network", "transformer", "diffusion", "generative",
    "openai", "anthropic", "deepmind", "meta ai", "hugging face",
    "fine-tuning", "rag", "retrieval augmented", "embedding",
    "agent", "agentic", "multimodal", "vision model",
    "prompt engineering", "langchain", "llamaindex",
    "stable diffusion", "midjourney", "dall-e", "sora",
    "copilot", "cursor", "coding assistant",
    "mlops", "model deployment", "inference",
    "open source model", "llama", "mistral", "phi",
]

# 日志
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

# Reddit (Phase 2)
REDDIT_CLIENT_ID = os.getenv("REDDIT_CLIENT_ID", "")
REDDIT_CLIENT_SECRET = os.getenv("REDDIT_CLIENT_SECRET", "")
REDDIT_USER_AGENT = os.getenv("REDDIT_USER_AGENT", "idea_generator/1.0")
REDDIT_POST_LIMIT = int(os.getenv("REDDIT_POST_LIMIT", "20"))
REDDIT_SUBREDDITS = _parse_csv_env(
    "REDDIT_SUBREDDITS",
    "MachineLearning,LocalLLaMA,OpenAI,artificial,singularity",
)

# RSS (Phase 2)
RSS_MAX_ITEMS = int(os.getenv("RSS_MAX_ITEMS", "15"))
RSS_FEEDS = _parse_csv_env(
    "RSS_FEEDS",
    ",".join([
        "https://openai.com/news/rss.xml",
        "https://blog.google/technology/ai/rss/",
        "https://aws.amazon.com/blogs/machine-learning/feed/",
        "https://www.technologyreview.com/feed/",
        "https://www.marktechpost.com/feed/",
    ]),
)

# Email (Phase 3)
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
EMAIL_TO = os.getenv("EMAIL_TO", "")
EMAIL_FROM = os.getenv("EMAIL_FROM", "")
EMAIL_SUBJECT_PREFIX = os.getenv("EMAIL_SUBJECT_PREFIX", "AI Brief")
EMAIL_DRY_RUN = os.getenv("EMAIL_DRY_RUN", "false").lower() in ("1", "true", "yes", "on")
SMTP_USE_TLS = os.getenv("SMTP_USE_TLS", "true").lower() in ("1", "true", "yes", "on")
SMTP_USE_SSL = os.getenv("SMTP_USE_SSL", "false").lower() in ("1", "true", "yes", "on")
SMTP_TIMEOUT = int(os.getenv("SMTP_TIMEOUT", "20"))

# Notion (Phase 3)
NOTION_API_KEY = os.getenv("NOTION_API_KEY", "")
NOTION_DATABASE_ID = os.getenv("NOTION_DATABASE_ID", "")

# Feishu (Phase 3)
FEISHU_WEBHOOK_URL = os.getenv("FEISHU_WEBHOOK_URL", "")
FEISHU_PUSH_ENABLED = os.getenv("FEISHU_PUSH_ENABLED", "true").lower() in ("1", "true", "yes", "on")
FEISHU_TARGET = os.getenv("FEISHU_TARGET", "")
FEISHU_AUTO_DISCOVER_TARGET = os.getenv("FEISHU_AUTO_DISCOVER_TARGET", "true").lower() in ("1", "true", "yes", "on")
FEISHU_DRY_RUN = os.getenv("FEISHU_DRY_RUN", "false").lower() in ("1", "true", "yes", "on")
FEISHU_MESSAGE_MAX_CHARS = int(os.getenv("FEISHU_MESSAGE_MAX_CHARS", "1800"))
FEISHU_AGENT_DELIVER_FALLBACK = os.getenv("FEISHU_AGENT_DELIVER_FALLBACK", "true").lower() in ("1", "true", "yes", "on")
FEISHU_AGENT_TIMEOUT_SECONDS = int(os.getenv("FEISHU_AGENT_TIMEOUT_SECONDS", "120"))
FEISHU_DOC_LINK_ENABLED = os.getenv("FEISHU_DOC_LINK_ENABLED", "true").lower() in ("1", "true", "yes", "on")
FEISHU_DOC_LINK_TIMEOUT_SECONDS = int(os.getenv("FEISHU_DOC_LINK_TIMEOUT_SECONDS", "120"))
FEISHU_DOC_LINK_CONTENT_MAX_CHARS = int(os.getenv("FEISHU_DOC_LINK_CONTENT_MAX_CHARS", "12000"))

# Scheduler (默认关闭，推荐交给 macOS LaunchAgent 在北京时间每天 09:00 触发)
SCHEDULER_ENABLED = os.getenv("SCHEDULER_ENABLED", "false").lower() in ("1", "true", "yes", "on")
SCHEDULER_TIMEZONE = os.getenv("SCHEDULER_TIMEZONE", "Asia/Shanghai")
SCHEDULER_DAILY_HOUR = int(os.getenv("SCHEDULER_DAILY_HOUR", "9"))
SCHEDULER_DAILY_MINUTE = int(os.getenv("SCHEDULER_DAILY_MINUTE", "0"))
