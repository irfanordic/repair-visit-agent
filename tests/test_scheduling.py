import unittest

from repair.scheduling import slot_hour
from repair.graph import build_graph


class SchedulingTests(unittest.TestCase):
    def test_exact_windows(self):
        for text, hour in [("09:00-11:00", 9), ("11 AM to 1 PM", 11),
                           ("2 PM – 4 PM", 14), ("16-18", 16)]:
            self.assertEqual(slot_hour(text), hour)

    def test_no_guessing(self):
        for text in ("after lunch", "2-4", "10:00-12:00", "6 PM"):
            self.assertIsNone(slot_hour(text))

    def test_decision_runs_once(self):
        for key in ("1", "2", "3", "", "7"):
            seen = []

            def record(state):
                seen.append(state["next_step"])
                return {"call_id": "demo"}

            result = build_graph(decision_agent=record).invoke({"visit_id": "V001", "key": key})
            self.assertEqual(result["call_id"], "demo")
            self.assertEqual(seen, [result["next_step"]])
