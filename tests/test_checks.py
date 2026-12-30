import contextlib
import io
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from scheduled_agent_checks import (
    human_step_done,
    report_is_overdue,
    runbook_is_fresh,
    since_last_success,
    status_from_evidence,
    today_in,
)
from scheduled_agent_checks.__main__ import main, preflight

ROOT = Path(__file__).resolve().parent.parent
DAY, HOUR = timedelta(days=1), timedelta(hours=1)


def at(day, hour=12, minute=0, month=1):
    return datetime(2026, month, day, hour, minute, tzinfo=timezone.utc)


class LookBack(unittest.TestCase):
    def test_on_time(self):
        self.assertEqual(since_last_success(at(10), at(11), DAY), (at(10), 0))

    def test_a_gap_of_four_days_missed_three_runs(self):
        self.assertEqual(since_last_success(at(10), at(14), DAY), (at(10), 3))

    def test_a_late_start_is_not_a_missed_run(self):
        self.assertEqual(since_last_success(at(10), at(11, 17), DAY)[1], 0)

    def test_an_early_rerun_is_not_negative(self):
        self.assertEqual(since_last_success(at(10), at(10, 13), DAY)[1], 0)

    def test_never_finished_means_look_at_everything(self):
        self.assertEqual(since_last_success(None, at(10), DAY), (None, 0))

    def test_a_success_in_the_future_is_refused(self):
        with self.assertRaises(ValueError):
            since_last_success(at(11), at(10), DAY)

    def test_other_intervals(self):
        self.assertEqual(since_last_success(at(1), at(22), 7 * DAY)[1], 2)


class Runbook(unittest.TestCase):
    def test_newer_than_the_facts(self):
        self.assertTrue(runbook_is_fresh(at(10), at(9), DAY))

    def test_older_by_exactly_the_allowance(self):
        self.assertTrue(runbook_is_fresh(at(9), at(10), DAY))

    def test_older_by_more(self):
        self.assertFalse(runbook_is_fresh(at(9), at(10, 12, 1), DAY))


class Overdue(unittest.TestCase):
    def test_inside_the_grace_period(self):
        self.assertFalse(report_is_overdue(at(10), at(11, 15), DAY, 3 * HOUR))

    def test_past_it(self):
        self.assertTrue(report_is_overdue(at(10), at(11, 15, 1), DAY, 3 * HOUR))

    def test_no_report_ever_is_overdue(self):
        self.assertTrue(report_is_overdue(None, at(10), DAY, HOUR))


class Today(unittest.TestCase):
    def test_same_moment_two_dates(self):
        moment = at(10, 3)
        self.assertEqual(today_in("America/New_York", moment).day, 9)
        self.assertEqual(today_in("Asia/Tokyo", moment).day, 10)

    def test_the_machine_zone_does_not_matter(self):
        tokyo = timezone(9 * HOUR)
        self.assertEqual(today_in("America/New_York", at(10, 3).astimezone(tokyo)).day, 9)

    def test_summer_time(self):
        # New York is UTC-5 in winter and UTC-4 in summer, so 04:30 UTC falls on different sides of midnight.
        self.assertEqual(today_in("America/New_York", at(10, 4, 30, month=1)).day, 9)
        self.assertEqual(today_in("America/New_York", at(10, 4, 30, month=7)).day, 10)


class HumanStep(unittest.TestCase):
    def test_sent_is_done(self):
        self.assertEqual(human_step_done("a", {"a": "m1"}, {}), ("done", "m1"))

    def test_sent_wins_over_a_leftover_draft(self):
        self.assertEqual(human_step_done("a", {"a": "m1"}, {"a": "d1"}), ("done", "m1"))

    def test_a_waiting_draft_is_returned_not_replaced(self):
        self.assertEqual(human_step_done("a", {}, {"a": "d1"}), ("draft waiting", "d1"))

    def test_another_items_message_is_no_evidence(self):
        self.assertEqual(human_step_done("a", {"b": "m1"}, {"b": "d1"}), ("needs a draft", None))

    def test_an_empty_id_is_no_evidence(self):
        self.assertEqual(human_step_done("a", {"a": ""}, {"a": None}), ("needs a draft", None))


