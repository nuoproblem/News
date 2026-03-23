# AI 情报收集与分析系统

## 项目概述
自动采集英文 AI 前沿资讯，用 LLM 做智能分析（需求提取、商业价值评分），归档为可检索知识库。

## 技术栈
- **后端**: Python 3.9 + FastAPI + SQLAlchemy + SQLite
- **LLM**: 阿里百炼 Qwen 3.5-plus（OpenAI 兼容接口，`openai` SDK）
- **前端**: Next.js 15 + TypeScript（Phase 2，`frontend/`）
- **部署**: Docker Compose

## LLM 配置（重要）
- 使用阿里百炼 **coding plan**，不是 Claude API
- Base URL: `https://coding.dashscope.aliyuncs.com/v1`（coding plan 专用地址）
- 模型: `qwen3.5-plus`
- API Key 在 `.env` 的 `DASHSCOPE_API_KEY`
- 客户端代码在 `backend/analysis/claude_client.py`（类名保留为 `ClaudeClient` 减少改动，实际用的是 OpenAI SDK 连百炼）

## 项目结构
```
idea_generator/
├── .env                         # 实际配置（含 API Key，不入 git）
├── .env.example                 # 配置模板
├── requirements.txt             # Python 依赖
├── Dockerfile / docker-compose.yml
├── backend/
│   ├── main.py                  # FastAPI 入口，端口 8000
│   ├── config.py                # 所有配置项集中管理
│   ├── collectors/              # 数据采集层
│   │   ├── base.py              # BaseCollector 基类 + RawArticle 数据类
│   │   ├── hackernews.py        # HN Firebase API，抓 top 60 过滤 AI 关键词
│   │   ├── arxiv_collector.py   # ArXiv Atom API，cs.AI/CL/LG 最新 30 篇
│   │   ├── github_collector.py  # GitHub Search API，AI 相关趋势仓库
│   │   ├── reddit_collector.py  # Reddit 热门帖子（OAuth 必需，缺失时跳过）
│   │   ├── rss_collector.py     # RSS 订阅源抓取（可配置 feed 列表）
│   │   └── registry.py          # 采集器注册表，新增采集器只需注册这里
│   ├── processing/              # 数据处理层
│   │   ├── normalizer.py        # RawArticle → dict 标准化
│   │   ├── deduplicator.py      # URL 去重
│   │   └── relevance_filter.py  # AI 关键词预筛选
│   ├── analysis/                # LLM 分析层
│   │   ├── claude_client.py     # LLM API 封装（OpenAI 兼容，连百炼）
│   │   ├── prompts.py           # 三阶段 Prompt 模板（注意大括号要 {{ }} 转义）
│   │   ├── summarizer.py        # 阶段1：批量初筛（10篇/批，评分≥7进下一阶段）
│   │   ├── demand_extractor.py  # 阶段2：逐篇深度分析 + 需求提取
│   │   ├── value_scorer.py      # 阶段3：每日综合报告
│   │   └── translator.py        # 阶段4：整份报告统一英转中
│   ├── storage/
│   │   ├── models.py            # SQLAlchemy 模型（6张表）
│   │   └── repositories.py      # CRUD 操作封装
│   ├── outputs/
│   │   ├── daily_digest.py      # Markdown 报告生成
│   │   └── markdown_kb.py       # 知识库文件写入
│   ├── notifications/
│   │   ├── email_sender.py      # 邮件推送（SMTP，标准库）
│   │   └── feishu_sender.py     # 飞书推送（通过 OpenClaw 链路）
│   └── scheduler/
│       └── jobs.py              # 流水线编排入口（采集→处理→分析→输出）
└── knowledge_base/              # 自动生成的报告
    ├── daily/                   # YYYY-MM-DD.md
    ├── weekly/
    └── deep_dives/
```

## 数据库表（SQLite，data/idea_generator.db）
- **articles** — 原始文章（source, url, title, content, score, relevance_score, is_analyzed）
- **analyses** — LLM 分析结果（phase 1初筛/2深度, summary, insights, category）
- **demands** — 提取的需求（description, demand_type, audience, commercial_value, solvability）
- **tags / article_tags** — 标签多对多
- **daily_reports** — 每日报告（top_stories, trends, full_markdown）
- **api_usage_log** — API 用量和成本追踪

