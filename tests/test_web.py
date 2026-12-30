from pathlib import Path
import unittest
from unittest.mock import patch
from streamlit.testing.v1 import AppTest


class WebTests(unittest.TestCase):
    @patch.dict("os.environ", {"DATABASE_URL": "", "MONGODB_URI": ""})
    def test_demo(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=40).run()
        assert not app.exception, app.exception
        app.button[1].click().run()
        assert len(app.session_state.rows) == 11
        app.selectbox[1].select("Repair cost").run()
        app.button[1].click().run()
        assert app.session_state.history[-1]["next_step"] == "human_review"
        app.button[0].click().run()
        assert not app.session_state.history
        assert len(app.session_state.rows) == 10
