
class VirtualSmartHome:
    """
    Central controller for all virtual smart home devices.

    AI and Streamlit developers will use this controller
    instead of directly modifying individual device objects.
    """

    def __init__(self):

        self.devices = {}

    def register_device(self, device):
        """
        Register a virtual device.
        """

        if device.device_id in self.devices:
            raise ValueError(
                f"Device '{device.device_id}' is already registered."
            )

        self.devices[device.device_id] = device

        return {
            "success": True,
            "message": f"{device.device_name} registered successfully."
        }

    def get_device_state(self, device_id):
        """
        Get the state of one device.
        """

        if device_id not in self.devices:
            return {
                "success": False,
                "message": f"Device '{device_id}' not found."
            }

        return {
            "success": True,
            "device": self.devices[device_id].get_state()
        }

    def get_home_state(self):
        """
        Get the state of all registered devices.
        """

        return {
            device_id: device.get_state()
            for device_id, device in self.devices.items()
        }
