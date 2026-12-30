import json
import unittest
from unittest.mock import patch

from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_google_genai import ChatGoogleGenerativeAI

from repair.graph import build_graph
from repair.details import make_chain


class DetailTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        model = ChatGoogleGenerativeAI(model="gemini-3.8-flash", api_key="offline-test")
        cls.agent = build_graph(make_chain(model))

    def simulate(self, reply, key="1", **changes):
        data = dict(problem="फ्रिज खराब है", landmark="मंदिर के पास",
                    preferred_slot="10-12", intent="confirm", urgent=False, opt_out=False)
        data.update(changes)
        message = AIMessage(content=json.dumps(data, ensure_ascii=False))
        response = ChatResult(generations=[ChatGeneration(message=message)])
        with patch.object(ChatGoogleGenerativeAI, "_generate", return_value=response) as generate:
            result = self.agent.invoke({"visit_id": "V001", "key": key, "reply": reply})
            self.assertIn(reply, generate.call_args.args[0][-1].content)
        return result

    def test_hindi(self):
        result = self.simulate("फ्रिज खराब है, मंदिर के पास, 10-12")
        self.assertEqual(result["next_step"], "check_availability")
        self.assertEqual(result["details"]["landmark"], "मंदिर के पास")

    def test_reversal(self):
        result = self.simulate("Actually I will not be home", intent="unavailable",
                               problem=None, landmark=None, preferred_slot=None)
        self.assertEqual(result["outcome"], "confirm")
        self.assertEqual(result["details"]["intent"], "unavailable")
        self.assertEqual(result["next_step"], "human_review")

    def test_exceptions(self):
        for reply, changes, expected in [
            ("After lunch, maybe", {"preferred_slot": None}, "human_review"),
            ("Burning smell", {"urgent": True}, "human_review"),
            ("Do not call me again", {"opt_out": True}, "stop_contact"),
            ("Cancel please", {"intent": "cancel"}, "process_cancellation"),
        ]:
            with self.subTest(reply=reply):
                self.assertEqual(self.simulate(reply, **changes)["next_step"], expected)

    def test_invalid_output(self):
        result = self.simulate("Hello", intent="invented")
        self.assertIn("Extraction failed", result["reason"])
        self.assertEqual(result["next_step"], "human_review")

    def test_skip_model(self):
        with patch.object(ChatGoogleGenerativeAI, "_generate") as generate:
            for key in ["2", "7", "", "1"]:
                self.agent.invoke({"visit_id": "V001", "key": key, "reply": ""})
            generate.assert_not_called()
