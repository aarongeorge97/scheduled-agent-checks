"""Plant one bug at a time in a copy of the code and check that the tests fail.

    python tools/planted_bugs.py        (from the repo root)

Each entry is (file, text to find, text to put in its place). A bug the tests do not notice is printed, and the exit code is 1.
"""
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUGS = [
    ("checks.py", "if t is not None and t.tzinfo is None:", "if False:"),
    ("checks.py", "if last_success > now:", "if False:"),
    ("checks.py", "return None, 0", "return now, 0"),
    ("checks.py", "/ expected_every) - 1)", "/ expected_every))"),
    ("checks.py", "max(0, round(", "(round("),
    ("checks.py", "return last_success, max", "return now - expected_every, max"),
    ("checks.py", "<= allowed_lag", "< allowed_lag"),
    ("checks.py", "state_changed - runbook_changed", "runbook_changed - state_changed"),
    ("checks.py", "last_report is None or ", "last_report is not None and "),
    ("checks.py", "> expected_every + grace", "> expected_every"),
    ("checks.py", "now.astimezone(ZoneInfo(zone)).date()", "now.date()"),
    ("checks.py", 'return "done", sent[item]', 'return "done", drafts.get(item)'),
    ("checks.py", 'if drafts.get(item):', 'if item in drafts:'),
    ("checks.py", 'if sent.get(item):', 'if sent:'),
    ("checks.py", "if p not in checked", "if p in checked"),
    ("checks.py", "if evidence:", "if evidence or now > due:"),
    ("checks.py", "if len(missed) == len(places):", "if False:"),
    ("checks.py", "if now > due else", "if now >= due else"),
    ("__main__.py", "return 1 if problems else 0", "return 0"),
    ("__main__.py", "    if missed:\n", "    if False:\n"),
    ("__main__.py", "if not runbook_is_fresh(", "if runbook_is_fresh("),
    ("__main__.py", 'when("last_report")', 'when("last_success")'),
]


def survives(bug):
    name, find, put = bug
    work = Path(tempfile.mkdtemp())
    try:
        shutil.copytree(ROOT, work / "x", ignore=shutil.ignore_patterns(".git", "__pycache__", ".ruff_cache"))
        target = work / "x" / "scheduled_agent_checks" / name
        text = target.read_text()
        if find not in text:
            raise SystemExit(f"cannot plant {bug!r}: the text to replace is gone, so update tools/planted_bugs.py")
        target.write_text(text.replace(find, put, 1))
        done = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", "."], cwd=work / "x", capture_output=True)
        return done.returncode == 0
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main():
    with ThreadPoolExecutor(6) as pool:
        lived = list(pool.map(survives, BUGS))
    alive = [bug for i, bug in enumerate(BUGS) if lived[i]]
    print(f"{len(BUGS) - len(alive)} of {len(BUGS)} planted bugs caught")
    for bug in alive:
        print("  survived:", bug)
    return 1 if alive else 0


if __name__ == "__main__":
    sys.exit(main())