## 常用命令
```bash
# 激活虚拟环境
source .venv/bin/activate

# 手动跑一次完整流水线（采集→分析→生成报告）
.venv/bin/python -m backend.scheduler.jobs

# 启动 API 服务
.venv/bin/uvicorn backend.main:app --host 0.0.0.0 --port 8000

# 安装 macOS 每日 09:00 LaunchAgent
.venv/bin/python -m backend.scripts.install_launch_agent

# 查看 macOS 定时任务状态
launchctl print gui/$(id -u)/com.nuomi.idea-generator.daily

# 启动前端仪表盘
cd frontend && npm install && npm run dev

# 邮件推送 dry-run（不实际发送）
EMAIL_DRY_RUN=true python -m backend.scheduler.jobs

# 查看最近一轮可审阅产物（日报 + 邮件预览）
ls -lat knowledge_base/review | head

# 采集器冒烟测试（不调用 LLM）
python -m backend.scripts.collectors_smoke_test

# 信息源质量审计（不调用 LLM）
python -m backend.scripts.source_quality_audit --save-markdown

# Docker 启动
docker-compose up -d
```

## API 端点
- `GET /api/health` — 健康检查
- `GET /api/articles?source=&min_relevance=&limit=` — 文章列表
- `GET /api/demands?limit=` — 需求列表（按价值排序）
- `GET /api/reports/{YYYY-MM-DD}` — 每日报告
- `GET /api/stats` — 统计概览
- `POST /api/pipeline/run` — 手动触发流水线（仅手动入口，不承担每日定时）

## 实施阶段
- **Phase 1（已完成）**: HN + ArXiv 采集，LLM 三阶段分析，Markdown 报告，FastAPI
- **Phase 2（进行中）**: GitHub + Reddit + RSS 采集（后端已接入），Next.js 仪表盘（前端骨架已补）
- **Phase 3（部分已完成）**: 邮件推送已接入，Notion/飞书推送，周报
- **Phase 4（待做）**: Browser MCP 接 Twitter/X，需求聚类

## 注意事项
- Python 版本 3.9，不能用 `dict | None` 语法，要用 `Optional[dict]`
- prompts.py 中 JSON 示例的大括号必须 `{{ }}` 转义（因为用 `.format()` 填充变量）
- 百炼 coding plan 有限流，LLM 调用偶尔会重试，属正常现象
- Qwen 3.5-plus 有内部思考链，completion_tokens 会比实际输出文本多很多，不影响功能
- httpx 需要 socks 支持（`httpx[socks]`），因为系统配了代理
- HackerNews 采集会在正文不足时补抓少量顶层评论；可通过 `HACKERNEWS_COMMENT_LIMIT` 和 `HACKERNEWS_CONTENT_MIN_CHARS` 调整
- 流水线包含信息源质量守卫：当来源空标题/空内容比例异常时自动降权抽样（`SOURCE_QUALITY_*` 配置）
- 每日报告默认输出“资讯汇总优先、决策建议辅助”的简报：先看 `top stories`，再看 `top opportunities` 和 `today actions`
- 当前排序方向已调整为“discussion first”：优先评论、讨论、个人表达和真实痛点，压低硬件重、中心化新闻转述重的内容
- 新增 `github_issues` 采集器，用公开 issue 与评论补足 Reddit 权限未就绪时的讨论型输入
- 翻译采用“整份英文输出一次性翻译”的独立节点（`translator.py`），不对每个信息源单独翻译
- 可通过 `TRANSLATE_FULL_REPORT_TO_ZH` 控制是否启用统一翻译
- 每轮流水线都会落地审阅产物到 `knowledge_base/review/<date>_<run_id>/`（`report.md` + `email_preview.txt` + `metadata.json`）
- 每日报告生成后会尝试邮件推送；缺少 SMTP/收件人配置时会自动跳过，`EMAIL_DRY_RUN=true` 可用于本地演练
- 每日报告生成后会尝试飞书推送（OpenClaw）；可用 `FEISHU_TARGET` 指定目标，或启用 `FEISHU_AUTO_DISCOVER_TARGET=true` 自动发现联系人
- Reddit 采集需要 OAuth 凭证（`REDDIT_CLIENT_ID`、`REDDIT_CLIENT_SECRET`）；未配置时会跳过该采集器并给出提示
- 前端读取后端地址通过 `NEXT_PUBLIC_API_BASE`，默认 `http://localhost:8000`
- 每日 09:00 自动运行由 macOS `launchd` 负责，配置安装脚本是 `backend.scripts.install_launch_agent`
- `SCHEDULER_ENABLED` 默认关闭，避免 API 内部调度和系统定时重复触发
