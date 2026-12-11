import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from streamlit.testing.v1 import AppTest


PROJECT_ROOT = Path(__file__).resolve().parents[1]
APP_PATH = PROJECT_ROOT / "src" / "ui" / "app.py"


class ActivityDemoTests(unittest.TestCase):
    def test_demo_starts_with_first_scripted_sample_and_saves_prediction(self):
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

                self.assertEqual(prediction["sample_index"], 401)
                self.assertEqual(prediction["predicted_activity"], "WALKING")
                self.assertEqual(prediction["automation_confirmed"], 0)
                self.assertIsNone(prediction["applied_mode"])
                self.assertEqual(activity_store.get_recent_actions(), [])
                overlay_text = "\n".join(
                    [element.value for element in app.markdown]
                    + [element.value for element in app.caption]
                )
                self.assertIn("Last activity", overlay_text)
                self.assertIn("Current activity", overlay_text)
                self.assertIn("WALKING", overlay_text)

    def test_demo_pauses_until_assistant_mode_proposal_is_canceled(self):
        with tempfile.TemporaryDirectory() as temp_dir, patch.dict(
            os.environ,
            {"SMART_HOME_DB_PATH": str(Path(temp_dir) / "approval.db")},
        ):
            app = AppTest.from_file(str(APP_PATH)).run(timeout=60)
            app.button(key="start_har_demo").click().run(timeout=60)
            self.assertTrue(app.session_state["har_demo_running"])

            agent = Mock(model="test-model", source="Test assistant")
            app.session_state["assistant_agent"] = agent
            app.session_state["gemini_messages"] = []
            app.session_state["pending_gemini_mode"] = "REST"
            app.run(timeout=60)

            self.assertFalse(app.exception)
            self.assertFalse(app.session_state["har_demo_running"])
            self.assertTrue(app.session_state["har_demo_approval_resume"])
            self.assertTrue(app.button(key="resume_har_demo").disabled)
            self.assertTrue(
                any(
                    "action awaits your approval" in element.value
                    for element in app.info
                )
            )

            app.button(key="cancel_gemini_mode").click().run(timeout=60)

            self.assertFalse(app.exception)
            self.assertTrue(app.session_state["har_demo_running"])
            self.assertFalse(app.session_state["har_demo_approval_resume"])
            agent.record_mode_result.assert_called_once_with(
                "REST",
                applied=False,
            )

    def test_demo_pauses_until_manual_unlock_request_is_canceled(self):
        with tempfile.TemporaryDirectory() as temp_dir, patch.dict(
            os.environ,
            {"SMART_HOME_DB_PATH": str(Path(temp_dir) / "unlock.db")},
        ):
            app = AppTest.from_file(str(APP_PATH)).run(timeout=60)
            app.button(key="start_har_demo").click().run(timeout=60)
            app.button(key="request_unlock").click().run(timeout=60)

            self.assertFalse(app.exception)
            self.assertFalse(app.session_state["har_demo_running"])
            self.assertTrue(app.session_state["har_demo_approval_resume"])
            self.assertTrue(app.button(key="resume_har_demo").disabled)

            app.button(key="cancel_unlock").click().run(timeout=60)

            self.assertFalse(app.exception)
            self.assertTrue(app.session_state["har_demo_running"])
            self.assertFalse(app.session_state["har_demo_approval_resume"])

    def test_sustained_stairs_pause_until_user_confirms_away(self):
        with tempfile.TemporaryDirectory() as temp_dir, patch.dict(
            os.environ,
            {"SMART_HOME_DB_PATH": str(Path(temp_dir) / "checkin.db")},
        ):
            app = AppTest.from_file(str(APP_PATH)).run(timeout=60)
            app.button(key="start_har_demo").click().run(timeout=60)
            app.session_state["har_demo_cursor"] = 23
            app.session_state["har_demo_recent_activities"] = [
                "WALKING_DOWNSTAIRS",
                "WALKING_DOWNSTAIRS",
            ]
            app.session_state["current_home_mode"] = "ACTIVE"
            app.session_state["har_demo_last_refresh_count"] = -1
            app.session_state["har_demo_running"] = True
            app.run(timeout=60)

            pending = app.session_state["har_demo_pending_checkin"]
            self.assertEqual(pending["activity"], "WALKING_DOWNSTAIRS")
            self.assertEqual(pending["streak"], 3)
            self.assertFalse(app.session_state["har_demo_running"])
            warning_text = "\n".join(item.value for item in app.warning)
            self.assertIn("Are you leaving?", warning_text)
            self.assertNotIn("3 consecutive", warning_text)
            self.assertNotIn("The demo is paused until you decide", warning_text)
            self.assertTrue(
                app.session_state["home"]
                .devices["main_door_lock"]
                .get_state()["locked"]
            )

            app.button(key="confirm_har_demo_away").click().run(timeout=60)

            self.assertFalse(app.exception)
            self.assertEqual(app.session_state["current_home_mode"], "AWAY")
            self.assertIsNone(app.session_state["har_demo_pending_checkin"])
            self.assertTrue(
                app.session_state["home"]
                .devices["main_door_lock"]
                .get_state()["locked"]
            )
            predictions = app.session_state[
                "activity_store"
            ].get_recent_predictions(limit=10)
            prediction = next(
                item for item in predictions if item["applied_mode"] == "AWAY"
            )
            self.assertEqual(prediction["automation_confirmed"], 1)
            self.assertEqual(prediction["applied_mode"], "AWAY")

    def test_sedentary_reminder_fires_at_four_consecutive_samples(self):
        with tempfile.TemporaryDirectory() as temp_dir, patch.dict(
            os.environ,
            {"SMART_HOME_DB_PATH": str(Path(temp_dir) / "sedentary.db")},
        ):
            app = AppTest.from_file(str(APP_PATH)).run(timeout=60)
            app.button(key="start_har_demo").click().run(timeout=60)
            app.session_state["har_demo_cursor"] = 4
            app.session_state["har_demo_recent_activities"] = [
                "SITTING",
                "LAYING",
                "SITTING",
            ]
            app.session_state["har_demo_last_refresh_count"] = -1
            app.session_state["har_demo_running"] = True
            app.run(timeout=60)

            self.assertFalse(app.exception)
            reminder = app.session_state["latest_sedentary_reminder"]
            self.assertEqual(reminder["streak"], 4)
            self.assertEqual(reminder["activity"], "SITTING")
            saved = app.session_state[
                "activity_store"
            ].get_recent_sedentary_reminders(limit=1)[0]
            self.assertEqual(saved["sedentary_streak"], 4)
            self.assertEqual(saved["activity"], "SITTING")
            self.assertTrue(
                any(
                    "Sedentary reminder" in element.value
                    for element in app.info
                )
            )

            app.button(key="dismiss_sedentary_reminder").click().run(
                timeout=60
            )

            self.assertFalse(app.exception)
            self.assertIsNone(
                app.session_state["latest_sedentary_reminder"]
            )
            self.assertFalse(
                any(
                    "Sedentary reminder" in element.value
                    for element in app.info
                )
            )

    def test_declining_away_resumes_without_repeating_same_checkin(self):
        with tempfile.TemporaryDirectory() as temp_dir, patch.dict(
            os.environ,
            {"SMART_HOME_DB_PATH": str(Path(temp_dir) / "decline.db")},
        ):
            app = AppTest.from_file(str(APP_PATH)).run(timeout=60)
            app.button(key="start_har_demo").click().run(timeout=60)
            app.session_state["har_demo_cursor"] = 23
            app.session_state["har_demo_recent_activities"] = [
                "WALKING_DOWNSTAIRS",
                "WALKING_DOWNSTAIRS",
            ]
            app.session_state["current_home_mode"] = "ACTIVE"
            app.session_state["har_demo_last_refresh_count"] = -1
            app.session_state["har_demo_running"] = True
            app.run(timeout=60)

            app.button(key="continue_har_demo_without_away").click().run(
                timeout=60
            )

            self.assertFalse(app.exception)
            self.assertTrue(app.session_state["har_demo_running"])
            self.assertIsNone(app.session_state["har_demo_pending_checkin"])
            self.assertEqual(
                app.session_state["har_demo_suppressed_checkin_activity"],
                "WALKING_DOWNSTAIRS",
            )
            self.assertEqual(app.session_state["current_home_mode"], "ACTIVE")


if __name__ == "__main__":
    unittest.main()
