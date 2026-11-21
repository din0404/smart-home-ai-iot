import json
import unittest
from io import BytesIO
from urllib.parse import parse_qs, urlparse
from urllib.error import URLError
from unittest.mock import patch

from src.utils.open_meteo import OpenMeteoClient, OpenMeteoError


class OpenMeteoClientTests(unittest.TestCase):
    def test_reads_current_seoul_weather_and_air_quality(self):
        weather_payload = {
            "current": {
                "time": "2026-11-21T12:30",
                "temperature_2m": 0.6,
                "apparent_temperature": -4.3,
                "relative_humidity_2m": 34,
                "weather_code": 2,
                "wind_speed_10m": 10.0,
            },
            "current_units": {
                "temperature_2m": "°C",
                "relative_humidity_2m": "%",
                "wind_speed_10m": "km/h",
            },
        }
        air_quality_payload = {
            "current": {
                "time": "2026-11-21T12:00",
                "us_aqi": 61,
                "pm2_5": 9.1,
                "pm10": 12.0,
            },
            "current_units": {"pm2_5": "μg/m³"},
        }
        responses = [
            BytesIO(json.dumps(weather_payload).encode()),
            BytesIO(json.dumps(air_quality_payload).encode()),
        ]

        with patch(
            "src.utils.open_meteo.urlopen",
            side_effect=responses,
        ) as open_url:
            client = OpenMeteoClient()
            weather = client.get_current_weather()
            air_quality = client.get_current_air_quality()

        self.assertEqual(weather["city"], "Seoul")
        self.assertEqual(weather["temperature"], 0.6)
        self.assertEqual(weather["condition"], "Partly cloudy")
        self.assertEqual(air_quality["us_aqi"], 61)
        self.assertEqual(air_quality["us_aqi_category"], "Moderate")
        self.assertEqual(air_quality["pm2_5"], 9.1)

        weather_request = open_url.call_args_list[0].args[0]
        weather_params = parse_qs(urlparse(weather_request.full_url).query)
        self.assertEqual(weather_params["timezone"], ["Asia/Seoul"])
        self.assertEqual(weather_params["latitude"], ["37.5665"])

    def test_reports_network_and_invalid_response_errors(self):
        client = OpenMeteoClient()
        with patch(
            "src.utils.open_meteo.urlopen",
            side_effect=URLError("offline"),
        ):
            with self.assertRaisesRegex(OpenMeteoError, "Could not retrieve"):
                client.get_current_weather()

        with patch(
            "src.utils.open_meteo.urlopen",
            return_value=BytesIO(b"{}"),
        ):
            with self.assertRaisesRegex(
                OpenMeteoError,
                "without current conditions",
            ):
                client.get_current_weather()


if __name__ == "__main__":
    unittest.main()
