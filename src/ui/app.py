from pathlib import Path

import pandas as pd
import streamlit as st

from src.automation.home_automation import HomeAutomation
from src.devices.ac import ACDevice
from src.devices.curtains import CurtainsDevice
from src.devices.door_lock import DoorLockDevice
from src.devices.fan import FanDevice
from src.devices.lighting import LightingDevice
from src.devices.sensors import SensorDevice
from src.storage.activity_store import ActivityStore
from src.utils.predict_activity import ACTIVITIES, predict_activity
from src.virtual_iot import VirtualSmartHome

PROJECT_ROOT = Path(__file__).resolve().parents[2]
HAR_TEST_FEATURES = PROJECT_ROOT / "dataset" / "UCI HAR" / "test" / "X_test.txt"
HAR_TEST_LABELS = PROJECT_ROOT / "dataset" / "UCI HAR" / "test" / "y_test.txt"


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
    if "activity_store" not in st.session_state:
        st.session_state.activity_store = ActivityStore()
    return st.session_state.activity_store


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


def render_power_control(device, key, home, activity_store):
    is_on = device.get_state()["power"] == "ON"
    label = "Turn off" if is_on else "Turn on"
    action = device.turn_off if is_on else device.turn_on
    st.button(
        label,
        key=f"{key}_power",
        width="stretch",
        on_click=run_logged_action,
        args=(
            home,
            activity_store,
            "Manual control",
            f"{label} {device.device_name}",
            action,
        ),
    )


def request_unlock():
    st.session_state.unlock_pending = True


def confirm_unlock(home, activity_store, device):
    run_logged_action(
        home,
        activity_store,
        "Manual control",
        "Unlock main door",
        device.unlock,
    )
    st.session_state.unlock_pending = False


def cancel_unlock():
    st.session_state.unlock_pending = False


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


def apply_predicted_activity(
    home,
    automation,
    activity_store,
    prediction_id,
    activity,
    sample_index,
):
    result = run_logged_action(
        home,
        activity_store,
        "Activity recognition",
        f"Apply {activity} automation",
        automation.apply_activity,
        (activity,),
        prediction_id,
    )
    activity_store.record_automation(
        prediction_id,
        result.get("selected_mode"),
        result["success"],
    )
    st.session_state.har_automation_result = {
        "sample_index": sample_index,
        **result,
    }


st.set_page_config(page_title="Smart Home", page_icon="🏠", layout="wide")
home, automation = initialize_home()
activity_store = initialize_activity_store()
devices = home.devices

st.title("Smart Home Control Panel")
st.caption("Virtual device simulation. State is kept for this browser session.")

st.subheader("Home modes")
mode_columns = st.columns(4)
for column, mode in zip(mode_columns, HomeAutomation.VALID_MODES):
    column.button(
        mode,
        key=f"mode_{mode}",
        width="stretch",
        on_click=run_logged_action,
        args=(
            home,
            activity_store,
            "Home mode",
            f"Set home mode to {mode}",
            automation.set_mode,
            (mode,),
        ),
    )

st.divider()
light, fan, ac = st.columns(3)
curtains, door, sensors = st.columns(3)

