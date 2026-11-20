
from copy import deepcopy


class BaseDevice:
    """
    Base class shared by all virtual smart home devices.
    """

    def __init__(self, device_id, device_name, initial_state):

        self.device_id = device_id
        self.device_name = device_name
        self._state = initial_state.copy()

    def get_state(self):
        """
        Return a safe copy of the current device state.
        """

        return {
            "device_id": self.device_id,
            "device_name": self.device_name,
            **deepcopy(self._state)
        }

    def _update_state(self, updates):
        """
        Internal helper for updating device properties.
        Individual devices will validate values before
        calling this method.
        """

        self._state.update(updates)

    def reset(self):
        """
        Individual devices can override this method
        if they need a custom reset behavior.
        """

        raise NotImplementedError(
            "Each device must implement its own reset method."
        )
