
class HomeAutomation:
    """Controls virtual devices using home modes and activity rules."""

    VALID_MODES = ["ACTIVE", "RELAX", "REST", "AWAY"]

    def __init__(self, home):
        self.home = home

    def _device(self, device_id):
        device = self.home.devices.get(device_id)

        if device is None:
            raise ValueError(
                f"Device '{device_id}' is not registered."
            )

        return device

    def set_mode(self, mode, control_door=True):
        mode = mode.upper()

        if mode not in self.VALID_MODES:
            raise ValueError(
                f"Mode must be one of: {self.VALID_MODES}"
            )

        light = self._device("living_room_light")
        fan = self._device("living_room_fan")
        ac = self._device("living_room_ac")
        curtains = self._device("living_room_curtains")
        door = self._device("main_door_lock")

        if mode == "ACTIVE":
            light.turn_on()
            light.set_brightness(80)
            light.set_color("NEUTRAL")
            fan.turn_on()
            fan.set_speed("MEDIUM")
            ac.turn_off()
            curtains.open()
            # Do not automatically unlock the door.

        elif mode == "RELAX":
            light.turn_on()
            light.set_brightness(50)
            light.set_color("WARM")
            fan.turn_on()
            fan.set_speed("LOW")
            curtains.set_position(50)
            # Leave AC and door in their current states.

        elif mode == "REST":
            light.turn_off()
            fan.turn_on()
            fan.set_speed("LOW")
            ac.turn_off()
            curtains.close()
            if control_door:
                door.lock()

        elif mode == "AWAY":
            light.turn_off()
            fan.turn_off()
            ac.turn_off()
            curtains.close()
            door.lock()

        return {
            "success": True,
            "mode": mode,
            "home_state": self.home.get_home_state()
        }

    def apply_activity(self, activity):
        activity = activity.upper()

        activity_modes = {
            "WALKING": "ACTIVE",
            "WALKING_UPSTAIRS": "ACTIVE",
            "WALKING_DOWNSTAIRS": "ACTIVE",
            "STANDING": "ACTIVE",
            "SITTING": "RELAX",
            "LAYING": "REST"
        }

        mode = activity_modes.get(activity)

        if mode is None:
            return {
                "success": False,
                "message": f"No automation rule for activity: {activity}"
            }

        result = self.set_mode(mode, control_door=False)

        return {
            "success": True,
            "detected_activity": activity,
            "selected_mode": mode,
            "home_state": result["home_state"]
        }

    def apply_sensor_rules(self):
        """Apply simple rules using the simulated sensor readings."""

        sensors = self._device("living_room_sensors")
        ac = self._device("living_room_ac")
        light = self._device("living_room_light")

        sensor_state = sensors.get_state()
        actions = []

        # If the room is hot, switch on cooling.
        if sensor_state["temperature"] >= 28:
            ac.turn_on()
            ac.set_mode("COOL")
            ac.set_temperature(24)
            actions.append("AC cooling activated")

        # If the room is dark and motion is detected, turn on light.
        if (
            sensor_state["ambient_light"] < 30
            and sensor_state["motion_detected"]
        ):
            light.turn_on()
            light.set_brightness(70)
            actions.append("Light activated due to low light and motion")

        return {
            "success": True,
            "actions": actions,
            "home_state": self.home.get_home_state()
        }
