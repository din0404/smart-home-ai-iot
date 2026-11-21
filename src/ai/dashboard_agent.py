import os

from google import genai
from google.genai import types

from src.utils.open_meteo import OpenMeteoClient, OpenMeteoError


class GeminiDashboardAgent:
    """Controls virtual devices and answers smart-home questions."""

    def __init__(self, automation, activity_store, api_key, model=None):
        if not api_key or not api_key.strip():
            raise ValueError("A Gemini API key is required.")

        self.automation = automation
        self.activity_store = activity_store
        self.weather = OpenMeteoClient()
        self.model = model or os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
        self.pending_mode = None
        self.pending_unlock = False
        self.application_update = None
        self.client = genai.Client(api_key=api_key)
        self.chat = self.client.chats.create(
            model=self.model,
            config=types.GenerateContentConfig(
                system_instruction=(
                    "You are a smart home assistant. Use tools to answer "
                    "questions about the current home state and recent history, "
                    "and to carry out device controls explicitly requested by "
                    "the user. Device controls take effect immediately and are "
                    "recorded. For any home mode change, call propose_home_mode "
                    "and wait for user confirmation. For unlocking the main "
                    "door, call request_unlock_main_door and wait for user "
                    "confirmation. When the user says they are heading out or "
                    "going out for a run, propose AWAY but never apply it "
                    "without confirmation. In the same reply, offer to check "
                    "the current weather or air quality in Seoul; wait for the "
                    "user to choose before calling either data tool. Use the "
                    "Seoul weather and air-quality tools for outdoor conditions, "
                    "not the simulated indoor sensors, and mention Open-Meteo "
                    "as the source. If those tools fail, say current data could "
                    "not be retrieved instead of guessing. "
                    "Never claim a mode or door unlock was applied unless the "
                    "application confirms it."
                ),
                tools=[
                    types.Tool(
                        function_declarations=[
                            types.FunctionDeclaration(
                                name="get_home_state",
                                description="Get the current state of all home devices.",
                                parameters=types.Schema(
                                    type=types.Type.OBJECT,
                                    properties={},
                                ),
                            ),
                            types.FunctionDeclaration(
                                name="get_recent_actions",
                                description="Get the 10 most recent device changes.",
                                parameters=types.Schema(
                                    type=types.Type.OBJECT,
                                    properties={},
                                ),
                            ),
                            types.FunctionDeclaration(
                                name="get_recent_activity_predictions",
                                description=(
                                    "Get the 10 most recent activity predictions, "
                                    "including confidence and confirmation status."
                                ),
                                parameters=types.Schema(
                                    type=types.Type.OBJECT,
                                    properties={},
                                ),
                            ),
                            self._tool(
                                "get_seoul_weather",
                                "Get model-based current outdoor weather for Seoul, including temperature in Celsius.",
                            ),
                            self._tool(
                                "get_seoul_air_quality",
                                "Get current modeled US AQI, PM2.5, and PM10 air-quality readings for Seoul.",
                            ),
                            self._tool(
                                "set_light_power",
                                "Turn the living room light on or off.",
                                {"power": self._enum(["ON", "OFF"])},
                                ["power"],
                            ),
                            self._tool(
                                "set_light_brightness",
                                "Set living room light brightness from 0 to 100 percent.",
                                {
                                    "brightness": self._number(
                                        types.Type.INTEGER,
                                        "Whole number from 0 to 100.",
                                    )
                                },
                                ["brightness"],
                            ),
                            self._tool(
                                "set_light_color",
                                "Set the living room light color.",
                                {
                                    "color": self._enum(
                                        ["WARM", "NEUTRAL", "COOL"]
                                    )
                                },
                                ["color"],
                            ),
                            self._tool(
                                "set_fan_power",
                                "Turn the living room fan on or off.",
                                {"power": self._enum(["ON", "OFF"])},
                                ["power"],
                            ),
                            self._tool(
                                "set_fan_speed",
                                "Set the living room fan speed.",
                                {"speed": self._enum(["LOW", "MEDIUM", "HIGH"])},
                                ["speed"],
                            ),
                            self._tool(
                                "set_ac_power",
                                "Turn the living room air conditioner on or off.",
                                {"power": self._enum(["ON", "OFF"])},
                                ["power"],
                            ),
                            self._tool(
                                "set_ac_temperature",
                                "Set the air conditioner target temperature from 16 to 30 C.",
                                {
                                    "temperature": self._number(
                                        types.Type.NUMBER,
                                        "Number from 16 to 30 degrees Celsius.",
                                    )
                                },
                                ["temperature"],
                            ),
                            self._tool(
                                "set_ac_mode",
                                "Set the air conditioner mode.",
                                {"mode": self._enum(["COOL", "HEAT", "FAN"])},
                                ["mode"],
                            ),
                            self._tool(
                                "set_curtains_position",
                                "Set curtains to 0 (closed), 50 (half), or 100 (open) percent.",
                                {
                                    "position": self._number(
                                        types.Type.INTEGER,
                                        "Use 0 for closed, 50 for half open, or 100 for open.",
                                    )
                                },
                                ["position"],
                            ),
                            self._tool(
                                "lock_main_door",
                                "Lock the main door.",
                            ),
                            self._tool(
                                "request_unlock_main_door",
                                "Request to unlock the main door. The user must confirm before it unlocks.",
                            ),
                            self._tool(
                                "set_room_temperature",
                                "Set the simulated living room temperature sensor from -20 to 60 C.",
                                {
                                    "temperature": self._number(
                                        types.Type.NUMBER,
                                        "Number from -20 to 60 degrees Celsius.",
                                    )
                                },
                                ["temperature"],
                            ),
                            self._tool(
                                "set_room_motion",
                                "Set whether motion is currently detected by the simulated living room sensor.",
                                {
                                    "detected": types.Schema(
                                        type=types.Type.BOOLEAN
                                    )
                                },
                                ["detected"],
                            ),
                            self._tool(
                                "run_sensor_rules",
                                "Run the same environmental sensor automation rules as the dashboard.",
                            ),
                            types.FunctionDeclaration(
                                name="propose_home_mode",
                                description=(
                                    "Propose a home mode for the user to confirm. "
                                    "This does not change any devices."
                                ),
                                parameters=types.Schema(
                                    type=types.Type.OBJECT,
                                    properties={
                                        "mode": types.Schema(
                                            type=types.Type.STRING,
                                            enum=[
                                                "ACTIVE",
                                                "RELAX",
                                                "REST",
                                                "AWAY",
                                            ],
                                        )
                                    },
                                    required=["mode"],
                                ),
                            ),
                        ]
                    )
                ],
            ),
        )

    @staticmethod
    def _enum(values):
        return types.Schema(type=types.Type.STRING, enum=values)

    @staticmethod
    def _number(schema_type, description):
        return types.Schema(type=schema_type, description=description)

    @staticmethod
    def _tool(name, description, properties=None, required=None):
        return types.FunctionDeclaration(
            name=name,
            description=description,
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties=properties or {},
                required=required or [],
            ),
        )

    def ask(self, message):
        self.pending_unlock = False
        if self.application_update:
            message = f"{self.application_update}\n\nUser message: {message}"
            self.application_update = None
        response = self.chat.send_message(message)

        for _ in range(5):
            function_calls = response.function_calls
            if not function_calls:
                break

            function_responses = []
            for function_call in function_calls:
                try:
                    result = self._execute_tool(
                        function_call.name,
                        function_call.args,
                    )
                except (OpenMeteoError, ValueError) as error:
                    result = {"error": str(error)}
                function_responses.append(
                    types.Part.from_function_response(
                        name=function_call.name,
                        response=result,
                    )
                )

            response = self.chat.send_message(function_responses)
        else:
            if response.function_calls:
                raise RuntimeError("Gemini exceeded the tool-call limit.")

        return {
            "text": response.text or "",
            "pending_mode": self.pending_mode,
            "pending_unlock": self.pending_unlock,
        }

    def _execute_tool(self, name, args):
        devices = self.automation.home.devices
        if name == "get_home_state":
            return self.automation.home.get_home_state()
        if name == "get_recent_actions":
            return {"actions": self.activity_store.get_recent_actions(limit=10)}
        if name == "get_recent_activity_predictions":
            return {
                "predictions": self.activity_store.get_recent_predictions(limit=10)
            }
        if name == "get_seoul_weather":
            return self.weather.get_current_weather()
        if name == "get_seoul_air_quality":
            return self.weather.get_current_air_quality()
        if name == "propose_home_mode":
            mode = args["mode"].upper()
            if self.pending_unlock:
                return {"error": "Only one confirmation can be pending at a time."}
            if self.pending_mode and self.pending_mode != mode:
                return {"error": "Only one home mode can be proposed per request."}
            if mode not in ("ACTIVE", "RELAX", "REST", "AWAY"):
                return {"error": "Unsupported home mode."}
            self.pending_mode = mode
            return {
                "proposed_mode": mode,
                "confirmation_required": True,
                "devices_changed": False,
            }
        if name == "request_unlock_main_door":
            if self.pending_mode:
                return {"error": "Only one confirmation can be pending at a time."}
            door = devices["main_door_lock"]
            if not door.get_state()["locked"]:
                return {"success": True, "message": "The main door is already unlocked."}
            self.pending_unlock = True
            return {
                "confirmation_required": True,
                "devices_changed": False,
                "message": "The user must confirm unlocking the main door.",
            }
        if name == "set_light_power":
            return self._set_power(
                "living_room_light", "living room light", args["power"]
            )
        if name == "set_light_brightness":
            value = args["brightness"]
            return self._run_device_action(
                f"Set living room light brightness to {value}%",
                lambda: devices["living_room_light"].set_brightness(value),
            )
        if name == "set_light_color":
            value = args["color"]
            return self._run_device_action(
                f"Set living room light color to {value}",
                lambda: devices["living_room_light"].set_color(value),
            )
        if name == "set_fan_power":
            return self._set_power(
                "living_room_fan", "living room fan", args["power"]
            )
        if name == "set_fan_speed":
            value = args["speed"]
            return self._run_device_action(
                f"Set living room fan speed to {value}",
                lambda: devices["living_room_fan"].set_speed(value),
            )
        if name == "set_ac_power":
            return self._set_power(
                "living_room_ac", "living room air conditioner", args["power"]
            )
        if name == "set_ac_temperature":
            value = args["temperature"]
            return self._run_device_action(
                f"Set air conditioner target temperature to {value} C",
                lambda: devices["living_room_ac"].set_temperature(value),
            )
        if name == "set_ac_mode":
            value = args["mode"]
            return self._run_device_action(
                f"Set air conditioner mode to {value}",
                lambda: devices["living_room_ac"].set_mode(value),
            )
        if name == "set_curtains_position":
            value = args["position"]
            if value not in (0, 50, 100):
                return {"error": "Curtains can be set to 0, 50, or 100 percent."}
            return self._run_device_action(
                f"Set curtains to {value}%",
                lambda: devices["living_room_curtains"].set_position(value),
            )
        if name == "lock_main_door":
            return self._run_device_action(
                "Lock main door",
                devices["main_door_lock"].lock,
            )
        if name == "set_room_temperature":
            value = args["temperature"]
            return self._run_device_action(
                f"Set simulated room temperature to {value} C",
                lambda: devices["living_room_sensors"].update_temperature(value),
            )
        if name == "set_room_motion":
            value = args["detected"]
            return self._run_device_action(
                "Set simulated motion detection",
                lambda: devices["living_room_sensors"].detect_motion(value),
            )
        if name == "run_sensor_rules":
            result = self._run_device_action(
                "Apply sensor automation rules",
                self.automation.apply_sensor_rules,
            )
            result["actions"] = result["result"]["actions"]
            return result
        raise ValueError(f"Unsupported tool requested: {name}")

    def _set_power(self, device_id, device_name, power):
        if power not in ("ON", "OFF"):
            return {"error": "Power must be ON or OFF."}
        device = self.automation.home.devices[device_id]
        action = device.turn_on if power == "ON" else device.turn_off
        return self._run_device_action(
            f"Turn {power.lower()} {device_name}",
            action,
        )

    def _run_device_action(self, description, action):
        home = self.automation.home
        previous_state = home.get_home_state()
        result = action()
        current_state = home.get_home_state()
        self.activity_store.record_action(
            "Gemini assistant",
            description,
            previous_state,
            current_state,
        )
        return {
            "success": True,
            "result": result,
            "home_state": current_state,
        }

    def record_mode_result(self, mode, applied):
        self.pending_mode = None
        if applied:
            self.application_update = (
                f"The user confirmed the proposed {mode} mode, and the "
                "application applied it successfully."
            )
        else:
            self.application_update = (
                f"The user canceled the proposed {mode} mode. "
                "No devices were changed."
            )

    def record_unlock_result(self, applied):
        self.pending_unlock = False
        if applied:
            self.application_update = (
                "The user confirmed the main door unlock, and the "
                "application unlocked it successfully."
            )
        else:
            self.application_update = (
                "The user canceled the main door unlock. "
                "The door remains locked."
            )
