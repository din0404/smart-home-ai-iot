
from src.devices.door_lock import DoorLockDevice

# Create door lock
door = DoorLockDevice()

print("\nINITIAL DOOR STATE:")
print(door.get_state())

# Unlock door
print("\nUNLOCKING DOOR:")
print(door.unlock())

# Lock door
print("\nLOCKING DOOR:")
print(door.lock())

# Unlock again
print("\nUNLOCKING DOOR AGAIN:")
print(door.unlock())

# Reset door lock
print("\nRESETTING DOOR:")
door.reset()
print(door.get_state())

print("\nDOOR LOCK TEST COMPLETED")
