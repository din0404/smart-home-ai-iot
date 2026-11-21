
from src.virtual_iot import VirtualSmartHome

from src.devices.lighting import LightingDevice
from src.devices.fan import FanDevice
from src.devices.ac import ACDevice
from src.devices.curtains import CurtainsDevice
from src.devices.door_lock import DoorLockDevice
from src.devices.sensors import SensorDevice

from src.automation.home_automation import HomeAutomation


def main():

    print("=" * 50)
    print("VIRTUAL SMART HOME INTEGRATION TEST")
    print("=" * 50)

    # ---------------------------------
    # 1. CREATE SMART HOME
    # ---------------------------------

    home = VirtualSmartHome()

    # ---------------------------------
    # 2. CREATE ALL VIRTUAL DEVICES
    # ---------------------------------

    light = LightingDevice()
    fan = FanDevice()
    ac = ACDevice()
    curtains = CurtainsDevice()
    door = DoorLockDevice()
    sensors = SensorDevice()

    devices = [
        light,
        fan,
        ac,
        curtains,
        door,
        sensors
    ]

    # ---------------------------------
    # 3. REGISTER DEVICES
    # ---------------------------------

    print("\n1. REGISTERING DEVICES")

    for device in devices:
        result = home.register_device(device)
        print(result)

        assert result["success"] is True

    assert len(home.devices) == 6

    print("\nAll six devices registered successfully!")

    # ---------------------------------
    # 4. CHECK INITIAL HOME STATE
    # ---------------------------------

    print("\n2. INITIAL HOME STATE")

    print(home.get_home_state())

    # ---------------------------------
    # 5. INITIALISE AUTOMATION
    # ---------------------------------

    automation = HomeAutomation(home)

    # ---------------------------------
    # 6. TEST HOME MODES
    # ---------------------------------

    print("\n3. TESTING HOME MODES")

    modes = ["ACTIVE", "RELAX", "REST", "AWAY"]

    for mode in modes:
        result = automation.set_mode(mode)

        assert result["success"] is True
        assert result["mode"] == mode

        print(f"\n{mode} MODE ACTIVATED")

    # Check AWAY mode results
    assert light.get_state()["power"] == "OFF"
    assert fan.get_state()["power"] == "OFF"
    assert ac.get_state()["power"] == "OFF"
    assert curtains.get_state()["position"] == 0
    assert door.get_state()["locked"] is True

    print("\nHome mode tests passed!")

    # ---------------------------------
    # 7. TEST ACTIVITY AUTOMATION
    # ---------------------------------

    print("\n4. TESTING HUMAN ACTIVITY RULES")

    activities = [
        "WALKING",
        "SITTING",
        "LAYING"
    ]

    for activity in activities:
        result = automation.apply_activity(activity)

        assert result["success"] is True

        print(
            f"{activity} -> "
            f"{result['selected_mode']} MODE"
        )

    # Check activity-based results
    assert light.get_state()["power"] == "OFF"
    assert curtains.get_state()["position"] == 0

    door.unlock()
    automation.apply_activity("LAYING")
    assert door.get_state()["locked"] is False

    automation.set_mode("REST")
    assert door.get_state()["locked"] is True

    print("\nActivity automation tests passed!")

    # ---------------------------------
    # 8. TEST SENSOR READINGS
    # ---------------------------------

    print("\n5. TESTING ENVIRONMENTAL SENSORS")

    sensors.update_temperature(29)
    sensors.update_humidity(65)
    sensors.update_ambient_light(20)
    sensors.detect_motion(True)

    sensor_state = sensors.get_state()

    print(sensor_state)

    assert sensor_state["temperature"] == 29.0
    assert sensor_state["humidity"] == 65.0
    assert sensor_state["ambient_light"] == 20
    assert sensor_state["motion_detected"] is True

    print("\nSensor tests passed!")

    # ---------------------------------
    # 9. TEST SENSOR AUTOMATION
    # ---------------------------------

    print("\n6. TESTING SENSOR AUTOMATION")

    result = automation.apply_sensor_rules()

    print(result["actions"])

    assert ac.get_state()["power"] == "ON"
    assert ac.get_state()["mode"] == "COOL"
    assert ac.get_state()["target_temperature"] == 24

    assert light.get_state()["power"] == "ON"
    assert light.get_state()["brightness"] == 70

    print("\nSensor automation tests passed!")

    # ---------------------------------
    # 10. TEST DEVICE RESET
    # ---------------------------------

    print("\n7. TESTING DEVICE RESET")

    for device in devices:
        device.reset()

    assert light.get_state()["power"] == "OFF"
    assert fan.get_state()["power"] == "OFF"
    assert ac.get_state()["power"] == "OFF"
    assert curtains.get_state()["position"] == 0
    assert door.get_state()["locked"] is True
    assert sensors.get_state()["motion_detected"] is False

    print("All devices reset successfully!")

    # ---------------------------------
    # 11. FINAL HOME STATE
    # ---------------------------------

    print("\n8. FINAL HOME STATE")

    for device_id, state in home.get_home_state().items():
        print(f"\n{device_id}:")
        print(state)

    print("\n" + "=" * 50)
    print("ALL SMART HOME INTEGRATION TESTS PASSED!")
    print("=" * 50)


if __name__ == "__main__":
    main()
