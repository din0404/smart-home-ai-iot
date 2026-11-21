import getpass
import os

from google import genai
from google.genai import types


class GeminiHomeAgent:
    """Uses Gemini to answer questions and call safe home automation tools."""

    def __init__(self, automation, model=None):
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            api_key = getpass.getpass("Gemini API key (input hidden): ")
        if not api_key.strip():
            raise ValueError("A Gemini API key is required.")

        self.client = genai.Client(api_key=api_key)
        self.automation = automation
        self.model = model or os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
        self.chat = self.client.chats.create(
            model=self.model,
            config=types.GenerateContentConfig(
                system_instruction=(
                    "You are a smart home assistant. Use the available tools "
                    "for home state, mode changes, and clearly stated "
                    "activities. Never claim an action succeeded unless the "
                    "tool result confirms it."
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
                                name="set_home_mode",
                                description=(
                                    "Apply a predefined home mode. AWAY and REST "
                                    "lock the main door; modes never unlock it."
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
                            types.FunctionDeclaration(
                                name="apply_activity",
                                description=(
                                    "Apply the home automation rule for a "
                                    "clearly stated human activity."
                                ),
                                parameters=types.Schema(
                                    type=types.Type.OBJECT,
                                    properties={
                                        "activity": types.Schema(
                                            type=types.Type.STRING,
                                            enum=[
                                                "WALKING",
                                                "WALKING_UPSTAIRS",
                                                "WALKING_DOWNSTAIRS",
                                                "STANDING",
                                                "SITTING",
                                                "LAYING",
                                            ],
                                        )
                                    },
                                    required=["activity"],
                                ),
                            ),
                        ]
                    )
                ],
            ),
        )

    def ask(self, message):
        response = self.chat.send_message(message)

        while response.function_calls:
            function_responses = []
            for function_call in response.function_calls:
                if function_call.name == "get_home_state":
                    result = self.automation.home.get_home_state()
                elif function_call.name == "set_home_mode":
                    result = self.automation.set_mode(
                        function_call.args["mode"]
                    )
                elif function_call.name == "apply_activity":
                    result = self.automation.apply_activity(
                        function_call.args["activity"]
                    )
                else:
                    raise ValueError(
                        f"Unsupported tool requested: {function_call.name}"
                    )

                function_responses.append(
                    types.Part.from_function_response(
                        name=function_call.name,
                        response=result,
                    )
                )

            response = self.chat.send_message(
                types.Content(role="user", parts=function_responses)
            )

        return response.text or ""
