
from src.devices.device_base import BaseDevice


class ACDevice(BaseDevice):
    """
    Virtual smart air conditioner.
    """

    def __init__(self, device_id="living_room_ac"):
        super().__init__(
            device_id=device_id,
            device_name="Living Room Air Conditioner",
            initial_state={
                "power": "OFF",
                "target_temperature": 24,
                "mode": "COOL",
                "fan_speed": "MEDIUM"
            }
        )

    def turn_on(self):
        self._update_state({
            "power": "ON"
        })
        return self.get_state()

    def turn_off(self):
        self._update_state({
            "power": "OFF"
        })
        return self.get_state()

    def set_temperature(self, temperature):
        if (
            not isinstance(temperature, (int, float))
            or isinstance(temperature, bool)
        ):
            raise ValueError("Temperature must be a number.")

        if not 16 <= temperature <= 30:
            raise ValueError("Temperature must be between 16 and 30.")

        self._update_state({
            "target_temperature": temperature,
            "power": "ON"
        })

        return self.get_state()

    def set_mode(self, mode):
        allowed_modes = ["COOL", "HEAT", "FAN"]

        mode = mode.upper()

        if mode not in allowed_modes:
            raise ValueError(
                f"Mode must be one of: {allowed_modes}"
            )

        self._update_state({
            "mode": mode,
            "power": "ON"
        })

        return self.get_state()

    def set_fan_speed(self, speed):
        allowed_speeds = ["LOW", "MEDIUM", "HIGH"]

        speed = speed.upper()

        if speed not in allowed_speeds:
            raise ValueError(
                f"Fan speed must be one of: {allowed_speeds}"
            )

        self._update_state({
            "fan_speed": speed,
            "power": "ON"
        })

        return self.get_state()

    def reset(self):
        self._update_state({
            "power": "OFF",
            "target_temperature": 24,
            "mode": "COOL",
            "fan_speed": "MEDIUM"
        })
