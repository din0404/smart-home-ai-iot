from datetime import datetime
from zoneinfo import ZoneInfo

from src.utils.open_meteo import OpenMeteoClient


class DashboardAgentBase:
    """Shared home actions and confirmation handling for chat providers."""

    def __init__(
        self,
        automation,
        activity_store,
        source="AI assistant",
    ):
        self.automation = automation
        self.activity_store = activity_store
        self.source = source
        self.weather = OpenMeteoClient()
        self.pending_mode = None
        self.pending_unlock = False
        self.application_update = None

    def _execute_tool(self, name, args):
        devices = self.automation.home.devices
        if name == "get_home_state":
            return self.automation.home.get_home_state()
        if name == "get_current_time":
            current_time = datetime.now(ZoneInfo("Asia/Seoul"))
            return {
                "timezone": "Asia/Seoul",
                "date": current_time.date().isoformat(),
                "time": current_time.strftime("%H:%M:%S"),
                "day_of_week": current_time.strftime("%A"),
            }
        if name == "get_recent_actions":
            return {"actions": self.activity_store.get_recent_actions(limit=10)}
        if name == "get_recent_activity_predictions":
            return {
                "predictions": self.activity_store.get_recent_predictions(limit=10)
            }
        if name == "get_activity_history":
            return {
                "timezone": "Asia/Seoul",
                "predictions": self.activity_store.get_activity_history(
                    args["start_date"],
                    args["end_date"],
                ),
            }
        if name == "get_recent_sedentary_reminders":
            return {
                "timezone": "Asia/Seoul",
                "reminders": self.activity_store.get_recent_sedentary_reminders(
                    limit=10
                )
            }
        if name == "get_seoul_weather":
            return self.weather.get_current_weather()
        if name == "get_seoul_air_quality":
            return self.weather.get_current_air_quality()
        if name == "propose_home_mode":
            mode = args["mode"].upper()
            if self.pending_unlock:
                return {"error": "Only one confirmation can be pending at a time."}
            if self.pending_mode and self.pending_mode != mode:
                return {"error": "Only one home mode can be proposed per request."}
            if mode not in ("ACTIVE", "RELAX", "REST", "AWAY"):
                return {"error": "Unsupported home mode."}
            self.pending_mode = mode
            return {
                "proposed_mode": mode,
                "confirmation_required": True,
                "devices_changed": False,
            }
        if name == "request_unlock_main_door":
            if self.pending_mode:
                return {"error": "Only one confirmation can be pending at a time."}
            door = devices["main_door_lock"]
            if not door.get_state()["locked"]:
                return {
                    "success": True,
                    "message": "The main door is already unlocked.",
                }
            self.pending_unlock = True
            return {
                "confirmation_required": True,
                "devices_changed": False,
                "message": "The user must confirm unlocking the main door.",
            }
        if name == "set_light_power":
            return self._set_power(
                "living_room_light", "living room light", args["power"]
            )
        if name == "set_light_brightness":
            value = args["brightness"]
            return self._run_device_action(
                f"Set living room light brightness to {value}%",
                lambda: devices["living_room_light"].set_brightness(value),
            )
        if name == "set_light_color":
            value = args["color"]
            return self._run_device_action(
                f"Set living room light color to {value}",
                lambda: devices["living_room_light"].set_color(value),
            )
        if name == "set_fan_power":
            return self._set_power(
                "living_room_fan", "living room fan", args["power"]
            )
        if name == "set_fan_speed":
            value = args["speed"]
            return self._run_device_action(
                f"Set living room fan speed to {value}",
                lambda: devices["living_room_fan"].set_speed(value),
            )
        if name == "set_ac_power":
            return self._set_power(
                "living_room_ac", "living room air conditioner", args["power"]
            )
        if name == "set_ac_temperature":
            value = args["temperature"]
            return self._run_device_action(
                f"Set air conditioner target temperature to {value} C",
                lambda: devices["living_room_ac"].set_temperature(value),
            )
        if name == "set_ac_mode":
            value = args["mode"]
            return self._run_device_action(
                f"Set air conditioner mode to {value}",
                lambda: devices["living_room_ac"].set_mode(value),
            )
        if name == "set_curtains_position":
            value = args["position"]
            if value not in (0, 50, 100):
                return {"error": "Curtains can be set to 0, 50, or 100 percent."}
            return self._run_device_action(
                f"Set curtains to {value}%",
                lambda: devices["living_room_curtains"].set_position(value),
            )
        if name == "lock_main_door":
            return self._run_device_action(
                "Lock main door",
                devices["main_door_lock"].lock,
            )
        if name == "set_room_temperature":
            value = args["temperature"]
            return self._run_device_action(
                f"Set simulated room temperature to {value} C",
                lambda: devices["living_room_sensors"].update_temperature(value),
            )
        if name == "set_room_motion":
            value = args["detected"]
            return self._run_device_action(
                "Set simulated motion detection",
                lambda: devices["living_room_sensors"].detect_motion(value),
            )
        if name == "run_sensor_rules":
            result = self._run_device_action(
                "Apply sensor automation rules",
                self.automation.apply_sensor_rules,
            )
            result["actions"] = result["result"]["actions"]
            return result
        raise ValueError(f"Unsupported tool requested: {name}")

    def _set_power(self, device_id, device_name, power):
        if power not in ("ON", "OFF"):
            return {"error": "Power must be ON or OFF."}
        device = self.automation.home.devices[device_id]
        action = device.turn_on if power == "ON" else device.turn_off
        return self._run_device_action(
            f"Turn {power.lower()} {device_name}",
            action,
        )

    def _run_device_action(self, description, action):
        home = self.automation.home
        previous_state = home.get_home_state()
        result = action()
        current_state = home.get_home_state()
        self.activity_store.record_action(
            self.source,
            description,
            previous_state,
            current_state,
        )
        return {
            "success": True,
            "result": result,
            "home_state": current_state,
        }

    def record_mode_result(self, mode, applied):
        self.pending_mode = None
        if applied:
            self.application_update = (
                f"The user confirmed the proposed {mode} mode, and the "
                "application applied it successfully."
            )
        else:
            self.application_update = (
                f"The user canceled the proposed {mode} mode. "
                "No devices were changed."
            )

    def record_unlock_result(self, applied):
        self.pending_unlock = False
        if applied:
            self.application_update = (
                "The user confirmed the main door unlock, and the "
                "application unlocked it successfully."
            )
        else:
            self.application_update = (
                "The user canceled the main door unlock. "
                "The door remains locked."
            )
