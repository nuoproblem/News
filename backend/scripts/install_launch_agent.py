"""Install the daily pipeline LaunchAgent for the current macOS user."""

import subprocess
from pathlib import Path

from backend.scheduler.launchd import build_launch_agent_plist

PROJECT_ROOT = Path(__file__).resolve().parents[2]
LAUNCH_AGENTS_DIR = Path.home() / "Library" / "LaunchAgents"
LOG_DIR = PROJECT_ROOT / "logs"
SCRIPT_PATH = PROJECT_ROOT / "scripts" / "run_daily_pipeline.sh"
LABEL = "com.nuomi.idea-generator.daily"
PLIST_PATH = LAUNCH_AGENTS_DIR / f"{LABEL}.plist"


def run_command(args):
    return subprocess.run(args, check=False, capture_output=True, text=True)


def main():
    LAUNCH_AGENTS_DIR.mkdir(parents=True, exist_ok=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    stdout_path = LOG_DIR / "launchd.stdout.log"
    stderr_path = LOG_DIR / "launchd.stderr.log"
    plist_content = build_launch_agent_plist(
        label=LABEL,
        script_path=SCRIPT_PATH,
        stdout_path=stdout_path,
        stderr_path=stderr_path,
        hour=9,
        minute=0,
    )
    PLIST_PATH.write_text(plist_content, encoding="utf-8")

    user_id = subprocess.check_output(["id", "-u"], text=True).strip()

    subprocess.run(["plutil", "-lint", str(PLIST_PATH)], check=True)
    bootout = run_command(["launchctl", "bootout", f"gui/{user_id}", str(PLIST_PATH)])
    if bootout.returncode not in (0, 5):
        raise RuntimeError(bootout.stderr.strip() or "launchctl bootout failed")
    subprocess.run(
        ["launchctl", "bootstrap", f"gui/{user_id}", str(PLIST_PATH)],
        check=True,
    )
    subprocess.run(["launchctl", "enable", f"gui/{user_id}/{LABEL}"], check=True)
    print(f"Installed LaunchAgent: {PLIST_PATH}")


if __name__ == "__main__":
    main()
