
from src.devices.lighting import LightingDevice
from src.virtual_iot import VirtualSmartHome

# Create the virtual home and lighting device
home = VirtualSmartHome()
light = LightingDevice()

# Register the device
print("REGISTERING LIGHT:")
print(home.register_device(light))

# Turn the light on
print("\nTURNING LIGHT ON:")
print(light.turn_on())

# Change brightness
print("\nSETTING BRIGHTNESS TO 80:")
print(light.set_brightness(80))

# Change light colour
print("\nSETTING COLOUR TO COOL:")
print(light.set_color("COOL"))

# Turn the light off
print("\nTURNING LIGHT OFF:")
print(light.turn_off())

# Display the complete home state
print("\nFINAL HOME STATE:")
print(home.get_home_state())
