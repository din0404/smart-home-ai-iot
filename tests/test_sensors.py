
from src.devices.sensors import SensorDevice

# Create sensors
sensors = SensorDevice()

print("\nINITIAL SENSOR STATE:")
print(sensors.get_state())

# Update temperature
print("\nUPDATING TEMPERATURE:")
print(sensors.update_temperature(29))

# Update humidity
print("\nUPDATING HUMIDITY:")
print(sensors.update_humidity(65))

# Update ambient light
print("\nUPDATING AMBIENT LIGHT:")
print(sensors.update_ambient_light(20))

# Detect motion
print("\nDETECTING MOTION:")
print(sensors.detect_motion(True))

# Display all readings
print("\nCURRENT SENSOR READINGS:")
print(sensors.get_state())

# Reset sensors
print("\nRESETTING SENSORS:")
sensors.reset()
print(sensors.get_state())

print("\nSENSORS TEST COMPLETED")
