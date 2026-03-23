# High Quality Info Brief Design

**Goal:** Refocus the daily output on high-quality Chinese AI information collection, remove weak decision-support sections, and add one Feishu deep-dive document per top story.

## Product Direction

This version should behave like a high-signal Chinese AI news desk, not a product strategy assistant. The user wants clean, accurate, readable Chinese information. That means the output should prioritize:

- What happened
- Why it matters
- Where to read the source
- Where to read a polished Chinese deep dive

The system should stop emphasizing:

- Cost visibility
- Collection volume metrics in user-facing content
- Demand-signal extraction in the final report
- Decision ideas or action recommendations

## Scope

- Remove cost and local review file links from Feishu messages.
- Ensure the Feishu "Chinese summary" is truly Chinese instead of extracted from untranslated English sections.
- Remove user-facing sections for demand signals and decision ideas from the daily report.
- Remove collection-count and cost stats from the Feishu full document.
- Generate one independent Feishu document for each top story with Chinese detailed analysis.
- Show both the original article URL and the dedicated Feishu deep-dive document URL for each top story.
- Improve translation/output prompts so the Chinese reads like an editor-written report rather than literal machine translation.

## Output Model

### 1. Feishu summary message

Purpose: quick scan in chat.

It should contain:

- Brief Chinese summary for the day
- A short top-story list
- For each top story:
  - original article link
  - Feishu deep-dive document link
- Optional daily full-document link

It should not contain:

- cost
- local filesystem paths
- raw review packet paths

### 2. Daily full document

Purpose: polished Chinese daily reading document.

It should contain:

- Chinese executive summary
- Top stories
- Emerging trends
- Evidence/source links

It should not contain:

- collected article count
- analyzed count
- demand signal section
- AI decision ideas section
- today actions section
- cost

### 3. Per-story Feishu deep-dive document

Purpose: one-click Chinese detailed reading for each top story.

Each document should contain:

- Chinese title
- Original source name
- Original article link
- 3-6 paragraph Chinese detailed summary
- Key takeaways in Chinese
- Why this story matters in the broader AI landscape

It should not contain:

- cost
- local file paths
- generic translation filler

## Architecture

### Report generation

Keep the current pipeline stages, but change the report contract.

- Phase 3 synthesis should produce a news-editor style structure focused on summary, stories, and trends.
- The Markdown daily report builder should render only information-collection sections.
- The Feishu sender should build its chat message from explicit structured fields rather than trying to infer a Chinese summary from the final Markdown.

### Chinese quality

The current whole-report translation prompt is too literal. Replace it with a Chinese editorial rewrite contract:

- preserve facts, links, names, and structure
- rewrite into fluent Simplified Chinese
- avoid direct word-by-word translation
- prefer concise technology-media tone
- if a sentence is awkward in Chinese, rewrite it naturally rather than mirroring English syntax

This applies to both the daily full document and the per-story deep-dive documents.

### Per-story document creation

For each selected top story:

- derive a Chinese deep-dive Markdown body from the source article plus analysis
- publish that body as a separate Feishu document
- capture the returned document URL
- attach the URL back onto the top story structure before final Feishu message rendering

This should happen only for the final selected top stories, not for every analyzed article.

## Data Flow

1. Collect and analyze articles as before.
2. Run daily synthesis with a new "high-quality information brief" JSON contract.
3. Build daily Markdown without cost/demand/decision sections.
4. Rewrite the daily document into polished Chinese if needed.
5. For each top story, generate a separate Chinese deep-dive doc and publish it to Feishu.
6. Build the final Feishu chat message from structured Chinese fields and published doc URLs.

## Compatibility

- Keep database writes as compatible as possible.
- Existing storage fields like `top_stories` and `trends` can remain.
- Removed sections should be removed from rendered content first, not from historical database schema.

## Testing

Add focused tests for:

- Feishu summary message excludes cost and local paths
- Daily Markdown excludes demand/decision/cost stats
- Top stories render both original link and Feishu deep-dive link
- New prompt/output parsing still works when some optional fields are missing

## Risks

- Feishu doc creation is an external dependency; failures should degrade gracefully by keeping the original article link even if the deep-dive doc is unavailable.
- If top stories are chosen before Chinese rewriting quality improves, the deep-dive docs may still feel weak. Prompt quality and structure need to be tightened together.
- Existing code likely assumes some old sections exist; rendering and sender logic need to be updated consistently.
