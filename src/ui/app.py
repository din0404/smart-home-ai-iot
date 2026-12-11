import html
import os
from pathlib import Path

import pandas as pd
import streamlit as st
from google.genai.errors import APIError
from streamlit_autorefresh import st_autorefresh

from src.ai.dashboard_agent import GeminiDashboardAgent
from src.ai.ollama_dashboard_agent import (
    OllamaConnectionError,
    OllamaDashboardAgent,
)
from src.automation.home_automation import HomeAutomation
from src.devices.ac import ACDevice
from src.devices.curtains import CurtainsDevice
from src.devices.door_lock import DoorLockDevice
from src.devices.fan import FanDevice
from src.devices.lighting import LightingDevice
from src.devices.sensors import SensorDevice
from src.demo.activity_demo import (
    SEDENTARY_REMINDER_INTERVAL,
    STREAK_THRESHOLD,
    compute_activity_streak,
    compute_sedentary_streak,
    get_demo_action,
    get_scripted_sample_indices,
    should_send_sedentary_reminder,
)
from src.storage.activity_store import ActivityStore
from src.utils.predict_activity import ACTIVITIES, predict_activity
from src.virtual_iot import VirtualSmartHome

PROJECT_ROOT = Path(__file__).resolve().parents[2]
HAR_TEST_FEATURES = PROJECT_ROOT / "dataset" / "UCI HAR" / "test" / "X_test.txt"
HAR_TEST_LABELS = PROJECT_ROOT / "dataset" / "UCI HAR" / "test" / "y_test.txt"


def get_light_icon_html(state):
    if state["power"] != "ON" or state["brightness"] == 0:
        return '<span style="font-size: 1.5rem;">⚫</span>'

    brightness = state["brightness"]
    if brightness <= 30:
        level_icon = "🕯️"
        base_filter = "brightness(0.85)"
    elif brightness <= 75:
        level_icon = "💡"
        base_filter = "brightness(1.0)"
    else:
        level_icon = "🔆"
        base_filter = "brightness(1.15) drop-shadow(0 0 6px rgba(255, 220, 120, 0.75))"

    color = str(state.get("color", "NEUTRAL")).upper()
    color_filter = {
        "WARM": "sepia(1) saturate(4.5) hue-rotate(-10deg)",
        "NEUTRAL": "grayscale(1) brightness(1.6) contrast(1.15)",
        "COOL": "sepia(1) saturate(6.5) brightness(0.85) contrast(1.25) hue-rotate(200deg)",
        "COLD": "sepia(1) saturate(6.5) brightness(0.85) contrast(1.25) hue-rotate(200deg)",
    }.get(color, "grayscale(1) brightness(1.6) contrast(1.15)")

    combined_filter = f"{base_filter} {color_filter}".strip()
    return (
        f'<span style="display: inline-block; font-size: 1.5rem; '
        f'filter: {combined_filter}; transition: filter 0.2s ease;">'
        f"{level_icon}</span>"
    )


def get_fan_icon(state):
    if state["power"] != "ON":
        return "⏸️"

    speed = str(state.get("speed", "MEDIUM")).upper()
    return {
        "LOW": "🍃",
        "MEDIUM": "💨",
        "HIGH": "🌪️",
    }.get(speed, "💨")


def get_ac_icon(state):
    if state["power"] != "ON":
        return "💤"

    mode = str(state.get("mode", "COOL")).upper()
    return {
        "COOL": "❄️",
        "HEAT": "🔥",
        "FAN": "🌀",
    }.get(mode, "❄️")


def get_curtains_icon(state):
    position = state.get("position", 0)
    if position <= 10:
        return "🌑"
    if position < 90:
        return "🌗"
    return "🌕"


def get_door_icon(state):
    return "🔒" if state.get("locked", True) else "🔓"


def get_temperature_icon(temp_c):
    if temp_c < 16:
        return "🧊"
    if temp_c <= 25:
        return "🌡️"
    if temp_c <= 30:
        return "☀️"
    return "🔥"


def get_motion_icon(motion_detected):
    return "🚨" if motion_detected else "🧘"


def render_selectable_button(
    container,
    label,
    key,
    active,
    on_click,
    args=(),
    **button_kwargs,
):
    if active:
        st.markdown(
            f"""
            <style>
            .st-key-{key} button {{
                border: 2px solid #3B82F6 !important;
                box-shadow: 0 0 10px rgba(59, 130, 246, 0.65), 0 0 20px rgba(59, 130, 246, 0.35) !important;
            }}
            </style>
            """,
            unsafe_allow_html=True,
        )
    container.button(
        label,
        key=key,
        on_click=on_click,
        args=args,
        **button_kwargs,
    )


