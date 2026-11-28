"""Public Weather API tool – fetches live current weather via Open-Meteo (no API key required)."""
from __future__ import annotations

import json
import logging
import urllib.parse
import urllib.request

logger = logging.getLogger(__name__)

_GEO_URL = "https://geocoding-api.open-meteo.com/v1/search"
_WEATHER_URL = "https://api.open-meteo.com/v1/forecast"

_WMO_CODES = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    71: "Slight snow",
    73: "Moderate snow",
    75: "Heavy snow",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    95: "Thunderstorm",
}


class WeatherTool:
    name = "weather_api"
    description = (
        "Fetches current weather conditions (temperature, wind speed, conditions) "
        "for a given city or location using the public Open-Meteo API."
    )
    parameters = {
        "type": "object",
        "properties": {
            "location": {
                "type": "string",
                "description": "City or location name, e.g. 'London', 'Singapore', 'New York'.",
            }
        },
        "required": ["location"],
    }

    def run(self, arguments: dict) -> str:
        location = str(arguments.get("location", "")).strip()
        if not location:
            return "[weather_api error] 'location' parameter is required."

        try:
            geo_params = urllib.parse.urlencode({"name": location, "count": 1, "language": "en", "format": "json"})
            with urllib.request.urlopen(f"{_GEO_URL}?{geo_params}", timeout=8) as resp:
                geo_data = json.loads(resp.read().decode("utf-8"))

            results = geo_data.get("results")
            if not results:
                return f"Location '{location}' not found by weather geocoding API."

            place = results[0]
            lat = place["latitude"]
            lon = place["longitude"]
            resolved_name = place.get("name", location)
            country = place.get("country", "")

            wx_params = urllib.parse.urlencode({
                "latitude": lat,
                "longitude": lon,
                "current_weather": "true",
            })
            with urllib.request.urlopen(f"{_WEATHER_URL}?{wx_params}", timeout=8) as resp:
                wx_data = json.loads(resp.read().decode("utf-8"))

            cw = wx_data.get("current_weather", {})
            temp = cw.get("temperature")
            wind = cw.get("windspeed")
            code = cw.get("weathercode")
            condition = _WMO_CODES.get(code, f"Code {code}")

            label = f"{resolved_name}, {country}".strip(", ")
            return (
                f"Current weather in {label}: {condition}, "
                f"Temperature: {temp}°C, Wind: {wind} km/h."
            )
        except Exception as exc:
            logger.warning("WeatherTool failed for '%s': %s", location, exc)
            return f"[weather_api error] Could not fetch weather for '{location}': {exc}"

    def openai_schema(self) -> dict:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }
