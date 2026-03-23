#!/bin/zsh

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

cd "$PROJECT_ROOT"
mkdir -p "$PROJECT_ROOT/logs"

exec "$PROJECT_ROOT/.venv/bin/python" -m backend.scheduler.jobs
