import json
import os
import sqlite3
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DB_PATH = PROJECT_ROOT / "smart_home.db"


class ActivityStore:
    """Persists activity predictions and automation outcomes."""

    def __init__(self, db_path=None):
        configured_path = os.getenv("SMART_HOME_DB_PATH")
        self.db_path = Path(db_path or configured_path or DEFAULT_DB_PATH)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _initialize(self):
        with sqlite3.connect(self.db_path) as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS activity_predictions (
                    id INTEGER PRIMARY KEY,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    sample_index INTEGER NOT NULL,
                    predicted_activity TEXT NOT NULL,
                    actual_activity TEXT NOT NULL,
                    confidence REAL NOT NULL
                        CHECK (confidence >= 0 AND confidence <= 1),
                    automation_confirmed INTEGER NOT NULL DEFAULT 0
                        CHECK (automation_confirmed IN (0, 1)),
                    applied_mode TEXT,
                    automation_success INTEGER
                        CHECK (automation_success IN (0, 1))
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS past_actions (
                    id INTEGER PRIMARY KEY,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    source TEXT NOT NULL,
                    description TEXT NOT NULL,
                    prediction_id INTEGER
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS device_changes (
                    id INTEGER PRIMARY KEY,
                    action_id INTEGER NOT NULL,
                    device_id TEXT NOT NULL,
                    before_state TEXT NOT NULL,
                    after_state TEXT NOT NULL,
                    FOREIGN KEY (action_id) REFERENCES past_actions (id)
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS sedentary_reminders (
                    id INTEGER PRIMARY KEY,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    prediction_id INTEGER NOT NULL,
                    activity TEXT NOT NULL,
                    sedentary_streak INTEGER NOT NULL
                        CHECK (sedentary_streak > 0)
                )
                """
            )

    def record_prediction(
        self,
        sample_index,
        predicted_activity,
        actual_activity,
        confidence,
    ):
        with sqlite3.connect(self.db_path) as connection:
            cursor = connection.execute(
                """
                INSERT INTO activity_predictions (
                    sample_index,
                    predicted_activity,
                    actual_activity,
                    confidence
                )
                VALUES (?, ?, ?, ?)
                """,
                (
                    sample_index,
                    predicted_activity,
                    actual_activity,
                    confidence,
                ),
            )
            return cursor.lastrowid

    def record_automation(
        self,
        prediction_id,
        applied_mode,
        success,
        confirmed=True,
    ):
        with sqlite3.connect(self.db_path) as connection:
            cursor = connection.execute(
                """
                UPDATE activity_predictions
                SET automation_confirmed = ?,
                    applied_mode = ?,
                    automation_success = ?
                WHERE id = ?
                """,
                (
                    int(confirmed),
                    applied_mode,
                    int(success),
                    prediction_id,
                ),
            )
            if cursor.rowcount != 1:
                raise ValueError(
                    f"Activity prediction {prediction_id} was not found."
                )

    def has_prediction(self, prediction_id):
        if prediction_id is None:
            return False

        with sqlite3.connect(self.db_path) as connection:
            return connection.execute(
                "SELECT 1 FROM activity_predictions WHERE id = ?",
                (prediction_id,),
            ).fetchone() is not None

    def record_action(
        self,
        source,
        description,
        previous_state,
        current_state,
        prediction_id=None,
    ):
        changes = [
            (
                device_id,
                json.dumps(previous_state.get(device_id, {}), sort_keys=True),
                json.dumps(device_state, sort_keys=True),
            )
            for device_id, device_state in current_state.items()
            if previous_state.get(device_id) != device_state
        ]
        if not changes:
            return None

        with sqlite3.connect(self.db_path) as connection:
            cursor = connection.execute(
                """
                INSERT INTO past_actions (source, description, prediction_id)
                VALUES (?, ?, ?)
                """,
                (source, description, prediction_id),
            )
            action_id = cursor.lastrowid
            connection.executemany(
                """
                INSERT INTO device_changes (
                    action_id,
                    device_id,
                    before_state,
                    after_state
                )
                VALUES (?, ?, ?, ?)
                """,
                [
                    (action_id, device_id, before, after)
                    for device_id, before, after in changes
                ],
            )
            return action_id

    def get_recent_predictions(self, limit=20):
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
            raise ValueError("Limit must be a positive integer.")

        with sqlite3.connect(self.db_path) as connection:
            connection.row_factory = sqlite3.Row
            rows = connection.execute(
                """
                SELECT
                    id,
                    created_at,
                    sample_index,
                    predicted_activity,
                    actual_activity,
                    confidence,
                    automation_confirmed,
                    applied_mode,
                    automation_success
                FROM activity_predictions
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [dict(row) for row in rows]

    def get_activity_history(self, start_date, end_date, limit=100):
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
            raise ValueError("Limit must be a positive integer.")

        start = self._parse_history_date(start_date)
        end = self._parse_history_date(end_date)
        if start > end:
            raise ValueError("Start date must not be after end date.")

        seoul = ZoneInfo("Asia/Seoul")
        utc = timezone.utc
        start_utc = datetime.combine(start, time.min, tzinfo=seoul).astimezone(utc)
        end_utc = datetime.combine(
            end + timedelta(days=1),
            time.min,
            tzinfo=seoul,
        ).astimezone(utc)

        with sqlite3.connect(self.db_path) as connection:
            connection.row_factory = sqlite3.Row
            rows = connection.execute(
                """
                SELECT
                    id,
                    created_at,
                    sample_index,
                    predicted_activity,
                    actual_activity,
                    confidence,
                    automation_confirmed,
                    applied_mode,
                    automation_success
                FROM activity_predictions
                WHERE created_at >= ? AND created_at < ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (
                    start_utc.strftime("%Y-%m-%d %H:%M:%S"),
                    end_utc.strftime("%Y-%m-%d %H:%M:%S"),
                    limit,
                ),
            ).fetchall()
            history = [dict(row) for row in reversed(rows)]
            for prediction in history:
                prediction["created_at"] = self._utc_to_seoul(
                    prediction["created_at"]
                )
            return history

    @staticmethod
    def _parse_history_date(value):
        if not isinstance(value, str):
            raise ValueError("Dates must use the YYYY-MM-DD format.")
        try:
            parsed = date.fromisoformat(value)
        except ValueError as error:
            raise ValueError(
                "Dates must use the YYYY-MM-DD format."
            ) from error
        if parsed.isoformat() != value:
            raise ValueError("Dates must use the YYYY-MM-DD format.")
        return parsed

    def record_sedentary_reminder(
        self,
        prediction_id,
        activity,
        sedentary_streak,
    ):
        if activity not in ("SITTING", "LAYING"):
            raise ValueError("Sedentary reminders require SITTING or LAYING.")
        if (
            not isinstance(sedentary_streak, int)
            or isinstance(sedentary_streak, bool)
            or sedentary_streak < 1
        ):
            raise ValueError("Sedentary streak must be a positive integer.")

        with sqlite3.connect(self.db_path) as connection:
            cursor = connection.execute(
                """
                INSERT INTO sedentary_reminders (
                    prediction_id,
                    activity,
                    sedentary_streak
                )
                VALUES (?, ?, ?)
                """,
                (prediction_id, activity, sedentary_streak),
            )
            return cursor.lastrowid

    def get_recent_sedentary_reminders(self, limit=10):
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
            raise ValueError("Limit must be a positive integer.")

        with sqlite3.connect(self.db_path) as connection:
            connection.row_factory = sqlite3.Row
            rows = connection.execute(
                """
                SELECT
                    id,
                    created_at,
                    prediction_id,
                    activity,
                    sedentary_streak
                FROM sedentary_reminders
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            reminders = [dict(row) for row in rows]
            for reminder in reminders:
                reminder["created_at"] = self._utc_to_seoul(
                    reminder["created_at"]
                )
            return reminders

    def get_recent_actions(self, limit=20):
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
            raise ValueError("Limit must be a positive integer.")

        with sqlite3.connect(self.db_path) as connection:
            connection.row_factory = sqlite3.Row
            actions = [
                dict(row)
                for row in connection.execute(
                    """
                    SELECT id, created_at, source, description, prediction_id
                    FROM past_actions
                    ORDER BY id DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
            ]
            if not actions:
                return []

            action_ids = [action["id"] for action in actions]
            placeholders = ",".join("?" for _ in action_ids)
            changes = connection.execute(
                f"""
                SELECT action_id, device_id, before_state, after_state
                FROM device_changes
                WHERE action_id IN ({placeholders})
                ORDER BY id
                """,
                action_ids,
            ).fetchall()

            changes_by_action = {action_id: [] for action_id in action_ids}
            for row in changes:
                changes_by_action[row["action_id"]].append(
                    {
                        "device_id": row["device_id"],
                        "before": json.loads(row["before_state"]),
                        "after": json.loads(row["after_state"]),
                    }
                )

            for action in actions:
                action["device_changes"] = changes_by_action[action["id"]]
            return actions

    @staticmethod
    def _utc_to_seoul(value):
        stored = datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
        return (
            stored.replace(tzinfo=timezone.utc)
            .astimezone(ZoneInfo("Asia/Seoul"))
            .isoformat()
        )
