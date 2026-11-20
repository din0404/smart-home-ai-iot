
from src.virtual_iot import VirtualSmartHome
from src.devices.device_base import BaseDevice


# Create a temporary test device
class TestDevice(BaseDevice):

    def __init__(self):
        super().__init__(
            device_id="test_device",
            device_name="Test Device",
            initial_state={
                "power": "OFF"
            }
        )

    def reset(self):
        self._update_state({"power": "OFF"})


# Test controller
home = VirtualSmartHome()

# Register device
device = TestDevice()

print("REGISTERING DEVICE:")
print(home.register_device(device))

# Check one device
print("\nDEVICE STATE:")
print(home.get_device_state("test_device"))

# Check complete home
print("\nHOME STATE:")
print(home.get_home_state())

# Test changing state
device._update_state({"power": "ON"})

print("\nUPDATED HOME STATE:")
print(home.get_home_state())
