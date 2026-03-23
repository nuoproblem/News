"""所有 Prompt 模板"""

PHASE1_SCREENING_PROMPT = """You are an AI industry analyst. Evaluate the following articles for relevance to AI technology, products, and business opportunities.

For each article, provide:
1. relevance_score (1-10): How relevant is this to AI industry developments?
2. category: One of [breakthrough, product_launch, research, industry_news, tutorial, opinion, funding, open_source, regulation, other]
3. one_line_summary: A single sentence summary in English

Respond in JSON format:
```json
[
  {{
    "index": 0,
    "relevance_score": 8,
    "category": "product_launch",
    "one_line_summary": "..."
  }}
]
```

Articles:
{articles_text}
"""

PHASE2_DEEP_ANALYSIS_PROMPT = """You are a senior AI industry analyst specializing in identifying user needs and business opportunities.

Analyze this article in depth:

Title: {title}
Source: {source}
Content: {content}

Provide your analysis in the following JSON format:
```json
{{
  "summary": "3-5 sentence summary of the article",
  "key_insights": ["insight1", "insight2", "insight3"],
  "category": "breakthrough|product_launch|research|industry_news|tutorial|opinion|funding|open_source|regulation|other",
  "demands": [
    {{
      "description": "Describe the user need or pain point identified",
      "demand_type": "explicit|implicit",
      "audience": "Who has this need (e.g., ML engineers, startups, enterprises)",
      "commercial_value": 7,
      "commercial_value_reasoning": "Why this has commercial value",
      "solvability": 8,
      "solvability_reasoning": "How feasible it is to build a solution"
    }}
  ],
  "related_trends": ["trend1", "trend2"]
}}
```

Focus on:
- What problems are people trying to solve?
- What are people complaining about or wishing existed?
- What gaps exist between current tools and user needs?
- What new capabilities enable new types of products?
"""

PHASE3_DAILY_SYNTHESIS_PROMPT = """You are a senior Chinese technology editor preparing a high-signal AI information brief.

Today's date: {date}

Analyzed articles (sorted by relevance):
{articles_summary}

Create a concise Chinese intelligence brief where information quality is primary.

Rules:
- All narrative fields must be written in natural Simplified Chinese.
- Write like a professional Chinese technology editor, not a literal translator.
- Keep claims grounded in evidence from the provided sources.
- If evidence is weak, do not include that item.
- Do not include cost, action plans, opportunity scoring, or demand-signal language.
- Prefer items with high freshness and high usefulness.
- Freshness means the topic is recent and still attracting active discussion.
- Usefulness means it contains practical pain points, repeated opinions, workarounds, or first-hand builder experience.
- Prefer discussion-heavy and comment-rich sources over centralized news summaries.
- Downrank hardware-heavy items unless they clearly reveal a software, workflow, or solo-founder opportunity.
- Downrank centralized media restatements when the same signal already appears in direct public discussion.

Create the daily report in the following JSON format:
```json
{{
  "executive_summary": "2 short paragraphs in Chinese describing what matters today",
  "top_stories": [
    {{
      "title": "...",
      "source": "...",
      "key_takeaway": "用中文写 1-2 句核心内容提炼，告诉读者这条信息最值得记住的结论",
      "why_important": "用中文解释为什么重要",
      "summary": "用中文概括这条新闻的关键信息",
      "url": "..."
    }}
  ],
  "emerging_trends": [
    {{
      "trend": "用中文概括趋势",
      "evidence": "用中文说明证据来自哪些报道",
      "implication": "用中文说明这对 AI 行业意味着什么"
    }}
  ]
}}
```

Extra story-writing rules:
- `key_takeaway` must be sharper than `summary`; it should extract the core conclusion, not restate the article.
- If a story is only loosely related to AI, exclude it instead of stretching the connection.
"""


PHASE4_FULL_TRANSLATION_PROMPT = """You are a professional technology editor rewriting a daily AI brief into fluent Simplified Chinese.

Task:
- Rewrite the following markdown report into fluent Simplified Chinese.
- Keep markdown structure unchanged (headings, bullets, tables, code blocks, links).
- Keep URLs, numbers, dates, and product/model names accurate.
- This is not a literal translation. Rewrite awkward sentences naturally.
- Write in the tone of a strong Chinese technology editor.
- Do not omit any sections.
- Do not add commentary outside the translated markdown.

Markdown to translate:
{markdown_text}
"""


PHASE4_STORY_DEEP_DIVE_PROMPT = """You are a professional Chinese technology editor writing a deep-dive note for one AI news story.

Write a markdown document in fluent Simplified Chinese.

Rules:
- This is not a literal translation.
- Preserve facts, names, URLs, and technical meaning.
- Focus on clear, polished Chinese reading quality.
- Do not mention cost, demand signals, or product ideas.

Inputs:
Date: {date}
Title: {title}
Source: {source}
Original URL: {url}
Why it matters: {why_important}
Story summary: {summary}
Source excerpt:
{article_excerpt}

Output markdown structure:
# {title}

## 原文信息
- 来源:
- 原文链接:

## 中文详解
3-6 paragraphs

## 关键信号
- 3-5 bullets

## 为什么值得关注
1-2 short paragraphs
"""