with light.container(border=True):
    state = devices["living_room_light"].get_state()
    st.subheader("Living room light")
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
        column.button(
            color.title(),
            key=f"light_color_{color}",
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
    st.subheader("Living room fan")
    st.write(f"Power: **{state['power']}** · Speed: **{state['speed']}**")
    render_power_control(devices["living_room_fan"], "fan", home, activity_store)
    speed_columns = st.columns(3)
    for column, speed in zip(speed_columns, ("LOW", "MEDIUM", "HIGH")):
        column.button(
            speed.title(),
            key=f"fan_speed_{speed}",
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
    st.subheader("Air conditioner")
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
        column.button(
            mode.title(),
            key=f"ac_mode_{mode}",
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
    st.subheader("Curtains")
    st.write(f"Status: **{state['status']}** · Position: **{state['position']}%**")
    position_columns = st.columns(3)
    for column, label, position in zip(
        position_columns,
        ("Close", "Half", "Open"),
        (0, 50, 100),
    ):
        column.button(
            label,
            key=f"curtains_{position}",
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
    st.subheader("Main door")
    st.write(f"Status: **{state['status']}**")
    if state["locked"]:
        st.button(
            "Unlock door",
            key="request_unlock",
            on_click=request_unlock,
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
    st.subheader("Environment sensors")
    st.metric("Temperature", f"{state['temperature']:.1f}°C")
    st.metric("Humidity", f"{state['humidity']:.0f}%")
    st.metric("Ambient light", f"{state['ambient_light']}%")
    st.write(f"Motion: **{'Detected' if state['motion_detected'] else 'None'}**")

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
    sensor_columns[0].button(
        "Toggle motion",
        key="sensor_motion",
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
st.subheader("Human activity recognition demo")
st.caption(
    "Replay a labeled UCI-HAR test sample through the model. "
    "The prediction only controls devices after you confirm."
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
    sample_index = st.number_input(
        "Test sample index",
        min_value=0,
        max_value=len(test_features) - 1,
        value=0,
        step=1,
    )
    sample_index = int(sample_index)

    if st.button("Predict activity", key="predict_activity"):
        result = predict_activity(test_features.iloc[sample_index].to_numpy())
        actual_activity = ACTIVITIES[int(test_labels.iloc[sample_index, 0])]
        prediction_id = activity_store.record_prediction(
            sample_index,
            result["activity"],
            actual_activity,
            result["confidence"],
        )
        st.session_state.har_prediction = {
            "id": prediction_id,
            "sample_index": sample_index,
            "activity": result["activity"],
            "confidence": result["confidence"],
            "actual_activity": actual_activity,
        }
        st.session_state.pop("har_automation_result", None)

    prediction = st.session_state.get("har_prediction")
    if (
        not isinstance(prediction, dict)
        or prediction.get("sample_index") != sample_index
    ):
        st.info("No saved prediction for this sample. Click Predict activity.")
    elif not activity_store.has_prediction(prediction.get("id")):
        st.info(
            "This prediction is not saved in the history. "
            "Run Predict activity again before applying it."
        )
    else:
        prediction_columns = st.columns(3)
        prediction_columns[0].metric("Predicted activity", prediction["activity"])
        prediction_columns[1].metric(
            "Dataset label", prediction["actual_activity"]
        )
        prediction_columns[2].metric(
            "Confidence", f"{prediction['confidence']:.1%}"
        )

        st.button(
            "Apply activity automation",
            key="apply_predicted_activity",
            on_click=apply_predicted_activity,
            args=(
                home,
                automation,
                activity_store,
                prediction["id"],
                prediction["activity"],
                sample_index,
            ),
        )

    automation_result = st.session_state.get("har_automation_result")
    if automation_result and automation_result["sample_index"] == sample_index:
        if automation_result["success"]:
            st.success(
                f"{automation_result['detected_activity']} applied as "
                f"{automation_result['selected_mode']} mode."
            )
        else:
            st.warning(automation_result["message"])

st.divider()
st.subheader("Recent activity history")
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
            "automation_confirmed": "Confirmed",
            "applied_mode": "Applied mode",
            "automation_success": "Automation succeeded",
        }
    )
    history_frame["Confidence"] = history_frame["Confidence"].map(
        lambda value: f"{value:.1%}"
    )
    history_frame["Confirmed"] = history_frame["Confirmed"].map(
        {0: "No", 1: "Yes"}
    )
    history_frame["Automation succeeded"] = history_frame[
        "Automation succeeded"
    ].map({0: "No", 1: "Yes"})
    st.dataframe(history_frame, hide_index=True, width="stretch")
else:
    st.info("No activity predictions have been saved yet.")

st.divider()
st.subheader("Past Actions")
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
