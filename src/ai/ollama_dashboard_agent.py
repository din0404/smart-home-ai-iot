import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from src.ai.dashboard_agent_base import DashboardAgentBase
from src.utils.open_meteo import OpenMeteoError


class OllamaConnectionError(RuntimeError):
    """Raised when the local Ollama server cannot handle a request."""


class OllamaDashboardAgent(DashboardAgentBase):
    """Smart-home assistant backed by a locally hosted Ollama model."""

    def __init__(
        self,
        automation,
        activity_store,
        model=None,
        host=None,
        timeout=120,
    ):
        super().__init__(automation, activity_store, source="Ollama assistant")
        self.model = model or os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
        self.host = (
            host or os.getenv("OLLAMA_HOST", "http://localhost:11434")
        ).rstrip("/")
        self.timeout = timeout
        self.messages = [
            {
                "role": "system",
                "content": (
                    "You are a smart home assistant. Answer in the user's "
                    "language. Use tools for current home state, history, "
                    "weather, air quality, and explicitly requested device "
                    "controls. Direct device controls are recorded. For any "
                    "home mode change, call propose_home_mode and wait for "
                    "confirmation. For unlocking the main door, call "
                    "request_unlock_main_door and wait for confirmation. "
                    "When the user says they are heading out or going out "
                    "for a run, call propose_home_mode with AWAY and retrieve "
                    "both Seoul weather and air quality in the same turn. Do "
                    "not wait for the user to request weather. Never apply AWAY "
                    "without confirmation. Tell the user the current "
                    "temperature in Celsius, weather conditions, and air-quality "
                    "index/category, cite Open-Meteo, and directly ask whether "
                    "they want to confirm AWAY. Do not suggest unrelated device "
                    "changes unless asked. "
                    "Never claim a mode or door unlock was applied unless the "
                    "application confirms it. Weather tools report outdoor "
                    "estimates for Seoul from Open-Meteo, not indoor sensor "
                    "readings. If weather or air-quality tools fail, say the "
                    "current data could not be retrieved instead of guessing. "
                    "Use activity tools for questions about activity history "
                    "and sedentary reminders; use get_current_time for the "
                    "current Seoul date and time. "
                ),
            }
        ]

    @staticmethod
    def _tool(name, description, properties=None, required=None):
        return {
            "type": "function",
            "function": {
                "name": name,
                "description": description,
                "parameters": {
                    "type": "object",
                    "properties": properties or {},
                    "required": required or [],
                },
            },
        }

    @classmethod
    def _tools(cls):
        def string(values=None):
            return {
                "type": "string",
                **({"enum": values} if values else {}),
            }

        def number(kind, description):
            return {"type": kind, "description": description}

        return [
            cls._tool("get_home_state", "Get the current state of all home devices."),
            cls._tool(
                "get_current_time",
                "Get the current date and local time in Seoul, South Korea.",
            ),
            cls._tool("get_recent_actions", "Get the 10 most recent device changes."),
            cls._tool(
                "get_recent_activity_predictions",
                "Get the 10 most recent activity predictions, including "
                "confidence, user confirmation, and automation outcome.",
            ),
            cls._tool(
                "get_activity_history",
                "Get activity predictions within an inclusive date range in "
                "Seoul local time.",
                {
                    "start_date": string(),
                    "end_date": string(),
                },
                ["start_date", "end_date"],
            ),
            cls._tool(
                "get_recent_sedentary_reminders",
                "Get the 10 most recent reminders triggered after four or more "
                "consecutive sedentary activity samples.",
            ),
            cls._tool(
                "get_seoul_weather",
                "Get model-based current outdoor weather for Seoul, including "
                "temperature in Celsius.",
            ),
            cls._tool(
                "get_seoul_air_quality",
                "Get current modeled US AQI, PM2.5, and PM10 air-quality "
                "readings for Seoul.",
            ),
            cls._tool(
                "set_light_power",
                "Turn the living room light on or off.",
                {"power": string(["ON", "OFF"])},
                ["power"],
            ),
            cls._tool(
                "set_light_brightness",
                "Set living room light brightness from 0 to 100 percent.",
                {"brightness": number("integer", "Whole number from 0 to 100.")},
                ["brightness"],
            ),
            cls._tool(
                "set_light_color",
                "Set the living room light color.",
                {"color": string(["WARM", "NEUTRAL", "COOL"])},
                ["color"],
            ),
            cls._tool(
                "set_fan_power",
                "Turn the living room fan on or off.",
                {"power": string(["ON", "OFF"])},
                ["power"],
            ),
            cls._tool(
                "set_fan_speed",
                "Set the living room fan speed.",
                {"speed": string(["LOW", "MEDIUM", "HIGH"])},
                ["speed"],
            ),
            cls._tool(
                "set_ac_power",
                "Turn the living room air conditioner on or off.",
                {"power": string(["ON", "OFF"])},
                ["power"],
            ),
            cls._tool(
                "set_ac_temperature",
                "Set the air conditioner target temperature from 16 to 30 C.",
                {"temperature": number("number", "Number from 16 to 30 C.")},
                ["temperature"],
            ),
            cls._tool(
                "set_ac_mode",
                "Set the air conditioner mode.",
                {"mode": string(["COOL", "HEAT", "FAN"])},
                ["mode"],
            ),
            cls._tool(
                "set_curtains_position",
                "Set curtains to 0 (closed), 50 (half), or 100 (open) percent.",
                {
                    "position": number(
                        "integer",
                        "Use 0 for closed, 50 for half open, or 100 for open.",
                    )
                },
                ["position"],
            ),
            cls._tool("lock_main_door", "Lock the main door."),
            cls._tool(
                "request_unlock_main_door",
                "Request to unlock the main door. The user must confirm before "
                "it unlocks.",
            ),
            cls._tool(
                "set_room_temperature",
                "Set the simulated living room temperature sensor from -20 to 60 C.",
                {"temperature": number("number", "Number from -20 to 60 C.")},
                ["temperature"],
            ),
            cls._tool(
                "set_room_motion",
                "Set whether motion is currently detected by the simulated "
                "living room sensor.",
                {"detected": {"type": "boolean"}},
                ["detected"],
            ),
            cls._tool(
                "run_sensor_rules",
                "Run the same environmental sensor automation rules as the dashboard.",
            ),
            cls._tool(
                "propose_home_mode",
                "Propose a home mode for the user to confirm. This does not "
                "change devices.",
                {"mode": string(["ACTIVE", "RELAX", "REST", "AWAY"])},
                ["mode"],
            ),
        ]

    def check_connection(self):
        try:
            response = self._request("GET", "/api/tags")
        except OllamaConnectionError as error:
            raise OllamaConnectionError(
                f"Cannot reach Ollama at {self.host}. Start Ollama and try again."
            ) from error

        model_names = {
            model.get("name")
            for model in response.get("models", [])
            if isinstance(model, dict)
        }
        if self.model not in model_names:
            raise OllamaConnectionError(
                f"Model '{self.model}' is not downloaded. Run "
                f"`ollama pull {self.model}` and connect again."
            )

    def _request(self, method, path, payload=None):
        data = None
        headers = {}
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        request = Request(
            f"{self.host}{path}",
            data=data,
            headers=headers,
            method=method,
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                result = json.loads(response.read().decode("utf-8"))
        except (
            HTTPError,
            URLError,
            TimeoutError,
            OSError,
            json.JSONDecodeError,
        ) as error:
            raise OllamaConnectionError(f"Ollama request failed: {error}") from error
        if not isinstance(result, dict):
            raise OllamaConnectionError("Ollama returned an invalid response.")
        if result.get("error"):
            raise OllamaConnectionError(result["error"])
        return result

    def ask(self, message):
        self.pending_unlock = False
        if self.application_update:
            message = f"{self.application_update}\n\nUser message: {message}"
            self.application_update = None
        self.messages.append({"role": "user", "content": message})

        for _ in range(5):
            response = self._request(
                "POST",
                "/api/chat",
                {
                    "model": self.model,
                    "messages": self.messages,
                    "tools": self._tools(),
                    "stream": False,
                },
            )
            assistant_message = response.get("message")
            if not isinstance(assistant_message, dict):
                raise OllamaConnectionError("Ollama returned no assistant message.")
            self.messages.append(assistant_message)
            tool_calls = assistant_message.get("tool_calls") or []
            if not tool_calls:
                return {
                    "text": assistant_message.get("content", ""),
                    "pending_mode": self.pending_mode,
                    "pending_unlock": self.pending_unlock,
                }

            for tool_call in tool_calls:
                function = tool_call.get("function", {})
                name = function.get("name")
                args = function.get("arguments", {})
                try:
                    if not isinstance(args, dict):
                        raise ValueError("Tool arguments must be an object.")
                    result = self._execute_tool(name, args)
                except (OpenMeteoError, ValueError, KeyError) as error:
                    result = {"error": str(error)}
                self.messages.append(
                    {
                        "role": "tool",
                        "name": name or "unknown",
                        "content": json.dumps(result, ensure_ascii=False),
                    }
                )

        raise RuntimeError("Ollama exceeded the tool-call limit.")
