"""Usage: python -m scheduled_agent_checks FILE --now 2026-01-15T12:00:00+00:00

Reads a JSON file (see examples/task.json) and prints what is wrong before a scheduled agent runs.
Exit code: 0 nothing wrong, 1 something to look at, 2 the file or the time could not be read.
"""
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

from .checks import report_is_overdue, runbook_is_fresh, since_last_success, today_in


def preflight(task, now):
    """Returns (facts for the agent, problems for a person)."""
    def when(key):
        return datetime.fromisoformat(task[key]) if task.get(key) else None

    every, problems = timedelta(hours=task["every_hours"]), []
    start, missed = since_last_success(when("last_success"), now, every)
    if missed:
        problems.append(f"{missed} scheduled run(s) did not finish. Look back to {start.isoformat()}, not one interval")
    if not runbook_is_fresh(when("runbook_changed"), when("state_changed"), timedelta(hours=task["runbook_lag_hours"])):
        problems.append("the runbook is older than the facts it acts on. Update it before the run")
    if report_is_overdue(when("last_report"), now, every, timedelta(hours=task["grace_hours"])):
        problems.append("the last report is overdue. Check whether a run is waiting for an approval")
    return {"today": today_in(task["zone"], now).isoformat(), "look_back_to": start.isoformat() if start else "the beginning"}, problems


def main(argv):
    if len(argv) != 3 or argv[1] != "--now":
        print(__doc__)
        return 2
    try:
        facts, problems = preflight(json.loads(Path(argv[0]).read_text()), datetime.fromisoformat(argv[2]))
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"cannot check this task: {type(e).__name__}: {e}")
        return 2
    print(f"today is {facts['today']}; look back to {facts['look_back_to']}")
    for p in problems:
        print("-", p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
