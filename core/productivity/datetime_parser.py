
import re
import math

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import dateparser

from core.productivity.database import (
    load_productivity_settings
)


class DateTimeParser:

    NUMBER_WORDS = {
        "zero": 0,
        "one": 1,
        "two": 2,
        "three": 3,
        "four": 4,
        "five": 5,
        "six": 6,
        "seven": 7,
        "eight": 8,
        "nine": 9,
        "ten": 10,
        "eleven": 11,
        "twelve": 12,
        "thirteen": 13,
        "fourteen": 14,
        "fifteen": 15,
        "sixteen": 16,
        "seventeen": 17,
        "eighteen": 18,
        "nineteen": 19,
        "twenty": 20,
        "thirty": 30,
        "forty": 40,
        "fifty": 50,
        "sixty": 60
    }

    WEEKDAYS = {
        "monday": 0,
        "tuesday": 1,
        "wednesday": 2,
        "thursday": 3,
        "friday": 4,
        "saturday": 5,
        "sunday": 6
    }

    def __init__(self):

        self.settings = load_productivity_settings()

        self.config = self.settings.get(
            "datetime_parser", {}
        )

        self.timezone_name = self.settings.get(
            "timezone", "Asia/Kolkata"
        )

        self.timezone = ZoneInfo(
            self.timezone_name
        )

    # ======================================================
    # NORMALIZATION
    # ======================================================

    def normalize(self, text):

        if not isinstance(text, str):
            raise ValueError("Time expression must be text.")

        text = text.casefold().strip()

        text = re.sub(r"\s+", " ", text)

        text = re.sub(r"\ba\.m\.", "am", text)
        text = re.sub(r"\bp\.m\.", "pm", text)

        text = re.sub(
            r"\bhalf an hour\b",
            "30 minutes",
            text
        )

        text = re.sub(
            r"\bquarter of an hour\b",
            "15 minutes",
            text
        )

        text = re.sub(
            r"\b(?:a|an)\s+(second|minute|hour|day|week)\b",
            r"1 \1",
            text
        )

        units = {
            "second", "seconds",
            "minute", "minutes",
            "hour", "hours",
            "day", "days",
            "week", "weeks"
        }

        words = text.split()

        normalized = []

        index = 0

        while index < len(words):

            word = words[index]

            if word in self.NUMBER_WORDS:

                value = self.NUMBER_WORDS[word]

                # Handle twenty five, thirty two, etc.
                if (
                    value >= 20
                    and index + 1 < len(words)
                    and words[index + 1] in self.NUMBER_WORDS
                    and 0 < self.NUMBER_WORDS[
                        words[index + 1]
                    ] < 10
                ):

                    value += self.NUMBER_WORDS[
                        words[index + 1]
                    ]

                    index += 1

                normalized.append(str(value))

            else:

                normalized.append(word)

            index += 1

        return " ".join(normalized)

    # ======================================================
    # RELATIVE EXPRESSIONS
    # ======================================================

    def parse_relative(self, text, now):

        match = re.fullmatch(
            r"(?:in\s+)?"
            r"(\d+(?:\.\d+)?)\s*"
            r"(seconds?|minutes?|hours?|days?|weeks?)"
            r"(?:\s+from now)?",
            text
        )

        if not match:
            return None

        value = float(match.group(1))

        if not math.isfinite(value) or value <= 0:

            raise ValueError(
                "Duration must be positive."
            )

        unit = match.group(2).rstrip("s")

        multipliers = {
            "second": 1,
            "minute": 60,
            "hour": 3600,
            "day": 86400,
            "week": 604800
        }

        seconds = value * multipliers[unit]

        maximum = (
            self.config.get(
                "maximum_future_days", 365
            ) * 86400
        )

        if seconds > maximum:

            raise ValueError(
                "Duration exceeds the scheduling limit."
            )

        return (
            now.astimezone(timezone.utc)
            + timedelta(seconds=seconds)
        ).astimezone(self.timezone)

    # ======================================================
    # CLOCK EXPRESSIONS
    # ======================================================

    def parse_clock(self, text, period=None):

        text = text.strip()

        match = re.fullmatch(
            r"(\d{1,2})"
            r"(?::(\d{2}))?"
            r"\s*(am|pm)?",
            text
        )

        if not match:
            return None

        hour = int(match.group(1))

        minute = int(match.group(2) or 0)

        meridiem = match.group(3)

        if minute > 59:
            raise ValueError("Invalid minute.")

        if meridiem:

            if not 1 <= hour <= 12:
                raise ValueError("Invalid 12-hour clock.")

            hour %= 12

            if meridiem == "pm":
                hour += 12

        elif period in {
            "afternoon", "evening", "night", "tonight"
        }:

            if 1 <= hour < 12:
                hour += 12

        if not 0 <= hour <= 23:
            raise ValueError("Invalid hour.")

        return hour, minute

    # ======================================================
    # NAMED DAYS AND PERIODS
    # ======================================================

    def parse_named_day(self, text, now):

        match = re.fullmatch(
            r"(today|tomorrow|day after tomorrow|tonight)"
            r"(?:\s+(morning|afternoon|evening|night))?"
            r"(?:\s+(?:at\s+)?(.+))?",
            text
        )

        if not match:
            return None

        day_name = match.group(1)

        period = match.group(2)

        clock_text = match.group(3)

        offsets = {
            "today": 0,
            "tomorrow": 1,
            "day after tomorrow": 2,
            "tonight": 0
        }

        target = now + timedelta(
            days=offsets[day_name]
        )

        if day_name == "tonight":
            period = "night"

        if clock_text:

            clock = self.parse_clock(
                clock_text, period
            )

            if clock is None:
                raise ValueError("Invalid clock expression.")

        elif period:

            defaults = {
                "morning": "08:00",
                "afternoon": "14:00",
                "evening": "18:00",
                "night": "21:00"
            }

            default = self.config.get(
                f"default_{period}_time",
                defaults[period]
            )

            clock = self.parse_clock(default)

        else:

            raise ValueError(
                "Please specify a time for that day."
            )

        return target.replace(
            hour=clock[0],
            minute=clock[1],
            second=0,
            microsecond=0
        )

    # ======================================================
    # WEEKDAY EXPRESSIONS
    # ======================================================

    def parse_weekday(self, text, now):

        match = re.fullmatch(
            r"(?:(next|this)\s+)?"
            r"(monday|tuesday|wednesday|thursday|"
            r"friday|saturday|sunday)"
            r"\s+(?:at\s+)?(.+)",
            text
        )

        if not match:
            return None

        modifier = match.group(1)

        weekday = self.WEEKDAYS[
            match.group(2)
        ]

        clock = self.parse_clock(
            match.group(3)
        )

        if clock is None:
            raise ValueError("Invalid weekday time.")

        if modifier == "next":

            # Weekday in the next calendar week.
            days = 7 - now.weekday() + weekday

        elif modifier == "this":

            days = weekday - now.weekday()

        else:

            days = (weekday - now.weekday()) % 7

        target = (
            now + timedelta(days=days)
        ).replace(
            hour=clock[0],
            minute=clock[1],
            second=0,
            microsecond=0
        )

        if modifier is None and target <= now:

            target += timedelta(days=7)

        return target

    # ======================================================
    # GENERAL DATEPARSER FALLBACK
    # ======================================================

    def parse_general(self, text, now):

        result = dateparser.parse(
            text,
            languages=[
                self.config.get("language", "en")
            ],
            settings={
                "RELATIVE_BASE": now,
                "TIMEZONE": self.timezone_name,
                "RETURN_AS_TIMEZONE_AWARE": True,
                "PREFER_DATES_FROM": (
                    "future"
                    if self.config.get(
                        "prefer_future", True
                    )
                    else "current_period"
                ),
                "DATE_ORDER": self.config.get(
                    "date_order", "DMY"
                ),
                "PREFER_LOCALE_DATE_ORDER": False,
                "STRICT_PARSING": True
            }
        )

        if result is None:
            return None

        return result.astimezone(
            self.timezone
        )

    # ======================================================
    # MAIN PARSER
    # ======================================================

    def parse(self, expression, now=None):

        try:

            if now is None:

                now = datetime.now(self.timezone)

            elif now.tzinfo is None:

                raise ValueError(
                    "Reference time must be timezone-aware."
                )

            else:

                now = now.astimezone(self.timezone)

            text = self.normalize(expression)

            if not text or len(text) > 300:

                raise ValueError(
                    "Invalid time expression."
                )

            if text.startswith("every "):

                raise ValueError(
                    "Use the recurrence parser for recurring schedules."
                )

            result = None

            method = None

            parsers = [
                ("relative", self.parse_relative),
                ("named_day", self.parse_named_day),
                ("weekday", self.parse_weekday)
            ]

            for name, parser in parsers:

                result = parser(text, now)

                if result is not None:

                    method = name

                    break

            # Handle clock-only expressions such as "7 am".
            if result is None:

                clock = self.parse_clock(
                    re.sub(r"^at\s+", "", text)
                )

                if clock is not None:

                    result = now.replace(
                        hour=clock[0],
                        minute=clock[1],
                        second=0,
                        microsecond=0
                    )

                    if result <= now:

                        result += timedelta(days=1)

                    method = "clock"

            # Fallback for complete calendar dates.
            if result is None:

                # Avoid inventing a time for date-only inputs.
                if not re.search(
                    r"\d{1,2}:\d{2}|\d{1,2}\s*(?:am|pm)\b",
                    text
                ):

                    raise ValueError(
                        "Please provide an explicit time."
                    )

                result = self.parse_general(text, now)

                method = "dateparser"

            if result is None:

                raise ValueError(
                    "Could not understand the date and time."
                )

            if result <= now:

                raise ValueError(
                    "The requested time is in the past."
                )

            maximum = timedelta(
                days=self.config.get(
                    "maximum_future_days", 365
                )
            )

            if result - now > maximum:

                raise ValueError(
                    "Requested date exceeds the scheduling limit."
                )

            return {

                "success": True,

                "expression": expression,

                "normalized_expression": text,

                "method": method,

                "timezone": self.timezone_name,

                "local_time": result.isoformat(
                    timespec="microseconds"
                ),

                "scheduled_at": result.astimezone(
                    timezone.utc
                ).isoformat(
                    timespec="microseconds"
                ),

                "seconds_until": int(
                    (result - now).total_seconds()
                ),

                "display_time": result.strftime(
                    "%A, %d %B %Y at %I:%M:%S %p"
                )
            }

        except Exception as error:

            return {
                "success": False,
                "expression": expression,
                "error": str(error)
            }


datetime_parser = DateTimeParser()
