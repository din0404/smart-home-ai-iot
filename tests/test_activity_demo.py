import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest


PROJECT_ROOT = Path(__file__).resolve().parents[1]
APP_PATH = PROJECT_ROOT / "src" / "ui" / "app.py"


class ActivityDemoTests(unittest.TestCase):
    def test_ollama_is_default_and_demo_predictions_are_saved_with_actions(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = Path(temp_dir) / "demo.db"
            with patch.dict(
                os.environ,
                {"SMART_HOME_DB_PATH": str(database_path)},
            ):
                app = AppTest.from_file(str(APP_PATH)).run(timeout=60)
                self.assertFalse(app.exception)

                provider = next(
                    widget
                    for widget in app.selectbox
                    if widget.key == "assistant_provider"
                )
                self.assertEqual(provider.value, "Ollama (local)")

                app.button(key="start_har_demo").click().run(timeout=60)
                self.assertFalse(app.exception)

                activity_store = app.session_state["activity_store"]
                prediction = activity_store.get_recent_predictions(limit=1)[0]
                action = activity_store.get_recent_actions(limit=1)[0]

                self.assertEqual(prediction["automation_confirmed"], 0)
                self.assertEqual(prediction["automation_success"], 1)
                self.assertEqual(
                    action["prediction_id"],
                    prediction["id"],
                )


if __name__ == "__main__":
    unittest.main()
