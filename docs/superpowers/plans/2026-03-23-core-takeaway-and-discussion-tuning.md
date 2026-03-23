# Core Takeaway And Discussion Tuning Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a structured core takeaway to Feishu chat summaries and further tune ranking toward AI-relevant discussion.

**Architecture:** Extend phase-3 synthesis to emit a new `key_takeaway` field, render that field in Feishu summaries, and tighten signal scoring plus GitHub issue filtering so discussion-heavy but weakly AI-related items stop dominating the brief.

**Tech Stack:** Python, unittest, existing synthesis pipeline, Feishu sender, GitHub collector

---

### Task 1: Lock expected output with tests

**Files:**
- Modify: `tests/test_info_brief_outputs.py`
- Modify: `tests/test_signal_ranking.py`

- [ ] Add a failing Feishu output test for `核心提炼`
- [ ] Run the targeted output test and confirm failure
- [ ] Add a failing ranking test for weakly AI-related discussion downranking
- [ ] Run the targeted ranking test and confirm failure

### Task 2: Add structured takeaway support

**Files:**
- Modify: `backend/analysis/prompts.py`
- Modify: `backend/analysis/value_scorer.py`

- [ ] Extend phase-3 prompt schema with `key_takeaway`
- [ ] Normalize/fallback `key_takeaway` in synthesis output
- [ ] Re-run output tests

### Task 3: Render takeaway in Feishu summaries

**Files:**
- Modify: `backend/notifications/feishu_sender.py`

- [ ] Render `核心提炼` for each story
- [ ] Keep current links and character limit behavior intact
- [ ] Re-run output tests

### Task 4: Tighten discussion ranking and issue filtering

**Files:**
- Modify: `backend/processing/signal_ranker.py`
- Modify: `backend/collectors/github_issue_collector.py`

- [ ] Add stronger AI relevance penalty/bonus rules
- [ ] Filter GitHub issues by AI relevance before returning them
- [ ] Re-run ranking tests

### Task 5: Verify and preview

**Files:**
- Reuse generated preview files under `review_outputs/feishu_preview`

- [ ] Run focused unittest commands
- [ ] Run preview generation without sending Feishu
- [ ] Inspect preview text for `核心提炼`
