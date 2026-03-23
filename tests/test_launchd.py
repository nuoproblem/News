import unittest
from pathlib import Path

from backend.scheduler.launchd import build_launch_agent_plist


class LaunchdConfigTests(unittest.TestCase):
    def test_build_launch_agent_plist_contains_expected_schedule_and_paths(self):
        project_root = Path(__file__).resolve().parents[1]
        script_path = project_root / "scripts" / "run_daily_pipeline.sh"
        stdout_path = project_root / "logs" / "launchd.stdout.log"
        stderr_path = project_root / "logs" / "launchd.stderr.log"

        plist = build_launch_agent_plist(
            label="com.nuomi.idea-generator.daily",
            script_path=script_path,
            stdout_path=stdout_path,
            stderr_path=stderr_path,
            hour=9,
            minute=0,
        )

        self.assertIn("<key>Label</key>", plist)
        self.assertIn("<string>com.nuomi.idea-generator.daily</string>", plist)
        self.assertIn("<key>ProgramArguments</key>", plist)
        self.assertIn("<string>/bin/zsh</string>", plist)
        self.assertIn("<string>-lc</string>", plist)
        self.assertIn(f"cd {project_root}", plist)
        self.assertIn("&amp;&amp;", plist)
        self.assertIn(f"{project_root / '.venv' / 'bin' / 'python'} -m backend.scheduler.jobs", plist)
        self.assertIn("<key>StartCalendarInterval</key>", plist)
        self.assertIn("<integer>9</integer>", plist)
        self.assertIn("<integer>0</integer>", plist)
        self.assertIn("<key>StandardOutPath</key>", plist)
        self.assertIn(f"<string>{stdout_path}</string>", plist)
        self.assertIn("<key>StandardErrorPath</key>", plist)
        self.assertIn(f"<string>{stderr_path}</string>", plist)


if __name__ == "__main__":
    unittest.main()
