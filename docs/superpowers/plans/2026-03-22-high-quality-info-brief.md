# High Quality Info Brief Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Refocus the daily report and Feishu outputs on high-quality Chinese information collection, removing weak decision-support sections and adding one Feishu deep-dive document per top story.

**Architecture:** Keep the existing collection and analysis pipeline, but change the Phase 3 synthesis contract, Markdown renderer, and Feishu publishing flow to be news-editor centric. Build Feishu chat messages from explicit structured Chinese fields, and publish a separate Chinese deep-dive Feishu document for each selected top story before composing the final message.

**Tech Stack:** Python 3.9, `unittest`, FastAPI-adjacent backend modules, OpenClaw Feishu document publishing

---

### Task 1: Add tests for user-facing output rules

**Files:**
- Create: `tests/test_info_brief_outputs.py`
- Test: `tests/test_info_brief_outputs.py`

- [ ] **Step 1: Write failing tests**

```python
def test_feishu_message_excludes_cost_and_local_paths():
    ...

def test_daily_markdown_omits_demand_and_decision_sections():
    ...

def test_top_story_renders_original_and_feishu_doc_links():
    ...
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/python -m unittest tests.test_info_brief_outputs -v`
Expected: FAIL because the current builder still includes cost, local paths, and removed sections.

- [ ] **Step 3: Write minimal implementation**

Update the report renderer and Feishu message builder until the new tests target the desired behavior.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/python -m unittest tests.test_info_brief_outputs -v`
Expected: PASS

### Task 2: Replace the daily synthesis contract with a Chinese info-brief contract

**Files:**
- Modify: `backend/analysis/prompts.py`
- Modify: `backend/analysis/value_scorer.py`

- [ ] **Step 1: Write the failing test**

Add test fixtures asserting normalized synthesis can accept a Chinese editorial structure with top stories, trends, and optional deep-dive placeholders.

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/python -m unittest tests.test_info_brief_outputs -v`
Expected: FAIL because normalization still expects opportunity and action fields.

- [ ] **Step 3: Write minimal implementation**

Change the Phase 3 prompt and normalization/fallback logic so it produces:
- Chinese executive summary
- top stories
- emerging trends
- optional evidence summaries

and stops depending on demand/opportunity/action outputs for user-facing rendering.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/python -m unittest tests.test_info_brief_outputs -v`
Expected: PASS

### Task 3: Rebuild the daily Markdown for information quality

**Files:**
- Modify: `backend/outputs/daily_digest.py`

- [ ] **Step 1: Write the failing test**

Cover the rendered markdown structure:
- no cost line
- no collected/analyzed counters in the visible report
- no `Demand Signals`
- no `AI Decision Ideas`
- no `Suggested Next Actions`
- top stories include both original link and Feishu deep-dive link when present

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/python -m unittest tests.test_info_brief_outputs -v`
Expected: FAIL because the current markdown still includes removed sections.

- [ ] **Step 3: Write minimal implementation**

Render only:
- Chinese summary
- top stories
- trends
- evidence base

and support a per-story `deep_dive_doc_url` field.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/python -m unittest tests.test_info_brief_outputs -v`
Expected: PASS

### Task 4: Add per-story Feishu deep-dive document publishing

**Files:**
- Modify: `backend/notifications/feishu_sender.py`
- Modify: `backend/scheduler/jobs.py`
- Modify: `backend/outputs/review_packet.py`

- [ ] **Step 1: Write the failing test**

Cover helper behavior for:
- building a per-story Chinese deep-dive body
- attaching `deep_dive_doc_url` onto top stories
- building final Feishu message without cost and local paths

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/python -m unittest tests.test_info_brief_outputs -v`
Expected: FAIL because the sender currently publishes only one full document and still includes cost/local file paths.

- [ ] **Step 3: Write minimal implementation**

Add helpers to:
- publish the daily full document
- publish one doc per top story
- attach returned URLs to top story objects
- write useful doc-link metadata into the review packet metadata JSON
- build the chat message only from structured Chinese fields

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/python -m unittest tests.test_info_brief_outputs -v`
Expected: PASS

### Task 5: Improve Chinese output quality prompts

**Files:**
- Modify: `backend/analysis/prompts.py`
- Modify: `backend/analysis/translator.py`

- [ ] **Step 1: Write the failing test**

Add fixture-based checks that the prompt text now requires fluent Chinese editorial rewriting instead of literal translation, and includes per-story deep-dive generation guidance.

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/python -m unittest tests.test_info_brief_outputs -v`
Expected: FAIL because the current prompt still asks for literal full-report translation.

- [ ] **Step 3: Write minimal implementation**

Revise prompts so they:
- demand fluent Simplified Chinese
- forbid translationese wording
- preserve facts and links
- support top-story deep-dive generation

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/python -m unittest tests.test_info_brief_outputs -v`
Expected: PASS

### Task 6: Run integrated verification

**Files:**
- Modify: `CLAUDE.md`

- [ ] **Step 1: Update docs**

Document the new output focus and where deep-dive doc links now appear.

- [ ] **Step 2: Run focused automated tests**

Run: `.venv/bin/python -m unittest tests.test_launchd tests.test_info_brief_outputs -v`
Expected: PASS

- [ ] **Step 3: Run one end-to-end dry verification if feasible**

Run: `.venv/bin/python -m backend.scheduler.jobs`
Expected: pipeline starts and produces the new report structure; if external dependencies make full verification risky, record what was and was not verified.
