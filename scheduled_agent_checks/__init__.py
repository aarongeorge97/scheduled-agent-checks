"""Six checks for an agent that runs on a timer. Pure functions: every time and fact is an argument."""
from .checks import (
    human_step_done,
    report_is_overdue,
    runbook_is_fresh,
    since_last_success,
    status_from_evidence,
    today_in,
)

__all__ = ["since_last_success", "runbook_is_fresh", "report_is_overdue", "today_in", "human_step_done", "status_from_evidence"]
__version__ = "0.1.0"
