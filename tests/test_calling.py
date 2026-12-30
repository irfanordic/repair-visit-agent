import unittest

from repair.graph import build_graph


class CallingTests(unittest.TestCase):
    def test_routes(self):
        agent = build_graph()
        cases = [
            ("1", "confirm", "collect_details"),
            ("2", "cancel", "process_cancellation"),
            ("3", "reschedule", "collect_details"),
            ("7", "invalid_key", "retry_menu"),
            ("", "no_answer", "follow_up"),
            ("12", "invalid_key", "retry_menu"),
        ]
        for key, outcome, step in cases:
            with self.subTest(key=key):
                result = agent.invoke({"visit_id": "V001", "key": key})
                self.assertEqual(result["visit_id"], "V001")
                self.assertEqual(result["key"], key)
                self.assertEqual(result["outcome"], outcome)
                self.assertEqual(result["next_step"], step)
                self.assertTrue(result["message"])
                self.assertEqual("landmark" in result["message"], step == "collect_details")
