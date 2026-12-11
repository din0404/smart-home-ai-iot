STREAK_THRESHOLD = 3
SEDENTARY_ACTIVITIES = frozenset({"SITTING", "LAYING"})
SEDENTARY_REMINDER_INTERVAL = 4

SCRIPTED_SAMPLE_INDICES = (
    401,
    81,
    2499,
    99,
    188,
    188,
    188,
    188,
    188,
    1937,
    1937,
    1937,
    1937,
    1937,
    1937,
    1937,
    188,
    188,
    178,
    177,
    177,
    130,
    130,
    130,
    130,
    130,
    130,
    130,
)

ACTIVITY_MODES = {
    "WALKING": "ACTIVE",
    "WALKING_UPSTAIRS": "ACTIVE",
    "WALKING_DOWNSTAIRS": "AWAY",
    "STANDING": "ACTIVE",
    "SITTING": "RELAX",
    "LAYING": "REST",
}


def get_scripted_sample_indices(total_samples):
    if total_samples <= 0:
        return []
    if max(SCRIPTED_SAMPLE_INDICES) >= total_samples:
        raise ValueError(
            "The UCI-HAR test dataset does not contain all scripted sample "
            f"indices; expected at least {max(SCRIPTED_SAMPLE_INDICES) + 1} rows."
        )
    return list(SCRIPTED_SAMPLE_INDICES)


def compute_activity_streak(history, latest_activity):
    streak = 0
    for activity in reversed(history):
        if activity != latest_activity:
            break
        streak += 1
    return streak


def compute_sedentary_streak(history):
    streak = 0
    for activity in reversed(history):
        if activity not in SEDENTARY_ACTIVITIES:
            break
        streak += 1
    return streak


def should_send_sedentary_reminder(streak):
    return (
        streak > 0
        and streak % SEDENTARY_REMINDER_INTERVAL == 0
    )


def get_demo_action(
    activity,
    streak,
    current_mode=None,
    suppressed_activity=None,
):
    if streak < STREAK_THRESHOLD:
        return {"action": "wait", "mode": None}

    mode = ACTIVITY_MODES.get(activity)
    if mode is None:
        return {"action": "wait", "mode": None}
    if activity == "WALKING_DOWNSTAIRS":
        if current_mode == "AWAY" or suppressed_activity == activity:
            return {"action": "hold", "mode": None}
        return {"action": "confirm_away", "mode": "AWAY"}

    return {"action": "apply_mode", "mode": mode}
