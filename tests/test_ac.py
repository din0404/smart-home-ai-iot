
from src.devices.ac import ACDevice
from src.virtual_iot import VirtualSmartHome

# Create virtual home and AC
home = VirtualSmartHome()
ac = ACDevice()

# Register AC
print("REGISTERING AC:")
print(home.register_device(ac))

# Turn AC on
print("\nTURNING AC ON:")
print(ac.turn_on())

# Set temperature to 22 degrees
print("\nSETTING TEMPERATURE TO 22:")
print(ac.set_temperature(22))

# Change mode to COOL
print("\nSETTING MODE TO COOL:")
print(ac.set_mode("COOL"))

# Set fan speed to HIGH
print("\nSETTING FAN SPEED TO HIGH:")
print(ac.set_fan_speed("HIGH"))

# Display final home state
print("\nFINAL HOME STATE:")
print(home.get_home_state())
