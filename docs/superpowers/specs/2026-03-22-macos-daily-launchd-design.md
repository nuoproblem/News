# macOS Daily Launchd Design

**Goal:** Replace the in-process 09:00 scheduler with a macOS `launchd` daily scheduled job that runs the pipeline once per day.

## Scope

- Add a macOS-friendly wrapper script that runs the daily pipeline from the project root.
- Add a `launchd` plist generator and installer script for a user LaunchAgent.
- Disable the application-level default scheduler to avoid duplicate runs when the API is started manually.
- Validate the generated plist structure with a small automated test.

## Design

- `launchd` will own the schedule through `StartCalendarInterval` at 09:00 local time.
- The LaunchAgent will execute a shell wrapper script instead of calling Python directly so the runtime environment stays explicit and easy to inspect.
- The wrapper script will `cd` into the project root and run `.venv/bin/python -m backend.scheduler.jobs`, with stdout/stderr written to dedicated log files under `logs/`.
- A small Python helper will generate the plist content and install it into `~/Library/LaunchAgents/`, then load it with `launchctl`.
- FastAPI's internal APScheduler remains available in code but will default to disabled, so manual API startup does not create a second 09:00 trigger.

## Risks

- `launchd` does not magically bypass a sleeping Mac; if the computer is asleep exactly at 09:00, the job may run late or be skipped depending on system wake behavior.
- The LaunchAgent runs in the logged-in user's session, so the user should remain logged in for best reliability.
- If dependencies or paths move, the plist should be regenerated through the installer script rather than edited by hand.
