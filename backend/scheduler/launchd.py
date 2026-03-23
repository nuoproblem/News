"""Helpers for installing a macOS LaunchAgent for the daily pipeline."""

from pathlib import Path
from xml.sax.saxutils import escape


def build_launch_agent_plist(
    label: str,
    script_path: Path,
    stdout_path: Path,
    stderr_path: Path,
    hour: int,
    minute: int,
) -> str:
    """Build a launchd plist for a daily scheduled shell script."""
    shell_path = "/bin/zsh"
    project_root = script_path.parent.parent
    python_path = project_root / ".venv" / "bin" / "python"
    command = f"cd {project_root} && exec {python_path} -m backend.scheduler.jobs"
    escaped_command = escape(command)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>{label}</string>
    <key>ProgramArguments</key>
    <array>
        <string>{shell_path}</string>
        <string>-lc</string>
        <string>{escaped_command}</string>
    </array>
    <key>RunAtLoad</key>
    <false/>
    <key>StartCalendarInterval</key>
    <dict>
        <key>Hour</key>
        <integer>{hour}</integer>
        <key>Minute</key>
        <integer>{minute}</integer>
    </dict>
    <key>StandardOutPath</key>
    <string>{stdout_path}</string>
    <key>StandardErrorPath</key>
    <string>{stderr_path}</string>
</dict>
</plist>
"""
