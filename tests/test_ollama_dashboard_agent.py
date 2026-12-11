import unittest
from unittest.mock import Mock

from src.ai.ollama_dashboard_agent import (
    OllamaConnectionError,
    OllamaDashboardAgent,
)
from src.automation.home_automation import HomeAutomation
from src.devices.door_lock import DoorLockDevice
from src.devices.lighting import LightingDevice
from src.virtual_iot import VirtualSmartHome


class OllamaDashboardAgentTests(unittest.TestCase):
    def test_context_tools_are_available(self):
        names = {
            tool["function"]["name"]
            for tool in OllamaDashboardAgent._tools()
        }

        self.assertTrue(
            {
                "get_current_time",
                "get_activity_history",
                "get_recent_sedentary_reminders",
            }.issubset(names)
        )

    def create_agent(self):
        home = VirtualSmartHome()
        light = LightingDevice()
        door = DoorLockDevice()
        home.register_device(light)
        home.register_device(door)
        store = Mock()
        agent = OllamaDashboardAgent(
            HomeAutomation(home),
            store,
            model="qwen2.5:3b",
            host="http://127.0.0.1:11434/",
        )
        return agent, home, light, door, store

    def test_mode_change_is_only_proposed_for_confirmation(self):
        agent, home, _, _, _ = self.create_agent()
        agent._request = Mock(
            side_effect=[
                {
                    "message": {
                        "role": "assistant",
                        "content": "",
                        "tool_calls": [
                            {
                                "function": {
                                    "name": "propose_home_mode",
                                    "arguments": {"mode": "AWAY"},
                                }
                            }
                        ],
                    }
                },
                {
                    "message": {
                        "role": "assistant",
                        "content": "I proposed away mode for your confirmation.",
                    }
                },
            ]
        )

        result = agent.ask("Set the home to away.")

        self.assertEqual(result["pending_mode"], "AWAY")
        self.assertFalse(result["pending_unlock"])
        self.assertEqual(result["text"], "I proposed away mode for your confirmation.")
        tool_messages = agent._request.call_args_list[1].args[2]["messages"]
        tool_message = next(message for message in tool_messages if message["role"] == "tool")
        self.assertIn('"confirmation_required": true', tool_message["content"])
        self.assertTrue(home.devices["main_door_lock"].get_state()["locked"])

    def test_device_tool_uses_shared_action_and_logs_the_change(self):
        agent, _, light, _, store = self.create_agent()
        agent._request = Mock(
            side_effect=[
                {
                    "message": {
                        "role": "assistant",
                        "tool_calls": [
                            {
                                "function": {
                                    "name": "set_light_power",
                                    "arguments": {"power": "ON"},
                                }
                            }
                        ],
                    }
                },
                {
                    "message": {
                        "role": "assistant",
                        "content": "The living room light is on.",
                    }
                },
            ]
        )

        agent.ask("Turn the living room light on.")

        self.assertEqual(light.get_state()["power"], "ON")
        self.assertEqual(store.record_action.call_args.args[0], "Ollama assistant")

    def test_connection_requires_downloaded_model(self):
        agent, _, _, _, _ = self.create_agent()
        agent._request = Mock(return_value={"models": [{"name": "llama3.2:3b"}]})

        with self.assertRaisesRegex(OllamaConnectionError, "ollama pull qwen2.5:3b"):
            agent.check_connection()


if __name__ == "__main__":
    unittest.main()
