"""Open-Meteo geocoding and current-conditions client."""

from __future__ import annotations

import json

import httpx

_TIMEOUT = httpx.Timeout(8.0, connect=3.0)
_WEATHER_CODES = {
    0: "clear",
    1: "mainly clear",
    2: "partly cloudy",
    3: "overcast",
    45: "fog",
    48: "rime fog",
    51: "light drizzle",
    53: "moderate drizzle",
    55: "dense drizzle",
    61: "light rain",
    63: "moderate rain",
    65: "heavy rain",
    71: "light snow",
    73: "moderate snow",
    75: "heavy snow",
    80: "rain showers",
    81: "moderate rain showers",
    82: "violent rain showers",
    95: "thunderstorm",
    96: "thunderstorm with hail",
    99: "thunderstorm with heavy hail",
}


async def get_current_weather(city: str) -> str:
    """Look up a city's current weather using the public Open-Meteo API."""
    if not isinstance(city, str) or not city.strip() or len(city) > 100:
        return json.dumps({"error": "Provide a city name of 1 to 100 characters."})
    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            location_response = await client.get(
                "https://geocoding-api.open-meteo.com/v1/search",
                params={"name": city.strip(), "count": 1, "language": "en", "format": "json"},
            )
            location_response.raise_for_status()
            results = location_response.json().get("results") or []
            if not results:
                return json.dumps({"error": "No matching city was found."})
            location = results[0]
            weather_response = await client.get(
                "https://api.open-meteo.com/v1/forecast",
                params={
                    "latitude": location["latitude"],
                    "longitude": location["longitude"],
                    "current": "temperature_2m,relative_humidity_2m,precipitation,weather_code,wind_speed_10m",
                    "timezone": "auto",
                },
            )
            weather_response.raise_for_status()
            current = weather_response.json().get("current")
            if not isinstance(current, dict):
                return json.dumps({"error": "Weather provider returned no current conditions."})
            current["condition"] = _WEATHER_CODES.get(current.get("weather_code"), "unknown")
            return json.dumps(
                {
                    "location": ", ".join(filter(None, [location.get("name"), location.get("admin1"), location.get("country")])),
                    "current": current,
                },
                ensure_ascii=False,
            )
    except httpx.HTTPStatusError:
        return json.dumps({"error": "Weather provider returned an unsuccessful response."})
    except httpx.RequestError:
        return json.dumps({"error": "Weather provider could not be reached."})
