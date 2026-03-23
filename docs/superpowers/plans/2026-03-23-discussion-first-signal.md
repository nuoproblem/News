# Discussion First Signal Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Re-rank the brief around freshness and usefulness, suppress hardware/news-heavy items, and add a discussion-oriented GitHub source.

**Architecture:** Add a reusable signal-scoring module that computes freshness and usefulness from article metadata and text, then use it in ranking and synthesis selection. Introduce a public GitHub issues collector to capture user complaints and discussion language without depending on Reddit API approval.

**Tech Stack:** Python 3.9, `unittest`, GitHub REST API, existing collector and ranking pipeline

---

### Task 1: Add failing tests for signal ranking

**Files:**
- Create: `tests/test_signal_ranking.py`
- Test: `tests/test_signal_ranking.py`

- [ ] **Step 1: Write the failing test**
- [ ] **Step 2: Run `.venv/bin/python -m unittest tests.test_signal_ranking -v` and confirm it fails**
- [ ] **Step 3: Implement minimal freshness/usefulness scoring helpers**
- [ ] **Step 4: Re-run `.venv/bin/python -m unittest tests.test_signal_ranking -v` and confirm ranking tests pass**

### Task 2: Add a GitHub issue discussion collector

**Files:**
- Create: `backend/collectors/github_issue_collector.py`
- Modify: `backend/collectors/registry.py`
- Modify: `backend/config.py`
- Modify: `.env.example`
- Test: `tests/test_signal_ranking.py`

- [ ] **Step 1: Write a failing collector parsing test**
- [ ] **Step 2: Run `.venv/bin/python -m unittest tests.test_signal_ranking -v` and confirm it fails**
- [ ] **Step 3: Implement issue search + comment fetch + normalized output**
- [ ] **Step 4: Re-run `.venv/bin/python -m unittest tests.test_signal_ranking -v` and confirm collector tests pass**

### Task 3: Wire the new scoring into ranking and synthesis

**Files:**
- Create: `backend/processing/signal_ranker.py`
- Modify: `backend/analysis/value_scorer.py`
- Modify: `backend/outputs/daily_digest.py`

- [ ] **Step 1: Add failing tests for ranking preference**
- [ ] **Step 2: Run `.venv/bin/python -m unittest tests.test_signal_ranking tests.test_info_brief_outputs -v` and confirm it fails**
- [ ] **Step 3: Use freshness/usefulness scores in article ranking and render them into top-story metadata if useful**
- [ ] **Step 4: Re-run `.venv/bin/python -m unittest tests.test_signal_ranking tests.test_info_brief_outputs -v` and confirm it passes**

### Task 4: Verify and document

**Files:**
- Modify: `CLAUDE.md`

- [ ] **Step 1: Document the new discussion-first ranking behavior**
- [ ] **Step 2: Run `.venv/bin/python -m unittest tests.test_launchd tests.test_info_brief_outputs tests.test_signal_ranking -v`**
- [ ] **Step 3: Run `.venv/bin/python -m py_compile ...` on changed Python files**
