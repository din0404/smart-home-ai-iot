
from src.devices.device_base import BaseDevice


class SensorDevice(BaseDevice):
    """Virtual environmental and motion sensors."""

    def __init__(self, device_id="living_room_sensors"):
        super().__init__(
            device_id=device_id,
            device_name="Living Room Sensors",
            initial_state={
                "temperature": 25.0,
                "humidity": 50.0,
                "ambient_light": 60,
                "motion_detected": False
            }
        )

    def update_temperature(self, value):
        if (
            not isinstance(value, (int, float))
            or isinstance(value, bool)
            or not -20 <= value <= 60
        ):
            raise ValueError("Temperature must be between -20 and 60.")

        self._update_state({"temperature": float(value)})
        return self.get_state()

    def update_humidity(self, value):
        if (
            not isinstance(value, (int, float))
            or isinstance(value, bool)
            or not 0 <= value <= 100
        ):
            raise ValueError("Humidity must be between 0 and 100.")

        self._update_state({"humidity": float(value)})
        return self.get_state()

    def update_ambient_light(self, value):
        if (
            not isinstance(value, int)
            or isinstance(value, bool)
            or not 0 <= value <= 100
        ):
            raise ValueError("Ambient light must be from 0 to 100.")

        self._update_state({"ambient_light": value})
        return self.get_state()

    def detect_motion(self, detected):
        if not isinstance(detected, bool):
            raise ValueError("Motion detection must be True or False.")

        self._update_state({"motion_detected": detected})
        return self.get_state()

    def reset(self):
        self._update_state({
            "temperature": 25.0,
            "humidity": 50.0,
            "ambient_light": 60,
            "motion_detected": False
        })
