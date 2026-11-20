
from src.devices.fan import FanDevice
from src.virtual_iot import VirtualSmartHome

# Create virtual home and fan
home = VirtualSmartHome()
fan = FanDevice()

# Register fan
print("REGISTERING FAN:")
print(home.register_device(fan))

# Turn fan on
print("\nTURNING FAN ON:")
print(fan.turn_on())

# Set speed to medium
print("\nSETTING SPEED TO MEDIUM:")
print(fan.set_speed("MEDIUM"))

# Set speed to high
print("\nSETTING SPEED TO HIGH:")
print(fan.set_speed("HIGH"))

# Turn fan off
print("\nTURNING FAN OFF:")
print(fan.turn_off())

# Display home state
print("\nFINAL HOME STATE:")
print(home.get_home_state())
