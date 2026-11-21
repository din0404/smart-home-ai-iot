from src.ai.agent import GeminiHomeAgent
from src.automation.home_automation import HomeAutomation
from src.devices.ac import ACDevice
from src.devices.curtains import CurtainsDevice
from src.devices.door_lock import DoorLockDevice
from src.devices.fan import FanDevice
from src.devices.lighting import LightingDevice
from src.devices.sensors import SensorDevice
from src.virtual_iot import VirtualSmartHome


def main():
    home = VirtualSmartHome()
    for device in (
        LightingDevice(),
        FanDevice(),
        ACDevice(),
        CurtainsDevice(),
        DoorLockDevice(),
        SensorDevice(),
    ):
        home.register_device(device)

    assistant = GeminiHomeAgent(HomeAutomation(home))
    print("Smart home assistant ready. Type /quit to exit.")

    while True:
        message = input("You: ").strip()
        if message.lower() in {"/quit", "quit", "exit"}:
            break
        if message:
            print(f"Assistant: {assistant.ask(message)}")


if __name__ == "__main__":
    main()
