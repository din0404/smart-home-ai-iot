
from src.devices.device_base import BaseDevice


class LightingDevice(BaseDevice):
    """
    Virtual smart lighting device.
    """

    def __init__(self, device_id="living_room_light"):
        super().__init__(
            device_id=device_id,
            device_name="Living Room Light",
            initial_state={
                "power": "OFF",
                "brightness": 0,
                "color": "WARM"
            }
        )

    def turn_on(self):
        self._update_state({
            "power": "ON"
        })

        # Restore a visible brightness when switching on
        if self._state["brightness"] == 0:
            self._update_state({"brightness": 50})

        return self.get_state()

    def turn_off(self):
        self._update_state({
            "power": "OFF",
            "brightness": 0
        })

        return self.get_state()

    def set_brightness(self, brightness):
        if not isinstance(brightness, int) or isinstance(brightness, bool):
            raise ValueError("Brightness must be a whole number.")

        if not 0 <= brightness <= 100:
            raise ValueError("Brightness must be between 0 and 100.")

        self._update_state({
            "brightness": brightness,
            "power": "ON" if brightness > 0 else "OFF"
        })

        return self.get_state()

    def set_color(self, color):
        allowed_colors = ["WARM", "COOL", "NEUTRAL"]

        color = color.upper()

        if color not in allowed_colors:
            raise ValueError(
                f"Color must be one of: {allowed_colors}"
            )

        self._update_state({
            "color": color
        })

        return self.get_state()

    def reset(self):
        self._update_state({
            "power": "OFF",
            "brightness": 0,
            "color": "WARM"
        })
