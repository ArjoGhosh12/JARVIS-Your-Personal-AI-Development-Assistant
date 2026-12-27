
import requests

from datetime import datetime
from zoneinfo import ZoneInfo
from functools import lru_cache


GEOCODING_URL = (
    "https://geocoding-api.open-meteo.com/v1/search"
)

WEATHER_URL = (
    "https://api.open-meteo.com/v1/forecast"
)

DEFAULT_LOCATION = "Kolkata"

WEATHER_CODES = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Foggy",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Heavy drizzle",
    56: "Light freezing drizzle",
    57: "Heavy freezing drizzle",
    61: "Light rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Light snowfall",
    73: "Moderate snowfall",
    75: "Heavy snowfall",
    77: "Snow grains",
    80: "Light rain showers",
    81: "Moderate rain showers",
    82: "Heavy rain showers",
    85: "Light snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with light hail",
    99: "Thunderstorm with heavy hail"
}


@lru_cache(maxsize=128)
def get_location(city):

    city = city.strip()

    if not city:
        raise ValueError("Please specify a city.")

    # Resolve comma-qualified locations without silently selecting another region.
    name, *qualifiers = [part.strip() for part in city.split(",")]
    response = requests.get(
        GEOCODING_URL,
        params={
            "name": name,
            "count": 5,
            "language": "en",
            "format": "json"
        },
        timeout=8
    )

    response.raise_for_status()

    results = response.json().get("results", [])

    if qualifiers:
        results = [row for row in results if all(
            q.casefold() in {str(row.get(field, "")).casefold()
                            for field in ("admin1", "admin2", "country", "country_code")}
            for q in qualifiers if q)]
    if not results:
        raise ValueError(
            f"Could not find the location {city}."
        )

    location = results[0]

    return {
        "name": location["name"],
        "country": location.get("country", ""),
        "region": location.get("admin1", ""),
        "latitude": location["latitude"],
        "longitude": location["longitude"],
        "timezone": location["timezone"]
    }


def get_city_time(city):

    try:

        location = get_location(city)

        now = datetime.now(
            ZoneInfo(location["timezone"])
        )

        return {
            "success": True,
            "city": location["name"],
            "country": location["country"],
            "time": now.strftime("%I:%M %p").lstrip("0"),
            "date": now.strftime("%A, %d %B %Y"),
            "timezone": location["timezone"]
        }

    except Exception as error:

        return {
            "success": False,
            "error": str(error)
        }


def get_weather(city):

    try:

        location = get_location(city)

        response = requests.get(
            WEATHER_URL,
            params={
                "latitude": location["latitude"],
                "longitude": location["longitude"],
                "current": ",".join([
                    "temperature_2m",
                    "relative_humidity_2m",
                    "apparent_temperature",
                    "precipitation",
                    "weather_code",
                    "wind_speed_10m",
                    "is_day"
                ]),
                "temperature_unit": "celsius",
                "wind_speed_unit": "kmh",
                "timezone": location["timezone"]
            },
            timeout=10
        )

        response.raise_for_status()

        current = response.json()["current"]

        return {
            "success": True,
            "city": location["name"],
            "country": location["country"],
            "temperature": current["temperature_2m"],
            "feels_like": current["apparent_temperature"],
            "humidity": current["relative_humidity_2m"],
            "wind_speed": current["wind_speed_10m"],
            "precipitation": current["precipitation"],
            "condition": WEATHER_CODES.get(
                current["weather_code"],
                "Unknown conditions"
            ),
            "observation_time": current["time"],
            "source": "Open-Meteo"
        }

    except Exception as error:

        return {
            "success": False,
            "error": str(error)
        }


def get_weather_forecast(city, days=3):

    try:

        days = max(1, min(int(days), 7))

        location = get_location(city)

        response = requests.get(
            WEATHER_URL,
            params={
                "latitude": location["latitude"],
                "longitude": location["longitude"],
                "daily": ",".join([
                    "weather_code",
                    "temperature_2m_max",
                    "temperature_2m_min",
                    "precipitation_probability_max"
                ]),
                "timezone": location["timezone"],
                "forecast_days": days
            },
            timeout=10
        )

        response.raise_for_status()

        daily = response.json()["daily"]

        forecast = []

        for index, date in enumerate(daily["time"]):

            forecast.append({
                "date": date,
                "maximum_temperature":
                    daily["temperature_2m_max"][index],
                "minimum_temperature":
                    daily["temperature_2m_min"][index],
                "rain_probability":
                    daily["precipitation_probability_max"][index],
                "condition": WEATHER_CODES.get(
                    daily["weather_code"][index],
                    "Unknown conditions"
                )
            })

        return {
            "success": True,
            "city": location["name"],
            "country": location["country"],
            "forecast": forecast,
            "source": "Open-Meteo"
        }

    except Exception as error:

        return {
            "success": False,
            "error": str(error)
        }
