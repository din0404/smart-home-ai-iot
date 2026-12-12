import os

from google import genai
from google.genai import types

from src.ai.dashboard_agent_base import DashboardAgentBase
from src.utils.open_meteo import OpenMeteoError


class GeminiDashboardAgent(DashboardAgentBase):
    """Controls virtual devices and answers smart-home questions."""

    def __init__(self, automation, activity_store, api_key, model=None):
        if not api_key or not api_key.strip():
            raise ValueError("A Gemini API key is required.")

        super().__init__(automation, activity_store, source="Gemini assistant")
        self.model = model or os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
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
                    "going for a run, call propose_home_mode with AWAY and "
                    "retrieve both Seoul weather and air quality in the same "
                    "turn. Do not wait for the user to request weather. Never "
                    "apply AWAY without confirmation. Tell the user the current "
                    "temperature in Celsius, weather conditions, and air-quality "
                    "index/category, cite Open-Meteo, and directly ask whether "
                    "they want to confirm AWAY. Do not suggest unrelated device "
                    "changes unless asked. Use the weather and air-quality tools "
                    "for outdoor conditions, not simulated indoor sensors. If "
                    "either tool fails, say which current data could not be "
                    "retrieved instead of guessing. "
                    "Use activity tools for questions about activity history "
                    "and sedentary reminders; use get_current_time for the "
                    "current Seoul date and time. "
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
                            self._tool(
                                "get_current_time",
                                "Get the current date and local time in Seoul, South Korea.",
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
                                    "including confidence, user confirmation, "
                                    "and automation outcome."
                                ),
                                parameters=types.Schema(
                                    type=types.Type.OBJECT,
                                    properties={},
                                ),
                            ),
                            self._tool(
                                "get_activity_history",
                                "Get activity predictions within an inclusive "
                                "date range in Seoul local time.",
                                {
                                    "start_date": types.Schema(
                                        type=types.Type.STRING,
                                        description="Inclusive start date in YYYY-MM-DD format.",
                                    ),
                                    "end_date": types.Schema(
                                        type=types.Type.STRING,
                                        description="Inclusive end date in YYYY-MM-DD format.",
                                    ),
                                },
                                ["start_date", "end_date"],
                            ),
                            self._tool(
                                "get_recent_sedentary_reminders",
                                "Get the 10 most recent reminders triggered "
                                "after four or more consecutive sedentary "
                                "activity samples.",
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
                except (OpenMeteoError, ValueError, KeyError) as error:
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
