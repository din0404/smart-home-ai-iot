import unittest

from src.demo.activity_demo import (
    SCRIPTED_SAMPLE_INDICES,
    STREAK_THRESHOLD,
    compute_activity_streak,
    compute_sedentary_streak,
    get_demo_action,
    get_scripted_sample_indices,
    should_send_sedentary_reminder,
)


class ActivityDemoPolicyTests(unittest.TestCase):
    def test_scripted_order_is_fixed_and_repeats_selected_samples(self):
        first_run = get_scripted_sample_indices(2947)
        second_run = get_scripted_sample_indices(2947)

        self.assertEqual(first_run, second_run)
        self.assertEqual(first_run, list(SCRIPTED_SAMPLE_INDICES))
        self.assertEqual(first_run[:4], [401, 81, 2499, 99])
        self.assertEqual(first_run[4:9], [188] * 5)
        self.assertEqual(first_run[9:16], [1937] * 7)
        self.assertEqual(first_run[-7:], [130] * 7)

    def test_script_requires_all_referenced_dataset_rows(self):
        with self.assertRaisesRegex(ValueError, "at least 2500 rows"):
            get_scripted_sample_indices(2499)

    def test_streak_counts_only_consecutive_matching_activities(self):
        history = ["WALKING", "SITTING", "SITTING"]

        self.assertEqual(compute_activity_streak(history, "SITTING"), 2)
        self.assertEqual(
            compute_activity_streak(history + ["WALKING"], "WALKING"),
            1,
        )

    def test_sedentary_streak_combines_sitting_and_laying(self):
        history = ["WALKING", "SITTING", "LAYING", "SITTING"]

        self.assertEqual(compute_sedentary_streak(history), 3)
        self.assertEqual(
            compute_sedentary_streak(history + ["STANDING"]),
            0,
        )

    def test_sedentary_reminder_repeats_each_four_samples(self):
        self.assertFalse(should_send_sedentary_reminder(3))
        self.assertTrue(should_send_sedentary_reminder(4))
        self.assertFalse(should_send_sedentary_reminder(5))
        self.assertTrue(should_send_sedentary_reminder(8))

    def test_modes_wait_until_the_activity_streak_threshold(self):
        self.assertEqual(
            get_demo_action("LAYING", STREAK_THRESHOLD - 1),
            {"action": "wait", "mode": None},
        )
        self.assertEqual(
            get_demo_action("LAYING", STREAK_THRESHOLD),
            {"action": "apply_mode", "mode": "REST"},
        )

    def test_leaving_requires_confirmation_only_once_while_away(self):
        self.assertEqual(
            get_demo_action("WALKING_DOWNSTAIRS", STREAK_THRESHOLD),
            {"action": "confirm_away", "mode": "AWAY"},
        )
        self.assertEqual(
            get_demo_action(
                "WALKING_DOWNSTAIRS",
                STREAK_THRESHOLD,
                current_mode="AWAY",
            ),
            {"action": "hold", "mode": None},
        )
        self.assertEqual(
            get_demo_action(
                "WALKING_DOWNSTAIRS",
                STREAK_THRESHOLD,
                suppressed_activity="WALKING_DOWNSTAIRS",
            ),
            {"action": "hold", "mode": None},
        )


if __name__ == "__main__":
    unittest.main()
