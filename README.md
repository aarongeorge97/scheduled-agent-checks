# scheduled-agent-checks

[![ci](https://github.com/aarongeorge97/scheduled-agent-checks/actions/workflows/ci.yml/badge.svg)](https://github.com/aarongeorge97/scheduled-agent-checks/actions/workflows/ci.yml)

**An agent on a timer has nobody watching it. When it goes wrong, it usually does not crash. It runs, reports, and is out of date, with no error.**

Six small checks. Each comes from one event in a scheduled agent's run logs. In some the run went wrong. In others the agent caught the problem itself. The story behind each one is in [Before you schedule an agent](https://aarongeorge97.github.io/writing/before-you-schedule-an-agent.html).

| What happened | The check | Function |
|---|---|---|
| The search looked back 24 hours after several days with no run | Start from the last run that finished | `since_last_success` |
| The task followed instructions older than the facts | Refuse a runbook that is behind the state it acts on | `runbook_is_fresh` |
| A run waited for an approval nobody saw, and no report came | Tell a person when an expected report is missing | `report_is_overdue` |
| The schedule followed the machine's clock, so "today" could move | Work out the date in the zone the task was written for | `today_in` |
| The agent wrote a second draft of a message already waiting | Look in the record for what the person did, and reuse the draft | `human_step_done` |
| A quiet inbox could have been read as good news | Only evidence means done; list the places not checked | `status_from_evidence` |

## Try it

```console
$ git clone https://github.com/aarongeorge97/scheduled-agent-checks && cd scheduled-agent-checks
$ python -m scheduled_agent_checks examples/task.json --now 2026-01-14T03:00:00+00:00
today is 2026-01-13; look back to 2026-01-10T12:00:00+00:00
- 3 scheduled run(s) did not finish. Look back to 2026-01-10T12:00:00+00:00, not one interval
- the runbook is older than the facts it acts on. Update it before the run
- the last report is overdue. Check whether a run is waiting for an approval
```

It exits with 1 when there is something to look at, so it can go in front of the agent in a script. The example file is invented.

```python
from datetime import datetime, timezone
from scheduled_agent_checks import human_step_done, today_in

today_in("America/New_York", datetime.now(timezone.utc))
human_step_done("reply-42", sent={}, drafts={"reply-42": "draft-7"})   # ("draft waiting", "draft-7")
```

Every time and fact is an argument. Nothing reads the clock, the disk or the network, so a check gives the same answer in a test as in a scheduled run. A time with no time zone is refused.

## What this does not do

- **It does not schedule or run anything.** Use cron, launchd or your agent tool for that.
- **It does not alert anyone.** `report_is_overdue` says a report is missing. Something else has to run it and tell a person, and that should not be the agent it watches.
- **It cannot tell whether a runbook is right**, only that it is older than the facts.
- **It is new.** Each check fixes one event that happened. They have not been run together for any length of time.

## Tests

```bash
python -m unittest discover -s tests -t .
python tools/planted_bugs.py        # plants 22 bugs, one at a time; the tests must catch each
```

31 tests, including a four-day gap, one moment that is two dates, and summer time. Python 3.9+, standard library only.

MIT licensed. Compiled by Aaron's coding agent (Claude) from his own run logs, December 30, 2026. Details that could identify anyone were removed.