def render_activity_overlay():
    recent_activities = st.session_state.get("har_demo_recent_activities", [])
    demo_result = st.session_state.get("har_demo_result")
    last_activity = recent_activities[-2] if len(recent_activities) > 1 else "—"
    current_activity = (
        demo_result["activity"] if demo_result else "Waiting for demo"
    )
    st.markdown(
        f"""
        <style>
        .st-key-har_activity_overlay {{
            position: fixed;
            top: 5rem;
            right: 1.25rem;
            z-index: 999;
            width: min(280px, calc(100vw - 2rem));
            height: auto !important;
            min-height: 0 !important;
            flex: 0 0 auto !important;
            align-self: flex-start;
            justify-content: flex-start !important;
            padding: 0.75rem 1rem 2rem;
            border: 1px solid rgba(128, 128, 128, 0.35);
            border-radius: 0.75rem;
            background: var(--secondary-background-color, #1f2937);
            color: var(--text-color, #ffffff);
            box-shadow: 0 6px 20px rgba(0, 0, 0, 0.2);
            pointer-events: none;
        }}
        .st-key-har_activity_overlay [data-testid="stVerticalBlock"] {{
            height: auto !important;
            min-height: 0 !important;
            justify-content: flex-start !important;
            gap: 0 !important;
        }}
        .st-key-har_activity_overlay [data-testid="stMarkdownContainer"] p {{
            margin: 0;
            line-height: 1.45;
        }}
        .har-activity-overlay-label {{
            color: rgba(128, 128, 128, 0.95);
            font-size: 0.85rem;
        }}
        @media (max-width: 640px) {{
            .st-key-har_activity_overlay {{
                top: 4.5rem;
                right: 0.5rem;
                width: min(240px, calc(100vw - 1rem));
            }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )
    with st.container(key="har_activity_overlay"):
        st.markdown(
            "<span class='har-activity-overlay-label'>Last activity</span>"
            f"<br><strong>{html.escape(str(last_activity))}</strong>"
            "<br><br>"
            "<span class='har-activity-overlay-label'>Current activity</span>"
            f"<br><strong>{html.escape(str(current_activity))}</strong>",
            unsafe_allow_html=True,
        )


def initialize_home():
    if "home" not in st.session_state:
        home = VirtualSmartHome()
        for device in (
            LightingDevice(),
            FanDevice(),
            ACDevice(),
            CurtainsDevice(),
            DoorLockDevice(),
            SensorDevice(),
        ):
            home.register_device(device)

        st.session_state.home = home
        st.session_state.automation = HomeAutomation(home)

    return st.session_state.home, st.session_state.automation


def initialize_activity_store():
    activity_store = st.session_state.get("activity_store")
    if not callable(getattr(activity_store, "has_prediction", None)):
        activity_store = ActivityStore()
        st.session_state.activity_store = activity_store
    return activity_store


def connect_assistant(automation, activity_store):
    provider = st.session_state.get("assistant_provider", "Gemini")
    try:
        if provider == "Ollama (local)":
            agent = OllamaDashboardAgent(
                automation,
                activity_store,
                model=st.session_state.get(
                    "ollama_model_input",
                    os.getenv("OLLAMA_MODEL", "qwen2.5:3b"),
                ).strip(),
            )
            agent.check_connection()
        else:
            api_key = (
                st.session_state.get("gemini_api_key_input", "").strip()
                or os.getenv("GEMINI_API_KEY", "").strip()
            )
            if not api_key:
                st.session_state.assistant_connection_error = (
                    "Enter a Gemini API key or set GEMINI_API_KEY in the environment."
                )
                return
            agent = GeminiDashboardAgent(automation, activity_store, api_key)
    except OllamaConnectionError as error:
        st.session_state.assistant_connection_error = str(error)
        return

    st.session_state.assistant_agent = agent
    st.session_state.gemini_api_key_input = ""
    st.session_state.assistant_connection_error = ""
    st.session_state.gemini_messages = []
    st.session_state.pending_gemini_mode = None
    st.session_state.pending_gemini_unlock = False
    st.session_state.assistant_connection_notice = (
        "The API key is used only for this session."
        if provider == "Gemini"
        else f"Connected to local Ollama at {agent.host}."
    )


def run_logged_action(
    home,
    activity_store,
    source,
    description,
    action,
    action_args=(),
    prediction_id=None,
):
    previous_state = home.get_home_state()
    result = action(*action_args)
    current_state = home.get_home_state()
    activity_store.record_action(
        source,
        description,
        previous_state,
        current_state,
        prediction_id,
    )
    return result


def run_logged_home_mode(home, activity_store, automation, mode):
    result = run_logged_action(
        home,
        activity_store,
        "Home mode",
        f"Set home mode to {mode}",
        automation.set_mode,
        (mode,),
    )
    st.session_state.current_home_mode = mode
    return result


def render_power_control(device, key, home, activity_store):
    state = device.get_state()
    is_on = state["power"] == "ON"
    label = "Turn off" if is_on else "Turn on"
    action = device.turn_off if is_on else device.turn_on
    render_selectable_button(
        st,
        label,
        key=f"{key}_power",
        active=is_on,
        on_click=run_logged_action,
        args=(
            home,
            activity_store,
            "Manual control",
            f"{label} {device.device_name}",
            action,
        ),
        width="stretch",
    )


def render_device_heading(title, icon, disabled=False):
    icon_markup = f":material/{icon}:"
    if disabled:
        icon_markup = f"~~{icon_markup}~~"
    st.markdown(f"### {icon_markup} {title}")


def request_unlock():
    st.session_state.unlock_pending = True
    pause_har_demo_for_approval()


def confirm_unlock(home, activity_store, device):
    run_logged_action(
        home,
        activity_store,
        "Manual control",
        "Unlock main door",
        device.unlock,
    )
    st.session_state.unlock_pending = False
    resume_har_demo_after_approval()


def cancel_unlock():
    st.session_state.unlock_pending = False
    resume_har_demo_after_approval()


def confirm_gemini_mode(home, automation, activity_store):
    mode = st.session_state.get("pending_gemini_mode")
    if mode is None:
        raise ValueError("There is no Gemini mode proposal to confirm.")

    run_logged_action(
        home,
        activity_store,
        st.session_state.assistant_agent.source,
        f"Set home mode to {mode}",
        automation.set_mode,
        (mode,),
    )
    st.session_state.current_home_mode = mode
    st.session_state.assistant_agent.record_mode_result(mode, applied=True)
    st.session_state.gemini_messages.append(
        {
            "role": "assistant",
            "content": f"Confirmed. The {mode} mode has been applied.",
        }
    )
    st.session_state.pending_gemini_mode = None
    resume_har_demo_after_approval()


def cancel_gemini_mode():
    mode = st.session_state.get("pending_gemini_mode")
    if mode is None:
        raise ValueError("There is no Gemini mode proposal to cancel.")

    st.session_state.assistant_agent.record_mode_result(mode, applied=False)
    st.session_state.gemini_messages.append(
        {
            "role": "assistant",
            "content": f"The {mode} proposal was canceled. No devices changed.",
        }
    )
    st.session_state.pending_gemini_mode = None
    resume_har_demo_after_approval()


def confirm_gemini_unlock(home, activity_store):
    if not st.session_state.get("pending_gemini_unlock", False):
        raise ValueError("There is no Gemini door unlock request to confirm.")

    run_logged_action(
        home,
        activity_store,
        st.session_state.assistant_agent.source,
        "Unlock main door",
        home.devices["main_door_lock"].unlock,
    )
    st.session_state.assistant_agent.record_unlock_result(applied=True)
    st.session_state.gemini_messages.append(
        {
            "role": "assistant",
            "content": "Confirmed. The main door has been unlocked.",
        }
    )
    st.session_state.pending_gemini_unlock = False
    resume_har_demo_after_approval()


def cancel_gemini_unlock():
    if not st.session_state.get("pending_gemini_unlock", False):
        raise ValueError("There is no Gemini door unlock request to cancel.")

    st.session_state.assistant_agent.record_unlock_result(applied=False)
    st.session_state.gemini_messages.append(
        {
            "role": "assistant",
            "content": "The unlock request was canceled. The door remains locked.",
        }
    )
    st.session_state.pending_gemini_unlock = False
    resume_har_demo_after_approval()


def run_sensor_rules(home, activity_store, automation):
    result = run_logged_action(
        home,
        activity_store,
        "Sensor rules",
        "Apply sensor automation rules",
        automation.apply_sensor_rules,
    )
    st.session_state.sensor_actions = result["actions"]


@st.cache_data
def load_har_test_data(features_path, labels_path):
    features = pd.read_csv(features_path, sep=r"\s+", header=None)
    labels = pd.read_csv(labels_path, header=None)
    return features, labels


def advance_har_demo(
    home,
    automation,
    activity_store,
    test_features,
    test_labels,
):
    cursor = st.session_state.har_demo_cursor
    order = st.session_state.har_demo_order
    if cursor >= len(order):
        st.session_state.har_demo_running = False
        return

    sample_index = order[cursor]
    result = predict_activity(test_features.iloc[sample_index].to_numpy())
    predicted_activity = result["activity"]
    actual_activity = ACTIVITIES[int(test_labels.iloc[sample_index, 0])]
    prediction_id = activity_store.record_prediction(
        sample_index,
        predicted_activity,
        actual_activity,
        result["confidence"],
    )
    recent_activities = st.session_state.setdefault(
        "har_demo_recent_activities", []
    )
    recent_activities.append(predicted_activity)
    streak = compute_activity_streak(recent_activities, predicted_activity)
    sedentary_streak = compute_sedentary_streak(recent_activities)
    if should_send_sedentary_reminder(sedentary_streak):
        activity_store.record_sedentary_reminder(
            prediction_id,
            predicted_activity,
            sedentary_streak,
        )
        st.session_state.latest_sedentary_reminder = {
            "activity": predicted_activity,
            "streak": sedentary_streak,
        }
    suppressed_activity = st.session_state.get(
        "har_demo_suppressed_checkin_activity"
    )
    if suppressed_activity and suppressed_activity != predicted_activity:
        st.session_state.har_demo_suppressed_checkin_activity = None

    action = get_demo_action(
        predicted_activity,
        streak,
        current_mode=st.session_state.get("current_home_mode"),
        suppressed_activity=st.session_state.get(
            "har_demo_suppressed_checkin_activity"
        ),
    )
    applied_mode = None
    if action["action"] == "apply_mode":
        automation_result = run_logged_action(
            home,
            activity_store,
            "Activity demo",
            f"Apply {action['mode']} after sustained {predicted_activity}",
            automation.apply_activity,
            (predicted_activity,),
            prediction_id=prediction_id,
        )
        applied_mode = automation_result.get("selected_mode")
        st.session_state.current_home_mode = applied_mode
        activity_store.record_automation(
            prediction_id,
            applied_mode,
            automation_result["success"],
            confirmed=False,
        )
    elif action["action"] == "confirm_away":
        st.session_state.har_demo_pending_checkin = {
            "prediction_id": prediction_id,
            "sample_index": sample_index,
            "activity": predicted_activity,
            "streak": streak,
        }
        st.session_state.har_demo_running = False

    st.session_state.har_demo_result = {
        "sample_index": sample_index,
        "activity": predicted_activity,
        "actual_activity": actual_activity,
        "confidence": result["confidence"],
        "streak": streak,
        "mode": applied_mode or st.session_state.get("current_home_mode"),
        "prediction_id": prediction_id,
    }
    st.session_state.har_demo_cursor = cursor + 1
    if st.session_state.har_demo_cursor >= len(order):
        st.session_state.har_demo_running = False


def start_har_demo(sample_count):
    st.session_state.har_demo_order = get_scripted_sample_indices(sample_count)
    st.session_state.har_demo_cursor = 0
    st.session_state.har_demo_last_refresh_count = None
    st.session_state.har_demo_result = None
    st.session_state.har_demo_recent_activities = []
    st.session_state.latest_sedentary_reminder = None
    st.session_state.har_demo_pending_checkin = None
    st.session_state.har_demo_suppressed_checkin_activity = None
    st.session_state.har_demo_approval_resume = False
    st.session_state.har_demo_running = True


def resolve_har_demo_checkin(
    home,
    automation,
    activity_store,
    confirm_away,
):
    checkin = st.session_state.get("har_demo_pending_checkin")
    if checkin is None:
        raise ValueError("There is no activity demo confirmation pending.")

    prediction_id = checkin["prediction_id"]
    if confirm_away:
        run_logged_action(
            home,
            activity_store,
            "Activity demo",
            "Confirm AWAY after sustained WALKING_DOWNSTAIRS",
            automation.set_mode,
            ("AWAY",),
            prediction_id=prediction_id,
        )
        activity_store.record_automation(
            prediction_id,
            "AWAY",
            True,
            confirmed=True,
        )
        st.session_state.current_home_mode = "AWAY"
    else:
        activity_store.record_automation(
            prediction_id,
            None,
            False,
            confirmed=False,
        )
        st.session_state.har_demo_suppressed_checkin_activity = checkin[
            "activity"
        ]

    st.session_state.har_demo_pending_checkin = None
    st.session_state.har_demo_last_refresh_count = None
    st.session_state.har_demo_running = True


def pause_har_demo():
    st.session_state.har_demo_running = False
    st.session_state.har_demo_approval_resume = False


def resume_har_demo():
    st.session_state.har_demo_last_refresh_count = None
    st.session_state.har_demo_running = True


def dismiss_sedentary_reminder():
    st.session_state.latest_sedentary_reminder = None


def has_pending_approval():
    return bool(
        st.session_state.get("unlock_pending", False)
        or st.session_state.get("pending_gemini_mode")
        or st.session_state.get("pending_gemini_unlock", False)
        or st.session_state.get("har_demo_pending_checkin")
    )


def pause_har_demo_for_approval():
    if st.session_state.get("har_demo_running", False):
        st.session_state.har_demo_approval_resume = True
        st.session_state.har_demo_last_refresh_count = None
        st.session_state.har_demo_running = False


def resume_har_demo_after_approval():
    if (
        not st.session_state.get("har_demo_approval_resume", False)
        or has_pending_approval()
    ):
        return
    st.session_state.har_demo_approval_resume = False
    st.session_state.har_demo_last_refresh_count = None
    st.session_state.har_demo_running = True


st.set_page_config(page_title="Smart Home", page_icon="🏠", layout="wide")
home, automation = initialize_home()
activity_store = initialize_activity_store()
devices = home.devices
st.session_state.setdefault("har_demo_interval", 1)
st.session_state.setdefault("har_demo_approval_resume", False)
if has_pending_approval():
    pause_har_demo_for_approval()
if st.session_state.get("har_demo_running", False):
    refresh_count = st_autorefresh(
        interval=st.session_state.har_demo_interval * 1000,
        key="har_demo_autorefresh",
    )
    if refresh_count != st.session_state.get("har_demo_last_refresh_count"):
        st.session_state.har_demo_last_refresh_count = refresh_count
        demo_features, demo_labels = load_har_test_data(
            str(HAR_TEST_FEATURES),
            str(HAR_TEST_LABELS),
        )
        advance_har_demo(
            home,
            automation,
            activity_store,
            demo_features,
            demo_labels,
        )

st.title("Smart Home Control Panel")
render_activity_overlay()

current_mode = st.session_state.get("current_home_mode")

st.subheader("Home modes")
mode_columns = st.columns(4)
for column, mode in zip(mode_columns, HomeAutomation.VALID_MODES):
    render_selectable_button(
        column,
        mode,
        key=f"mode_{mode}",
        active=(current_mode == mode),
        on_click=run_logged_home_mode,
        args=(home, activity_store, automation, mode),
        width="stretch",
    )

st.divider()
light, fan, ac = st.columns(3)
curtains, door, sensors = st.columns(3)

with light.container(border=True):
    state = devices["living_room_light"].get_state()
    st.markdown(
        f"### {get_light_icon_html(state)} Living room light",
        unsafe_allow_html=True,
    )
    st.write(f"Power: **{state['power']}** · Brightness: **{state['brightness']}%**")
    render_power_control(
        devices["living_room_light"], "light", home, activity_store
    )
    brightness_columns = st.columns(2)
    brightness_columns[0].button(
        "Dim −10%",
        key="light_dim",
        on_click=run_logged_action,
        args=(
            home,
            activity_store,
            "Manual control",
            "Dim living room light",
            devices["living_room_light"].set_brightness,
            (max(0, state["brightness"] - 10),),
        ),
    )
    brightness_columns[1].button(
        "Brighter +10%",
        key="light_bright",
        on_click=run_logged_action,
        args=(
            home,
            activity_store,
            "Manual control",
            "Brighten living room light",
            devices["living_room_light"].set_brightness,
            (min(100, state["brightness"] + 10),),
        ),
    )
    st.write(f"Color: **{state['color']}**")
    color_columns = st.columns(3)
    for column, color in zip(color_columns, ("WARM", "NEUTRAL", "COOL")):
        render_selectable_button(
            column,
            color.title(),
            key=f"light_color_{color}",
            active=(
                state["power"] == "ON"
                and str(state.get("color", "")).upper() == color
            ),
            on_click=run_logged_action,
            args=(
                home,
                activity_store,
                "Manual control",
                f"Set light color to {color}",
                devices["living_room_light"].set_color,
                (color,),
            ),
        )

with fan.container(border=True):
    state = devices["living_room_fan"].get_state()
    st.subheader(f"{get_fan_icon(state)} Living room fan")
    st.write(f"Power: **{state['power']}** · Speed: **{state['speed']}**")
    render_power_control(devices["living_room_fan"], "fan", home, activity_store)
    speed_columns = st.columns(3)
    for column, speed in zip(speed_columns, ("LOW", "MEDIUM", "HIGH")):
        render_selectable_button(
            column,
            speed.title(),
            key=f"fan_speed_{speed}",
            active=(
                state["power"] == "ON"
                and str(state.get("speed", "")).upper() == speed
            ),
            on_click=run_logged_action,
            args=(
                home,
                activity_store,
                "Manual control",
                f"Set fan speed to {speed}",
                devices["living_room_fan"].set_speed,
                (speed,),
            ),
        )

with ac.container(border=True):
    state = devices["living_room_ac"].get_state()
    st.subheader(f"{get_ac_icon(state)} Air conditioner")
    st.write(
        f"Power: **{state['power']}** · Mode: **{state['mode']}** · "
        f"Set point: **{state['target_temperature']}°C**"
    )
    render_power_control(devices["living_room_ac"], "ac", home, activity_store)
    temperature_columns = st.columns(2)
    temperature_columns[0].button(
        "−1°C",
        key="ac_cooler",
        on_click=run_logged_action,
        args=(
            home,
            activity_store,
            "Manual control",
            "Lower air conditioner set point",
            devices["living_room_ac"].set_temperature,
            (max(16, state["target_temperature"] - 1),),
        ),
    )
    temperature_columns[1].button(
        "+1°C",
        key="ac_warmer",
        on_click=run_logged_action,
        args=(
            home,
            activity_store,
            "Manual control",
            "Raise air conditioner set point",
            devices["living_room_ac"].set_temperature,
            (min(30, state["target_temperature"] + 1),),
        ),
    )
    mode_columns = st.columns(3)
    for column, mode in zip(mode_columns, ("COOL", "HEAT", "FAN")):
        render_selectable_button(
            column,
            mode.title(),
            key=f"ac_mode_{mode}",
            active=(
                state["power"] == "ON"
                and str(state.get("mode", "")).upper() == mode
            ),
            on_click=run_logged_action,
            args=(
                home,
                activity_store,
                "Manual control",
                f"Set air conditioner mode to {mode}",
                devices["living_room_ac"].set_mode,
                (mode,),
            ),
        )

with curtains.container(border=True):
    state = devices["living_room_curtains"].get_state()
    st.subheader(f"{get_curtains_icon(state)} Curtains")
    st.write(f"Status: **{state['status']}** · Position: **{state['position']}%**")
    position_columns = st.columns(3)
    for column, label, position in zip(
        position_columns,
        ("Close", "Half", "Open"),
        (0, 50, 100),
    ):
        render_selectable_button(
            column,
            label,
            key=f"curtains_{position}",
            active=(state.get("position") == position),
            on_click=run_logged_action,
            args=(
                home,
                activity_store,
                "Manual control",
                f"Set curtains to {position}%",
                devices["living_room_curtains"].set_position,
                (position,),
            ),
        )

with door.container(border=True):
    state = devices["main_door_lock"].get_state()
    st.subheader(f"{get_door_icon(state)} Main door")
    st.write(f"Status: **{state['status']}**")
    if state["locked"]:
        st.button(
            "Unlock door",
            key="request_unlock",
            on_click=request_unlock,
            disabled=has_pending_approval(),
        )
        if st.session_state.get("unlock_pending", False):
            st.warning("Confirm that you want to unlock the door.")
            confirm, cancel = st.columns(2)
            confirm.button(
                "Confirm unlock",
                key="confirm_unlock",
                on_click=confirm_unlock,
                args=(home, activity_store, devices["main_door_lock"]),
            )
            cancel.button("Cancel", key="cancel_unlock", on_click=cancel_unlock)
    else:
        st.button(
            "Lock door",
            key="lock_door",
            on_click=run_logged_action,
            args=(
                home,
                activity_store,
                "Manual control",
                "Lock main door",
                devices["main_door_lock"].lock,
            ),
        )

with sensors.container(border=True):
    sensor = devices["living_room_sensors"]
    state = sensor.get_state()
    temp_icon = get_temperature_icon(state["temperature"])
    motion_icon = get_motion_icon(state["motion_detected"])
    st.subheader(f"{motion_icon} Environment sensors")
    st.metric("Temperature", f"{temp_icon} {state['temperature']:.1f}°C")
    st.metric("Humidity", f"💧 {state['humidity']:.0f}%")
    st.metric("Ambient light", f"🌤️ {state['ambient_light']}%")
    st.write(
        f"Motion: {motion_icon} **{'Detected' if state['motion_detected'] else 'None'}**"
    )

    temperature_columns = st.columns(2)
    temperature_columns[0].button(
        "Temperature −1°C",
        key="sensor_cooler",
        on_click=run_logged_action,
        args=(
            home,
            activity_store,
            "Manual control",
            "Lower simulated room temperature",
            sensor.update_temperature,
            (max(-20, state["temperature"] - 1),),
        ),
    )
    temperature_columns[1].button(
        "Temperature +1°C",
        key="sensor_warmer",
        on_click=run_logged_action,
        args=(
            home,
            activity_store,
            "Manual control",
            "Raise simulated room temperature",
            sensor.update_temperature,
            (min(60, state["temperature"] + 1),),
        ),
    )

    sensor_columns = st.columns(2)
    render_selectable_button(
        sensor_columns[0],
        "Toggle motion",
        key="sensor_motion",
        active=bool(state["motion_detected"]),
        on_click=run_logged_action,
        args=(
            home,
            activity_store,
            "Manual control",
            "Toggle simulated motion sensor",
            sensor.detect_motion,
            (not state["motion_detected"],),
        ),
    )
    sensor_columns[1].button(
        "Run sensor rules",
        key="sensor_rules",
        on_click=run_sensor_rules,
        args=(home, activity_store, automation),
    )
    if "sensor_actions" in st.session_state:
        if st.session_state.sensor_actions:
            st.success(" · ".join(st.session_state.sensor_actions))
        else:
            st.info("No sensor rules were triggered.")

st.divider()
st.subheader("AI Assistant")
assistant_agent = st.session_state.get("assistant_agent")
pending_checkin = st.session_state.get("har_demo_pending_checkin")
if pending_checkin:
    st.warning(
        "Are you leaving? Confirming sets AWAY, turns off powered "
        "devices, and locks the door."
    )
    confirm, continue_demo = st.columns(2)
    confirm.button(
        "Confirm AWAY",
        key="confirm_har_demo_away",
        on_click=resolve_har_demo_checkin,
        args=(home, automation, activity_store, True),
    )
    continue_demo.button(
        "Continue without changes",
        key="continue_har_demo_without_away",
        on_click=resolve_har_demo_checkin,
        args=(home, automation, activity_store, False),
    )

sedentary_reminder = st.session_state.get("latest_sedentary_reminder")
if sedentary_reminder:
    reminder_column, dismiss_column = st.columns([8, 1])
    reminder_column.info(
        f"Sedentary reminder: {sedentary_reminder['streak']} consecutive "
        "sedentary samples. Consider standing up and moving around."
    )
    dismiss_column.button(
        "OK",
        key="dismiss_sedentary_reminder",
        on_click=dismiss_sedentary_reminder,
    )

if assistant_agent is None:
    provider = st.selectbox(
        "AI provider",
        ("Ollama (local)", "Gemini"),
        key="assistant_provider",
    )
    if provider == "Gemini":
        st.text_input(
            "Gemini API key",
            type="password",
            key="gemini_api_key_input",
            help="Used for this session only; it is not saved to disk or SQLite.",
        )
        st.caption("Alternatively, set GEMINI_API_KEY in the environment.")
    else:
        st.text_input(
            "Ollama model",
            value=os.getenv("OLLAMA_MODEL", "qwen2.5:3b"),
            key="ollama_model_input",
            help="The model must already be downloaded in Ollama.",
        )
        st.caption(
            "Ollama must be running locally. Install a model with "
            "`ollama pull qwen2.5:3b`."
        )
    st.button(
        "Connect assistant",
        key="connect_assistant",
        on_click=connect_assistant,
        args=(automation, activity_store),
    )
    if st.session_state.get("assistant_connection_error"):
        st.error(st.session_state.assistant_connection_error)
    st.info("Connect an AI provider to ask about the home and its history.")
else:
    st.caption(
        st.session_state.get(
            "assistant_connection_notice",
            "The assistant is connected for this session.",
        )
    )
    for message in st.session_state.get("gemini_messages", []):
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    pending_mode = st.session_state.get("pending_gemini_mode")
    pending_unlock = st.session_state.get("pending_gemini_unlock", False)
    if pending_mode:
        st.warning(
            f"The assistant proposes the **{pending_mode}** mode. "
            "No devices change until you confirm."
        )
        confirm, cancel = st.columns(2)
        confirm.button(
            "Confirm mode",
            key="confirm_gemini_mode",
            on_click=confirm_gemini_mode,
            args=(home, automation, activity_store),
        )
        cancel.button(
            "Cancel proposal",
            key="cancel_gemini_mode",
            on_click=cancel_gemini_mode,
        )
    if pending_unlock:
        st.warning(
            "The assistant requests to unlock the main door. "
            "The door remains locked until you confirm."
        )
        confirm, cancel = st.columns(2)
        confirm.button(
            "Confirm door unlock",
            key="confirm_gemini_unlock",
            on_click=confirm_gemini_unlock,
            args=(home, activity_store),
        )
        cancel.button(
            "Cancel door unlock",
            key="cancel_gemini_unlock",
            on_click=cancel_gemini_unlock,
        )
    with st.container():
        prompt = st.chat_input(
            "Ask about or control the home",
            key="gemini_chat_input",
            disabled=has_pending_approval(),
        )
    if prompt:
        st.session_state.gemini_messages.append(
            {"role": "user", "content": prompt}
        )
        try:
            result = assistant_agent.ask(prompt)
        except APIError as error:
            assistant_message = f"Gemini API error: {error}"
        except OllamaConnectionError as error:
            assistant_message = f"Ollama error: {error}"
        else:
            assistant_message = result["text"]
            if result["pending_mode"]:
                st.session_state.pending_gemini_mode = result["pending_mode"]
            if result["pending_unlock"]:
                st.session_state.pending_gemini_unlock = True
            if result["pending_mode"] or result["pending_unlock"]:
                pause_har_demo_for_approval()

        st.session_state.gemini_messages.append(
            {"role": "assistant", "content": assistant_message}
        )
        st.rerun()

st.divider()
st.subheader("Human activity recognition demo")
st.caption(
    "Follow a fixed sequence of activities. Each mode changes only after "
    f"{STREAK_THRESHOLD} consecutive matching predictions; "
    "leaving requires confirmation."
)

if not HAR_TEST_FEATURES.is_file() or not HAR_TEST_LABELS.is_file():
    st.warning(
        "UCI-HAR test files were not found. Extract the dataset to "
        "`dataset/UCI HAR/` to enable this demo."
    )
else:
    test_features, test_labels = load_har_test_data(
        str(HAR_TEST_FEATURES),
        str(HAR_TEST_LABELS),
    )
    control_columns = st.columns([1, 1, 1, 1])
    control_columns[0].number_input(
        "Interval (seconds)",
        min_value=1,
        max_value=60,
        step=1,
        key="har_demo_interval",
    )
    demo_order = st.session_state.get("har_demo_order", [])
    demo_cursor = st.session_state.get("har_demo_cursor", 0)
    demo_started = bool(demo_order)
    demo_finished = demo_started and demo_cursor >= len(demo_order)
    demo_running = st.session_state.get("har_demo_running", False)
    pending_checkin = st.session_state.get("har_demo_pending_checkin")
    approval_pending = has_pending_approval()

    if not pending_checkin:
        if not demo_started:
            control_columns[1].button(
                "Start demo",
                key="start_har_demo",
                on_click=start_har_demo,
                args=(len(test_features),),
                disabled=approval_pending,
            )
        elif demo_running:
            control_columns[1].button(
                "Pause",
                key="pause_har_demo",
                on_click=pause_har_demo,
            )
            control_columns[2].button(
                "Restart",
                key="restart_har_demo",
                on_click=start_har_demo,
                args=(len(test_features),),
                disabled=approval_pending,
            )
        elif demo_finished:
            st.success("The scripted activity sequence is complete.")
            control_columns[1].button(
                "Restart",
                key="restart_har_demo",
                on_click=start_har_demo,
                args=(len(test_features),),
                disabled=approval_pending,
            )
        else:
            if approval_pending:
                st.info(
                    "Demo paused while an action awaits your approval. "
                    "It will resume after you confirm or cancel."
                )
            else:
                st.info(
                    f"Demo paused at sample {demo_cursor} of {len(demo_order)}."
                )
            control_columns[1].button(
                "Resume",
                key="resume_har_demo",
                on_click=resume_har_demo,
                disabled=approval_pending,
            )
            control_columns[2].button(
                "Restart",
                key="restart_har_demo",
                on_click=start_har_demo,
                args=(len(test_features),),
                disabled=approval_pending,
            )

    demo_result = st.session_state.get("har_demo_result")
    if demo_result:
        demo_columns = st.columns(5)
        demo_columns[0].metric("Predicted activity", demo_result["activity"])
        demo_columns[1].metric("Dataset label", demo_result["actual_activity"])
        demo_columns[2].metric("Confidence", f"{demo_result['confidence']:.1%}")
        demo_columns[3].metric("Activity streak", demo_result["streak"])
        demo_columns[4].metric("Home mode", demo_result["mode"] or "—")
st.divider()
with st.expander("Recent activity history", expanded=False):
    history = activity_store.get_recent_predictions()
    if history:
        history_frame = pd.DataFrame(history).rename(
            columns={
                "id": "ID",
                "created_at": "Timestamp",
                "sample_index": "Sample",
                "predicted_activity": "Predicted activity",
                "actual_activity": "Dataset label",
                "confidence": "Confidence",
                "automation_confirmed": "User confirmed",
                "applied_mode": "Applied mode",
                "automation_success": "Automation succeeded",
            }
        )
        history_frame["Confidence"] = history_frame["Confidence"].map(
            lambda value: f"{value:.1%}"
        )
        history_frame["User confirmed"] = history_frame["User confirmed"].map(
            {0: "No", 1: "Yes"}
        )
        history_frame["Automation succeeded"] = history_frame[
            "Automation succeeded"
        ].map({0: "No", 1: "Yes"})
        st.dataframe(history_frame, hide_index=True, width="stretch")
    else:
        st.info("Start the activity demo to populate this history.")

st.divider()
with st.expander("Past Actions", expanded=False):
    past_actions = activity_store.get_recent_actions()
    if past_actions:
        for action in past_actions:
            title = (
                f"{action['created_at']} · {action['source']} · "
                f"{action['description']}"
            )
            with st.expander(title, key=f"past_action_{action['id']}"):
                for change in action["device_changes"]:
                    st.markdown(f"**{change['device_id']}**")
                    before = change["before"]
                    after = change["after"]
                    details = [
                        f"{field.replace('_', ' ').title()}: "
                        f"{before.get(field, '—')} → {value}"
                        for field, value in after.items()
                        if before.get(field) != value
                    ]
                    st.write(" · ".join(details))
    else:
        st.info("No device changes have been recorded yet.")