
from src.devices.device_base import BaseDevice


class FanDevice(BaseDevice):
    """
    Virtual smart fan device.
    """

    def __init__(self, device_id="living_room_fan"):
        super().__init__(
            device_id=device_id,
            device_name="Living Room Fan",
            initial_state={
                "power": "OFF",
                "speed": "OFF"
            }
        )

    def turn_on(self):
        self._update_state({
            "power": "ON",
            "speed": "LOW"
        })
        return self.get_state()

    def turn_off(self):
        self._update_state({
            "power": "OFF",
            "speed": "OFF"
        })
        return self.get_state()

    def set_speed(self, speed):
        allowed_speeds = ["LOW", "MEDIUM", "HIGH"]

        speed = speed.upper()

        if speed not in allowed_speeds:
            raise ValueError(
                f"Speed must be one of: {allowed_speeds}"
            )

        self._update_state({
            "power": "ON",
            "speed": speed
        })

        return self.get_state()

    def reset(self):
        self._update_state({
            "power": "OFF",
            "speed": "OFF"
        })
