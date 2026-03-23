# Core Takeaway And Discussion Tuning Design

**Date:** 2026-03-23

## Goal

Improve the daily AI brief in two ways:
- Add a clear `核心提炼` line for each top story in the Feishu chat summary.
- Push ranking further toward AI-relevant discussion and first-hand user sentiment, away from weakly related HN chatter and hardware-heavy items.

## Scope

### User-facing output

- Feishu chat summary should show, for each top story:
  - title
  - `核心提炼`
  - original link
  - deep-dive doc link when available
- The `核心提炼` field must be explicit structured data, not guessed from markdown later.

### Content selection

- Keep boosting discussion-heavy sources.
- Further downrank content that is:
  - not meaningfully about AI
  - mostly hardware specs
  - generic centralized news restatement
- Prefer content with:
  - direct user complaints
  - repeated opinions
  - workflow pain
  - privacy or local-first concerns
  - solo-builder or small-team relevance

## Design

### 1. Structured story takeaway

- Extend phase-3 synthesis output with `key_takeaway`.
- Define it as 1-2 short Chinese sentences.
- It should answer: "If the user only remembers one thing from this story, what should they remember?"

### 2. Feishu rendering

- Render `核心提炼: ...` under each headline in the chat summary.
- If `key_takeaway` is missing, fall back to the best Chinese story summary available.

### 3. Ranking refinement

- Add a stronger AI relevance filter in signal scoring.
- Penalize stories whose title/content lacks AI terms and whose source discussion is only loosely connected to AI.
- Increase weight for explicit user-problem language and practical builder context.

### 4. GitHub issue collector tightening

- Keep GitHub issues as the public discussion substitute for Reddit.
- Filter out issue results that are not actually AI-related.
- Preserve issue body plus top comments so downstream prompts can extract patterns from personal statements.

## Success Criteria

- Feishu summary includes a visible `核心提炼` line for each top story.
- Ranking tests show weakly related discussion loses to AI-relevant discussion.
- GitHub issue collector returns only AI-relevant discussion items in tests.
- Preview output reflects the new field and ordering.