class Status(unittest.TestCase):
    PLACES = ["inbox", "sent", "task list"]

    def test_done_needs_evidence_and_still_lists_what_was_missed(self):
        self.assertEqual(status_from_evidence(at(10), at(9), ["m1"], self.PLACES, ["inbox"]), ("done", ["sent", "task list"]))

    def test_overdue_with_none(self):
        self.assertEqual(status_from_evidence(at(10), at(11), [], self.PLACES, self.PLACES), ("at risk", []))

    def test_not_due_yet(self):
        self.assertEqual(status_from_evidence(at(10), at(10), [], self.PLACES, ["inbox"]), ("open", ["sent", "task list"]))

    def test_nowhere_checked_is_unknown_not_at_risk(self):
        self.assertEqual(status_from_evidence(at(10), at(11), [], self.PLACES, []), ("unknown", self.PLACES))


class Zones(unittest.TestCase):
    def test_a_time_with_no_zone_is_refused_everywhere(self):
        bare = datetime(2026, 1, 10, 12)
        for call in (lambda: since_last_success(bare, at(11), DAY), lambda: runbook_is_fresh(at(10), bare, DAY),
                     lambda: report_is_overdue(at(10), bare, DAY, HOUR), lambda: today_in("UTC", bare),
                     lambda: status_from_evidence(at(10), bare, [], ["inbox"], [])):
            with self.assertRaises(ValueError):
                call()


class CommandLine(unittest.TestCase):
    TASK = json.loads((ROOT / "examples" / "task.json").read_text())

    def run_main(self, *argv):
        with contextlib.redirect_stdout(io.StringIO()) as said:
            code = main(list(argv))
        return code, said.getvalue()

    def test_the_example_has_all_three_problems(self):
        code, said = self.run_main(str(ROOT / "examples" / "task.json"), "--now", "2026-01-14T03:00:00+00:00")
        self.assertEqual(code, 1)
        self.assertIn("today is 2026-01-13; look back to 2026-01-10T12:00:00+00:00", said)
        for part in ("3 scheduled run(s)", "older than the facts", "waiting for an approval"):
            self.assertIn(part, said)

    def test_a_healthy_task(self):
        task = {**self.TASK, "runbook_changed": "2026-01-10T08:00:00+00:00"}
        self.assertEqual(preflight(task, at(11))[1], [])

    def test_a_task_that_never_ran(self):
        facts, problems = preflight({**self.TASK, "last_success": None, "last_report": None}, at(11))
        self.assertEqual(facts["look_back_to"], "the beginning")
        self.assertTrue(any("overdue" in p for p in problems))

    def test_a_run_can_finish_and_still_not_report(self):
        task = {**self.TASK, "runbook_changed": "2026-01-10T08:00:00+00:00", "last_success": "2026-01-10T12:00:00+00:00", "last_report": "2026-01-08T12:00:00+00:00"}
        problems = preflight(task, at(11))[1]
        self.assertEqual(len(problems), 1)
        self.assertIn("overdue", problems[0])

    def test_bad_input_says_so(self):
        example = str(ROOT / "examples" / "task.json")
        self.assertEqual(self.run_main(example, "--now", "tomorrow")[0], 2)
        self.assertEqual(self.run_main(example + ".gone", "--now", "2026-01-14T03:00:00+00:00")[0], 2)
        self.assertEqual(self.run_main(example)[0], 2)
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "t.json").write_text("{}")
            code, said = self.run_main(str(Path(d) / "t.json"), "--now", "2026-01-14T03:00:00+00:00")
        self.assertEqual((code, "every_hours" in said), (2, True))


if __name__ == "__main__":
    unittest.main()
