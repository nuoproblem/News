# macOS Daily Launchd Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the app-level 09:00 scheduler with a macOS LaunchAgent that runs the pipeline once every day.

**Architecture:** Add a small wrapper shell script plus a Python LaunchAgent plist generator/installer so macOS owns the schedule. Keep the API runnable, but disable the in-app scheduler by default to avoid duplicate executions.

**Tech Stack:** Python 3.9, `unittest`, shell script, macOS `launchd`

---

### Task 1: Add launchd configuration support

**Files:**
- Create: `backend/scheduler/launchd.py`
- Create: `tests/test_launchd.py`

- [ ] Step 1: Write a failing test for plist generation.
- [ ] Step 2: Run `python -m unittest tests.test_launchd -v` and confirm it fails for missing module.
- [ ] Step 3: Implement minimal plist generation helpers.
- [ ] Step 4: Run `python -m unittest tests.test_launchd -v` and confirm it passes.

### Task 2: Add executable wrapper and installer

**Files:**
- Create: `scripts/run_daily_pipeline.sh`
- Create: `backend/scripts/install_launch_agent.py`

- [ ] Step 1: Add the shell wrapper that runs the pipeline from the project root and writes logs.
- [ ] Step 2: Add installer logic that writes the plist into `~/Library/LaunchAgents` and loads it with `launchctl`.
- [ ] Step 3: Validate generated plist with `plutil -lint`.

### Task 3: Disable duplicate in-app scheduling by default

**Files:**
- Modify: `backend/config.py`
- Modify: `.env.example`
- Modify: `.env`

- [ ] Step 1: Change the default app scheduler toggle to disabled.
- [ ] Step 2: Document the new default in env templates.
- [ ] Step 3: Set local `.env` to disable the in-app scheduler.

### Task 4: Install and verify LaunchAgent

**Files:**
- Modify: `CLAUDE.md`

- [ ] Step 1: Document the LaunchAgent workflow and verification commands.
- [ ] Step 2: Run the installer script.
- [ ] Step 3: Verify with `launchctl print` and inspect the written plist.
