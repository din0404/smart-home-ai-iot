import json
from urllib.parse import urlencode
from urllib.request import Request, urlopen


class OpenMeteoError(RuntimeError):
    """Raised when current conditions cannot be retrieved or parsed."""


class OpenMeteoClient:
    """Fetches model-based current conditions for the Seoul test location."""

    LATITUDE = 37.5665
    LONGITUDE = 126.9780
    TIMEZONE = "Asia/Seoul"
    WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
    AIR_QUALITY_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"

    def get_current_weather(self):
        current, units = self._get_current(
            self.WEATHER_URL,
            (
                "temperature_2m",
                "apparent_temperature",
                "relative_humidity_2m",
                "weather_code",
                "wind_speed_10m",
            ),
        )
        return {
            "city": "Seoul",
            "timezone": self.TIMEZONE,
            "time": self._required(current, "time"),
            "temperature": self._required(current, "temperature_2m"),
            "temperature_unit": units.get("temperature_2m", "°C"),
            "feels_like": self._required(current, "apparent_temperature"),
            "humidity": self._required(current, "relative_humidity_2m"),
            "humidity_unit": units.get("relative_humidity_2m", "%"),
            "wind_speed": self._required(current, "wind_speed_10m"),
            "wind_speed_unit": units.get("wind_speed_10m", "km/h"),
            "condition": self._weather_condition(
                self._required(current, "weather_code")
            ),
            "source": "Open-Meteo",
        }

    def get_current_air_quality(self):
        current, units = self._get_current(
            self.AIR_QUALITY_URL,
            ("us_aqi", "pm2_5", "pm10"),
        )
        aqi = self._required(current, "us_aqi")
        return {
            "city": "Seoul",
            "timezone": self.TIMEZONE,
            "time": self._required(current, "time"),
            "us_aqi": aqi,
            "us_aqi_category": self._aqi_category(aqi),
            "pm2_5": self._required(current, "pm2_5"),
            "pm10": self._required(current, "pm10"),
            "particle_unit": units.get("pm2_5", "μg/m³"),
            "source": "Open-Meteo",
        }

    def _get_current(self, endpoint, variables):
        params = {
            "latitude": self.LATITUDE,
            "longitude": self.LONGITUDE,
            "current": ",".join(variables),
            "timezone": self.TIMEZONE,
        }
        request = Request(
            f"{endpoint}?{urlencode(params)}",
            headers={"User-Agent": "smart-home-ai-iot/1.0"},
        )
        try:
            with urlopen(request, timeout=10) as response:
                payload = json.load(response)
        except (OSError, ValueError) as error:
            raise OpenMeteoError(
                f"Could not retrieve current data from Open-Meteo: {error}"
            ) from error

        if not isinstance(payload, dict) or not isinstance(
            payload.get("current"), dict
        ):
            raise OpenMeteoError(
                "Open-Meteo returned a response without current conditions."
            )
        return payload["current"], payload.get("current_units", {})

    @staticmethod
    def _required(data, key):
        value = data.get(key)
        if value is None:
            raise OpenMeteoError(
                f"Open-Meteo did not return the requested value: {key}."
            )
        return value

    @staticmethod
    def _weather_condition(code):
        conditions = {
            0: "Clear sky",
            1: "Mainly clear",
            2: "Partly cloudy",
            3: "Overcast",
            45: "Fog",
            48: "Depositing rime fog",
            51: "Light drizzle",
            53: "Moderate drizzle",
            55: "Dense drizzle",
            56: "Light freezing drizzle",
            57: "Dense freezing drizzle",
            61: "Slight rain",
            63: "Moderate rain",
            65: "Heavy rain",
            66: "Light freezing rain",
            67: "Heavy freezing rain",
            71: "Slight snow",
            73: "Moderate snow",
            75: "Heavy snow",
            77: "Snow grains",
            80: "Slight rain showers",
            81: "Moderate rain showers",
            82: "Violent rain showers",
            85: "Slight snow showers",
            86: "Heavy snow showers",
            95: "Thunderstorm",
            96: "Thunderstorm with slight hail",
            99: "Thunderstorm with heavy hail",
        }
        return conditions.get(code, "Unknown")

    @staticmethod
    def _aqi_category(aqi):
        if aqi <= 50:
            return "Good"
        if aqi <= 100:
            return "Moderate"
        if aqi <= 150:
            return "Unhealthy for sensitive groups"
        if aqi <= 200:
            return "Unhealthy"
        if aqi <= 300:
            return "Very unhealthy"
        return "Hazardous"
