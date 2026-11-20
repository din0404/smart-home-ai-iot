
from src.devices.device_base import BaseDevice


class CurtainsDevice(BaseDevice):
    """Virtual smart curtains with adjustable opening."""

    def __init__(self, device_id="living_room_curtains"):
        super().__init__(
            device_id=device_id,
            device_name="Living Room Curtains",
            initial_state={
                "position": 0,
                "status": "CLOSED"
            }
        )

    def set_position(self, percentage):
        if (
            not isinstance(percentage, int)
            or isinstance(percentage, bool)
            or not 0 <= percentage <= 100
        ):
            raise ValueError("Position must be a whole number from 0 to 100.")

        if percentage == 0:
            status = "CLOSED"
        elif percentage == 100:
            status = "OPEN"
        else:
            status = "PARTIALLY_OPEN"

        self._update_state({
            "position": percentage,
            "status": status
        })
        return self.get_state()

    def open(self):
        return self.set_position(100)

    def close(self):
        return self.set_position(0)

    def reset(self):
        self.close()
