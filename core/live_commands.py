
import re
from core.identity import strip_prefix

from core.live_information import (
    get_city_time,
    get_weather,
    DEFAULT_LOCATION
)


def handle_live_command(text):

    command = strip_prefix(text).casefold().rstrip(".!?")

    command = " ".join(command.split())

    time_patterns = [
        r"what time is it in (.+)",
        r"(?:what is|what's) (?:the )?"
        r"(?:current )?(?:local )?time in (.+)",

        r"(?:tell|give) me (?:the )?"
        r"(?:current )?time in (.+)",

        r"(?:current )?time in (.+)"
    ]

    weather_patterns = [
        r"(?:what is|what's) (?:the )?"
        r"(?:current )?(?:weather|temperature) in (.+)",

        r"(?:how is|how's) (?:the )?weather in (.+)",

        r"(?:tell|give) me (?:the )?"
        r"(?:current )?(?:weather|temperature) in (.+)",

        r"(?:current )?(?:weather|temperature) in (.+)",

        r"how (?:hot|cold) is it in (.+)"
    ]

    for pattern in time_patterns:

        match = re.fullmatch(pattern, command)

        if not match:
            continue

        city = match.group(1).strip()

        result = get_city_time(city)

        if not result["success"]:

            return (
                "I could not retrieve the local time "
                "for that location, sir."
            )

        return (
            f"It is currently {result['time']} "
            f"in {result['city']}, sir."
        )

    city = None

    if command in {
        "what is the weather",
        "what's the weather",
        "what is the temperature",
        "what's the temperature",
        "current weather",
        "current temperature"
    }:

        city = DEFAULT_LOCATION

    else:

        for pattern in weather_patterns:

            match = re.fullmatch(pattern, command)

            if match:

                city = match.group(1).strip()

                break

    if city is not None:

        result = get_weather(city)

        if not result["success"]:

            return (
                "I could not retrieve the current "
                "weather for that location, sir."
            )

        return (
            f"It is currently {result['temperature']:g} "
            f"degrees Celsius in {result['city']}, sir, "
            f"with {result['condition'].lower()}. "
            f"It feels like {result['feels_like']:g} "
            f"degrees, and the humidity is "
            f"{result['humidity']} percent."
        )

    return None
