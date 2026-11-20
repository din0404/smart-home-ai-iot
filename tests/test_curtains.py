
from src.devices.curtains import CurtainsDevice

# Create curtains
curtains = CurtainsDevice()

print("\nINITIAL CURTAINS STATE:")
print(curtains.get_state())

# Open curtains
print("\nOPENING CURTAINS:")
print(curtains.open())

# Partially open curtains
print("\nSETTING CURTAINS TO 50%:")
print(curtains.set_position(50))

# Close curtains
print("\nCLOSING CURTAINS:")
print(curtains.close())

# Reset curtains
print("\nRESETTING CURTAINS:")
curtains.reset()
print(curtains.get_state())

print("\nCURTAINS TEST COMPLETED")
