import sqlite3
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from src.storage.activity_store import ActivityStore


class ActivityStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.store = ActivityStore(Path(self.temp_dir.name) / "test.db")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_records_prediction_and_confirmed_automation(self):
        prediction_id = self.store.record_prediction(
            sample_index=12,
            predicted_activity="SITTING",
            actual_activity="SITTING",
            confidence=0.95,
        )

        pending = self.store.get_recent_predictions()[0]
        self.assertEqual(pending["automation_confirmed"], 0)
        self.assertIsNone(pending["applied_mode"])

        self.store.record_automation(prediction_id, "RELAX", True)
        saved = self.store.get_recent_predictions()[0]

        self.assertEqual(saved["automation_confirmed"], 1)
        self.assertEqual(saved["applied_mode"], "RELAX")
        self.assertEqual(saved["automation_success"], 1)

    def test_records_automatic_automation_without_claiming_user_confirmation(self):
        prediction_id = self.store.record_prediction(
            sample_index=12,
            predicted_activity="SITTING",
            actual_activity="SITTING",
            confidence=0.95,
        )

        self.store.record_automation(
            prediction_id,
            "RELAX",
            True,
            confirmed=False,
        )
        saved = self.store.get_recent_predictions()[0]

        self.assertEqual(saved["automation_confirmed"], 0)
        self.assertEqual(saved["applied_mode"], "RELAX")
        self.assertEqual(saved["automation_success"], 1)

    def test_rejects_unknown_prediction_id(self):
        with self.assertRaises(ValueError):
            self.store.record_automation(999, "RELAX", True)

    def test_checks_saved_prediction_ids(self):
        self.assertFalse(self.store.has_prediction(None))

        prediction_id = self.store.record_prediction(
            sample_index=1,
            predicted_activity="STANDING",
            actual_activity="STANDING",
            confidence=0.9,
        )

        self.assertTrue(self.store.has_prediction(prediction_id))
        self.assertFalse(self.store.has_prediction(prediction_id + 1))

    def test_rejects_non_positive_history_limit(self):
        with self.assertRaises(ValueError):
            self.store.get_recent_predictions(0)

    def test_activity_history_uses_inclusive_seoul_dates(self):
        prediction_id = self.store.record_prediction(
            sample_index=12,
            predicted_activity="SITTING",
            actual_activity="SITTING",
            confidence=0.95,
        )
        today = datetime.now(ZoneInfo("Asia/Seoul")).date().isoformat()

        history = self.store.get_activity_history(today, today)

        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["id"], prediction_id)
        self.assertTrue(history[0]["created_at"].endswith("+09:00"))
        with self.assertRaisesRegex(ValueError, "Start date"):
            self.store.get_activity_history("2026-12-02", "2026-12-01")

    def test_activity_history_includes_utc_rows_on_seoul_calendar_date(self):
        with sqlite3.connect(self.store.db_path) as connection:
            cursor = connection.execute(
                """
                INSERT INTO activity_predictions (
                    created_at,
                    sample_index,
                    predicted_activity,
                    actual_activity,
                    confidence
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    "2026-03-01 15:30:00",
                    12,
                    "SITTING",
                    "SITTING",
                    0.95,
                ),
            )
            prediction_id = cursor.lastrowid

        history = self.store.get_activity_history("2026-03-02", "2026-03-02")

        self.assertEqual([item["id"] for item in history], [prediction_id])
        self.assertEqual(
            history[0]["created_at"],
            "2026-03-02T00:30:00+09:00",
        )

    def test_records_and_returns_sedentary_reminders(self):
        prediction_id = self.store.record_prediction(
            sample_index=12,
            predicted_activity="LAYING",
            actual_activity="LAYING",
            confidence=0.95,
        )
        self.store.record_sedentary_reminder(
            prediction_id,
            "LAYING",
            4,
        )

        reminder = self.store.get_recent_sedentary_reminders()[0]

        self.assertEqual(reminder["prediction_id"], prediction_id)
        self.assertEqual(reminder["activity"], "LAYING")
        self.assertEqual(reminder["sedentary_streak"], 4)
        self.assertTrue(reminder["created_at"].endswith("+09:00"))

    def test_records_changed_device_states(self):
        previous_state = {
            "living_room_light": {"power": "OFF", "brightness": 0}
        }
        current_state = {
            "living_room_light": {"power": "ON", "brightness": 50}
        }

        action_id = self.store.record_action(
            "Manual control",
            "Turn on living room light",
            previous_state,
            current_state,
        )
        action = self.store.get_recent_actions()[0]

        self.assertEqual(action["id"], action_id)
        self.assertEqual(action["source"], "Manual control")
        self.assertEqual(
            action["device_changes"][0]["before"],
            previous_state["living_room_light"],
        )
        self.assertEqual(
            action["device_changes"][0]["after"],
            current_state["living_room_light"],
        )

    def test_does_not_record_no_op_actions(self):
        state = {"living_room_light": {"power": "OFF"}}

        action_id = self.store.record_action(
            "Manual control",
            "Turn off living room light",
            state,
            state,
        )

        self.assertIsNone(action_id)
        self.assertEqual(self.store.get_recent_actions(), [])


if __name__ == "__main__":
    unittest.main()
