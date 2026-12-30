import unittest
from unittest.mock import patch

from repair.sandbox import simulate


@patch.dict("os.environ", {"DATABASE_URL": ""})
class SandboxTests(unittest.TestCase):
    def test_replay_and_isolation(self):
        rows, waiting, event = simulate([], "V002", "Reschedule", 16)
        self.assertEqual(event["next_step"], "rescheduled")
        self.assertEqual(len(rows), 11)
        self.assertEqual(simulate([event])[:2], (rows, waiting))
        self.assertEqual(len(simulate([])[0]), 10)
        rows, waiting, cancel = simulate([event], "V003", "Cancel")
        self.assertEqual(len(waiting), 2)
        self.assertEqual(simulate([event, cancel])[:2], (rows, waiting))

    def test_full_and_handoff(self):
        for name in ("Reschedule", "Burning smell", "Repair cost", "Vague time"):
            rows, waiting, event = simulate([], "V001", name, 11)
            self.assertEqual(event["next_step"], "human_review")
            self.assertEqual(len(waiting), 4)
