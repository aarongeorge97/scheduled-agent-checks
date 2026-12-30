"""The checks. None of them reads the clock, the disk or the network, so the same input always gives the same answer."""

from zoneinfo import ZoneInfo


def _aware(*times):
    for t in times:
        if t is not None and t.tzinfo is None:
            raise ValueError(f"{t!r} has no time zone, so it could mean two different moments")


def since_last_success(last_success, now, expected_every):
    """Where to start looking: the last run that finished, not a fixed window.

    Returns (start, missed). start is None if no run has ever finished: look at everything.
    missed is how many scheduled runs did not happen in between."""
    _aware(last_success, now)
    if last_success is None:
        return None, 0
    if last_success > now:
        raise ValueError("the last success is in the future")
    return last_success, max(0, round((now - last_success) / expected_every) - 1)


def runbook_is_fresh(runbook_changed, state_changed, allowed_lag):
    """False when the instructions are older than the facts they act on, by more than allowed_lag."""
    _aware(runbook_changed, state_changed)
    return state_changed - runbook_changed <= allowed_lag


def report_is_overdue(last_report, now, expected_every, grace):
    """True when a report should have arrived and has not. Run this somewhere other than the agent it watches."""
    _aware(last_report, now)
    return last_report is None or now - last_report > expected_every + grace


def today_in(zone, now):
    """The date in the zone the task was written for, whatever the machine is set to."""
    _aware(now)
    return now.astimezone(ZoneInfo(zone)).date()


def human_step_done(item, sent, drafts):
    """Did the person act? Only the record counts, never the agent's last summary.

    sent and drafts map an item to a message id. Returns ("done", id), ("draft waiting", id) or ("needs a draft", None).
    With a draft waiting, update that one; do not write a second."""
    if sent.get(item):
        return "done", sent[item]
    if drafts.get(item):
        return "draft waiting", drafts[item]
    return "needs a draft", None


def status_from_evidence(due, now, evidence, places, checked):
    """"done" needs evidence. Overdue with none is "at risk", or "unknown" if no place could be checked.

    Returns (status, places not checked). Put the second part in the report."""
    _aware(due, now)
    missed = [p for p in places if p not in checked]
    if evidence:
        return "done", missed
    if len(missed) == len(places):
        return "unknown", missed
    return ("at risk" if now > due else "open"), missed


