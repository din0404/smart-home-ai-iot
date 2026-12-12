import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from src.ai.dashboard_agent import GeminiDashboardAgent
from src.automation.home_automation import HomeAutomation
from src.devices.ac import ACDevice
from src.devices.curtains import CurtainsDevice
from src.devices.door_lock import DoorLockDevice
from src.devices.fan import FanDevice
from src.devices.lighting import LightingDevice
from src.devices.sensors import SensorDevice
from src.utils.open_meteo import OpenMeteoError
from src.virtual_iot import VirtualSmartHome


class GeminiDashboardAgentTests(unittest.TestCase):
    def test_reads_context_and_only_proposes_mode_changes(self):
        automation = Mock()
        automation.home.get_home_state.return_value = {
            "living_room_light": {"power": "OFF"}
        }
        activity_store = Mock()
        activity_store.get_recent_actions.return_value = []
        activity_store.get_recent_predictions.return_value = []

        chat = Mock()
        chat.send_message.side_effect = [
            SimpleNamespace(
                function_calls=[
                    SimpleNamespace(name="get_home_state", args={}),
                    SimpleNamespace(name="get_recent_actions", args={}),
                    SimpleNamespace(
                        name="get_recent_activity_predictions",
                        args={},
                    ),
                    SimpleNamespace(
                        name="propose_home_mode",
                        args={"mode": "RELAX"},
                    ),
                ]
            ),
            SimpleNamespace(function_calls=None, text="I suggest RELAX mode."),
        ]
        client = Mock()
        client.chats.create.return_value = chat

        with patch(
            "src.ai.dashboard_agent.genai.Client",
            return_value=client,
        ):
            agent = GeminiDashboardAgent(
                automation,
                activity_store,
                api_key="test-key",
                model="test-model",
            )
            result = agent.ask("How is the home? Set it to relax if appropriate.")

        self.assertIs(agent.client, client)
        self.assertEqual(result["pending_mode"], "RELAX")
        self.assertEqual(result["text"], "I suggest RELAX mode.")
        automation.home.get_home_state.assert_called_once()
        activity_store.get_recent_actions.assert_called_once_with(limit=10)
        activity_store.get_recent_predictions.assert_called_once_with(limit=10)
        automation.set_mode.assert_not_called()

        tool_parts = chat.send_message.call_args_list[1].args[0]
        self.assertIsInstance(tool_parts, list)
        proposal = next(
            part.function_response.response
            for part in tool_parts
            if part.function_response.name == "propose_home_mode"
        )
        self.assertTrue(proposal["confirmation_required"])
        self.assertFalse(proposal["devices_changed"])

    def test_next_message_receives_application_result(self):
        chat = Mock()
        chat.send_message.return_value = SimpleNamespace(
            function_calls=None,
            text="The mode was applied.",
        )
        client = Mock()
        client.chats.create.return_value = chat

        with patch(
            "src.ai.dashboard_agent.genai.Client",
            return_value=client,
        ):
            agent = GeminiDashboardAgent(
                Mock(),
                Mock(),
                api_key="test-key",
                model="test-model",
            )
            agent.record_mode_result("RELAX", applied=True)
            agent.ask("Did that work?")

        sent_message = chat.send_message.call_args.args[0]
        self.assertIn("applied it successfully", sent_message)
        self.assertIn("User message: Did that work?", sent_message)

    def test_device_controls_use_panel_actions_and_log_changes(self):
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
        activity_store = Mock()
        calls = [
            ("set_light_power", {"power": "ON"}),
            ("set_light_brightness", {"brightness": 75}),
            ("set_light_color", {"color": "COOL"}),
            ("set_fan_power", {"power": "ON"}),
            ("set_fan_speed", {"speed": "HIGH"}),
            ("set_ac_power", {"power": "ON"}),
            ("set_ac_temperature", {"temperature": 22}),
            ("set_ac_mode", {"mode": "HEAT"}),
            ("set_curtains_position", {"position": 50}),
            ("lock_main_door", {}),
            ("set_room_temperature", {"temperature": 27.5}),
            ("set_room_motion", {"detected": True}),
            ("run_sensor_rules", {}),
            ("set_curtains_position", {"position": 25}),
            ("set_ac_temperature", {"temperature": 35}),
        ]
        chat = Mock()
        chat.send_message.side_effect = [
            SimpleNamespace(
                function_calls=[
                    SimpleNamespace(name=name, args=args)
                    for name, args in calls
                ]
            ),
            SimpleNamespace(function_calls=None, text="Controls applied."),
        ]
        client = Mock()
        client.chats.create.return_value = chat

        with patch(
            "src.ai.dashboard_agent.genai.Client",
            return_value=client,
        ):
            agent = GeminiDashboardAgent(
                HomeAutomation(home),
                activity_store,
                api_key="test-key",
                model="test-model",
            )
            agent.ask("Apply these device controls.")

        state = home.get_home_state()
        self.assertEqual(state["living_room_light"]["brightness"], 75)
        self.assertEqual(state["living_room_light"]["color"], "COOL")
        self.assertEqual(state["living_room_fan"]["speed"], "HIGH")
        self.assertEqual(state["living_room_ac"]["target_temperature"], 22)
        self.assertEqual(state["living_room_ac"]["mode"], "HEAT")
        self.assertEqual(state["living_room_curtains"]["position"], 50)
        self.assertEqual(state["living_room_sensors"]["temperature"], 27.5)
        self.assertTrue(state["living_room_sensors"]["motion_detected"])
        self.assertEqual(activity_store.record_action.call_count, 13)
        self.assertEqual(
            activity_store.record_action.call_args_list[0].args[0],
            "Gemini assistant",
        )

        tool_parts = chat.send_message.call_args_list[1].args[0]
        invalid_position = tool_parts[-2].function_response.response
        self.assertIn("error", invalid_position)
        self.assertEqual(
            invalid_position["error"],
            "Curtains can be set to 0, 50, or 100 percent.",
        )
        invalid_temperature = tool_parts[-1].function_response.response
        self.assertIn("error", invalid_temperature)
        self.assertEqual(
            invalid_temperature["error"],
            "Temperature must be between 16 and 30.",
        )

    def test_unlock_request_waits_for_confirmation(self):
        home = VirtualSmartHome()
        door = DoorLockDevice()
        home.register_device(door)
        chat = Mock()
        chat.send_message.side_effect = [
            SimpleNamespace(
                function_calls=[
                    SimpleNamespace(name="request_unlock_main_door", args={})
                ]
            ),
            SimpleNamespace(
                function_calls=None,
                text="Please confirm before I unlock the door.",
            ),
        ]
        client = Mock()
        client.chats.create.return_value = chat

        with patch(
            "src.ai.dashboard_agent.genai.Client",
            return_value=client,
        ):
            agent = GeminiDashboardAgent(
                HomeAutomation(home),
                Mock(),
                api_key="test-key",
                model="test-model",
            )
            result = agent.ask("Unlock the door.")

        self.assertTrue(result["pending_unlock"])
        self.assertTrue(door.get_state()["locked"])
        response = chat.send_message.call_args_list[1].args[0][0]
        self.assertTrue(
            response.function_response.response["confirmation_required"]
        )

    def test_leaving_home_can_turn_off_light_and_report_seoul_conditions(self):
        home = VirtualSmartHome()
        light = LightingDevice()
        light.turn_on()
        home.register_device(light)
        activity_store = Mock()
        weather = Mock()
        weather.get_current_weather.return_value = {
            "city": "Seoul",
            "temperature": 18.5,
            "source": "Open-Meteo",
        }
        weather.get_current_air_quality.return_value = {
            "city": "Seoul",
            "us_aqi": 61,
            "us_aqi_category": "Moderate",
            "source": "Open-Meteo",
        }
        calls = [
            ("set_light_power", {"power": "OFF"}),
            ("get_seoul_weather", {}),
            ("get_seoul_air_quality", {}),
        ]
        chat = Mock()
        chat.send_message.side_effect = [
            SimpleNamespace(
                function_calls=[
                    SimpleNamespace(name=name, args=args)
                    for name, args in calls
                ]
            ),
            SimpleNamespace(
                function_calls=None,
                text="The light is off. Seoul is 18.5 C with moderate air quality.",
            ),
        ]
        client = Mock()
        client.chats.create.return_value = chat

        with (
            patch("src.ai.dashboard_agent.genai.Client", return_value=client),
            patch(
                "src.ai.dashboard_agent_base.OpenMeteoClient",
                return_value=weather,
            ),
        ):
            agent = GeminiDashboardAgent(
                HomeAutomation(home),
                activity_store,
                api_key="test-key",
                model="test-model",
            )
            result = agent.ask(
                "I'm leaving home. Turn off the light and tell me the weather "
                "and air quality in Seoul."
            )

        self.assertEqual(light.get_state()["power"], "OFF")
        self.assertEqual(
            result["text"],
            "The light is off. Seoul is 18.5 C with moderate air quality.",
        )
        weather.get_current_weather.assert_called_once()
        weather.get_current_air_quality.assert_called_once()
        activity_store.record_action.assert_called_once()

    def test_weather_failure_is_returned_to_gemini_without_fabrication(self):
        weather = Mock()
        weather.get_current_weather.side_effect = OpenMeteoError("service offline")
        chat = Mock()
        chat.send_message.side_effect = [
            SimpleNamespace(
                function_calls=[
                    SimpleNamespace(name="get_seoul_weather", args={})
                ]
            ),
            SimpleNamespace(
                function_calls=None,
                text="I could not retrieve current weather data.",
            ),
        ]
        client = Mock()
        client.chats.create.return_value = chat

        with (
            patch("src.ai.dashboard_agent.genai.Client", return_value=client),
            patch(
                "src.ai.dashboard_agent_base.OpenMeteoClient",
                return_value=weather,
            ),
        ):
            agent = GeminiDashboardAgent(
                Mock(),
                Mock(),
                api_key="test-key",
                model="test-model",
            )
            result = agent.ask("What's the weather in Seoul?")

        self.assertEqual(
            result["text"],
            "I could not retrieve current weather data.",
        )
        tool_response = chat.send_message.call_args_list[1].args[0][0]
        self.assertEqual(
            tool_response.function_response.response,
            {"error": "service offline"},
        )

    def test_run_request_proposes_away_and_reports_seoul_conditions(self):
        weather = Mock()
        weather.get_current_weather.return_value = {
            "city": "Seoul",
            "temperature": 18.5,
            "condition": "Partly cloudy",
            "source": "Open-Meteo",
        }
        weather.get_current_air_quality.return_value = {
            "city": "Seoul",
            "us_aqi": 61,
            "us_aqi_category": "Moderate",
            "source": "Open-Meteo",
        }
        chat = Mock()
        chat.send_message.side_effect = [
            SimpleNamespace(
                function_calls=[
                    SimpleNamespace(
                        name="propose_home_mode",
                        args={"mode": "AWAY"},
                    ),
                    SimpleNamespace(name="get_seoul_weather", args={}),
                    SimpleNamespace(name="get_seoul_air_quality", args={}),
                ]
            ),
            SimpleNamespace(
                function_calls=None,
                text=(
                    "Seoul is 18.5 C and partly cloudy, with moderate air "
                    "quality (US AQI 61, Open-Meteo). Would you like to "
                    "confirm AWAY mode?"
                ),
            ),
        ]
        client = Mock()
        client.chats.create.return_value = chat

        with (
            patch("src.ai.dashboard_agent.genai.Client", return_value=client),
            patch(
                "src.ai.dashboard_agent_base.OpenMeteoClient",
                return_value=weather,
            ),
        ):
            agent = GeminiDashboardAgent(
                Mock(),
                Mock(),
                api_key="test-key",
                model="test-model",
            )
            result = agent.ask("I'm going out for a run.")

        self.assertEqual(result["pending_mode"], "AWAY")
        self.assertIn("18.5 C", result["text"])
        self.assertIn("moderate air quality", result["text"])
        self.assertIn("confirm AWAY", result["text"])
        weather.get_current_weather.assert_called_once()
        weather.get_current_air_quality.assert_called_once()
        self.assertIsNotNone(agent.pending_mode)


if __name__ == "__main__":
    unittest.main()
