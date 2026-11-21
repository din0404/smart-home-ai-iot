import streamlit as st

from src.automation.home_automation import HomeAutomation
from src.devices.ac import ACDevice
from src.devices.curtains import CurtainsDevice
from src.devices.door_lock import DoorLockDevice
from src.devices.fan import FanDevice
from src.devices.lighting import LightingDevice
from src.devices.sensors import SensorDevice
from src.virtual_iot import VirtualSmartHome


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


def render_power_control(device, key):
    is_on = device.get_state()["power"] == "ON"
    label = "Turn off" if is_on else "Turn on"
    action = device.turn_off if is_on else device.turn_on
    st.button(
        label,
        key=f"{key}_power",
        use_container_width=True,
        on_click=action,
    )


def request_unlock():
    st.session_state.unlock_pending = True


def confirm_unlock(device):
    device.unlock()
    st.session_state.unlock_pending = False


def cancel_unlock():
    st.session_state.unlock_pending = False


def run_sensor_rules(automation):
    result = automation.apply_sensor_rules()
    st.session_state.sensor_actions = result["actions"]


st.set_page_config(page_title="Smart Home", page_icon="🏠", layout="wide")
home, automation = initialize_home()
devices = home.devices

st.title("Smart Home Control Panel")
st.caption("Virtual device simulation. State is kept for this browser session.")

st.subheader("Home modes")
mode_columns = st.columns(4)
for column, mode in zip(mode_columns, HomeAutomation.VALID_MODES):
    column.button(
        mode,
        key=f"mode_{mode}",
        use_container_width=True,
        on_click=automation.set_mode,
        args=(mode,),
    )

st.divider()
light, fan, ac = st.columns(3)
curtains, door, sensors = st.columns(3)

with light.container(border=True):
    state = devices["living_room_light"].get_state()
    st.subheader("Living room light")
    st.write(f"Power: **{state['power']}** · Brightness: **{state['brightness']}%**")
    render_power_control(devices["living_room_light"], "light")
    brightness_columns = st.columns(2)
    brightness_columns[0].button(
        "Dim −10%",
        key="light_dim",
        on_click=devices["living_room_light"].set_brightness,
        args=(max(0, state["brightness"] - 10),),
    )
    brightness_columns[1].button(
        "Brighter +10%",
        key="light_bright",
        on_click=devices["living_room_light"].set_brightness,
        args=(min(100, state["brightness"] + 10),),
    )
    st.write(f"Color: **{state['color']}**")
    color_columns = st.columns(3)
    for column, color in zip(color_columns, ("WARM", "NEUTRAL", "COOL")):
        column.button(
            color.title(),
            key=f"light_color_{color}",
            on_click=devices["living_room_light"].set_color,
            args=(color,),
        )

with fan.container(border=True):
    state = devices["living_room_fan"].get_state()
    st.subheader("Living room fan")
    st.write(f"Power: **{state['power']}** · Speed: **{state['speed']}**")
    render_power_control(devices["living_room_fan"], "fan")
    speed_columns = st.columns(3)
    for column, speed in zip(speed_columns, ("LOW", "MEDIUM", "HIGH")):
        column.button(
            speed.title(),
            key=f"fan_speed_{speed}",
            on_click=devices["living_room_fan"].set_speed,
            args=(speed,),
        )

with ac.container(border=True):
    state = devices["living_room_ac"].get_state()
    st.subheader("Air conditioner")
    st.write(
        f"Power: **{state['power']}** · Mode: **{state['mode']}** · "
        f"Set point: **{state['target_temperature']}°C**"
    )
    render_power_control(devices["living_room_ac"], "ac")
    temperature_columns = st.columns(2)
    temperature_columns[0].button(
        "−1°C",
        key="ac_cooler",
        on_click=devices["living_room_ac"].set_temperature,
        args=(max(16, state["target_temperature"] - 1),),
    )
    temperature_columns[1].button(
        "+1°C",
        key="ac_warmer",
        on_click=devices["living_room_ac"].set_temperature,
        args=(min(30, state["target_temperature"] + 1),),
    )
    mode_columns = st.columns(3)
    for column, mode in zip(mode_columns, ("COOL", "HEAT", "FAN")):
        column.button(
            mode.title(),
            key=f"ac_mode_{mode}",
            on_click=devices["living_room_ac"].set_mode,
            args=(mode,),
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
            on_click=devices["living_room_curtains"].set_position,
            args=(position,),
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
                args=(devices["main_door_lock"],),
            )
            cancel.button("Cancel", key="cancel_unlock", on_click=cancel_unlock)
    else:
        st.button(
            "Lock door",
            key="lock_door",
            on_click=devices["main_door_lock"].lock,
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
        on_click=sensor.update_temperature,
        args=(max(-20, state["temperature"] - 1),),
    )
    temperature_columns[1].button(
        "Temperature +1°C",
        key="sensor_warmer",
        on_click=sensor.update_temperature,
        args=(min(60, state["temperature"] + 1),),
    )

    sensor_columns = st.columns(2)
    sensor_columns[0].button(
        "Toggle motion",
        key="sensor_motion",
        on_click=sensor.detect_motion,
        args=(not state["motion_detected"],),
    )
    sensor_columns[1].button(
        "Run sensor rules",
        key="sensor_rules",
        on_click=run_sensor_rules,
        args=(automation,),
    )
    if "sensor_actions" in st.session_state:
        if st.session_state.sensor_actions:
            st.success(" · ".join(st.session_state.sensor_actions))
        else:
            st.info("No sensor rules were triggered.")
