import unittest
from unittest.mock import Mock
from repair.graph import build_graph
from repair.faq import Match, answer


class FAQTests(unittest.TestCase):
    def test_graph(self):
        graph = build_graph(faq_only=True)
        for question, step in [("How much is the inspection fee?", "collect_details"),
                               ("How much will the repair cost?", "human_review")]:
            result = graph.invoke({"visit_id": "V001", "key": "1", "reply": question})
            self.assertEqual(result["next_step"], step)
            self.assertEqual("₹299" in result["reason"], step == "collect_details")

    def test_selection(self):
        qa = Mock()
        qa.invoke.return_value = Match(source="inspection")
        self.assertEqual(answer("Inspection price?", qa)["source"], "inspection")
        self.assertEqual(answer("Cancellation policy?", qa)["next_step"], "human_review")
        self.assertEqual(answer("How much will the repair cost?", qa)["next_step"], "human_review")
