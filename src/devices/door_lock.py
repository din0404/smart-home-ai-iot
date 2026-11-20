
from src.devices.device_base import BaseDevice


class DoorLockDevice(BaseDevice):
    """Virtual smart door lock."""

    def __init__(self, device_id="main_door_lock"):
        super().__init__(
            device_id=device_id,
            device_name="Main Door Lock",
            initial_state={
                "locked": True,
                "status": "LOCKED"
            }
        )

    def lock(self):
        self._update_state({
            "locked": True,
            "status": "LOCKED"
        })
        return self.get_state()

    def unlock(self):
        self._update_state({
            "locked": False,
            "status": "UNLOCKED"
        })
        return self.get_state()

    def reset(self):
        self.lock()
