
import re
import calendar

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from core.productivity.database import (
    load_productivity_settings
)

from core.productivity.datetime_parser import (
    datetime_parser
)


class RecurrenceParser:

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
            "recurrence", {}
        )

        self.timezone = ZoneInfo(
            self.settings.get(
                "timezone", "Asia/Kolkata"
            )
        )

    # ======================================================
    # PARSE RECURRENCE
    # ======================================================

    def parse(self, expression, now=None):

        try:

            if not self.config.get("enabled", True):

                raise ValueError(
                    "Recurring schedules are disabled."
                )

            if now is None:

                now = datetime.now(self.timezone)

            elif now.tzinfo is None:

                raise ValueError(
                    "Reference time must be timezone-aware."
                )

            else:

                now = now.astimezone(self.timezone)

            text = datetime_parser.normalize(
                expression
            )

            text = text.replace(
                "on the first of every month",
                "every month on day 1"
            )

            text = text.replace(
                "every weekday",
                "every monday and tuesday and "
                "wednesday and thursday and friday"
            )

            text = text.replace(
                "every weekend",
                "every saturday and sunday"
            )

            # Resolve recurring periods using configured defaults.
            periods = {
                "morning": "08:00",
                "afternoon": "14:00",
                "evening": "18:00",
                "night": "21:00"
            }

            for period, default in periods.items():

                if text == f"every {period}":

                    clock = datetime_parser.config.get(
                        f"default_{period}_time",
                        default
                    )

                    text = f"every day at {clock}"

                    break

            match = re.fullmatch(
                r"(.+?)\s+at\s+(.+)",
                text
            )

            if not match:

                raise ValueError(
                    "Recurring schedules require an explicit time."
                )

            pattern = match.group(1)

            clock = datetime_parser.parse_clock(
                match.group(2)
            )

            if clock is None:

                raise ValueError(
                    "Invalid recurring schedule time."
                )

            hour, minute = clock

            rule = {

                "version": 1,

                "frequency": None,

                "interval": 1,

                "hour": hour,

                "minute": minute,

                "weekdays": [],

                "day_of_month": None,

                "timezone": str(self.timezone),

                "anchor_date": now.date().isoformat(),

                "monthly_policy": "skip"
            }

            # Daily recurrence.
            daily = re.fullmatch(
                r"every\s+(?:(\d+)\s+)?days?",
                pattern
            )

            if daily:

                rule["frequency"] = "daily"

                rule["interval"] = int(
                    daily.group(1) or 1
                )

            # Weekly recurrence.
            elif pattern == "every week":

                rule["frequency"] = "weekly"

                rule["weekdays"] = [
                    now.weekday()
                ]

            # Monthly recurrence.
            elif pattern == "every month":

                rule["frequency"] = "monthly"

                rule["day_of_month"] = now.day

            else:

                monthly = re.fullmatch(
                    r"every month on day (\d{1,2})",
                    pattern
                )

                if monthly:

                    day = int(monthly.group(1))

                    if not 1 <= day <= 31:

                        raise ValueError(
                            "Invalid day of month."
                        )

                    rule["frequency"] = "monthly"

                    rule["day_of_month"] = day

                elif pattern.startswith("every "):

                    weekday_text = pattern[6:]

                    names = re.split(
                        r"\s+and\s+|\s*,\s*",
                        weekday_text
                    )

                    if not all(
                        name in self.WEEKDAYS
                        for name in names
                    ):

                        raise ValueError(
                            "Unsupported recurring expression."
                        )

                    rule["frequency"] = "weekly"

                    rule["weekdays"] = sorted({
                        self.WEEKDAYS[name]
                        for name in names
                    })

            if rule["frequency"] is None:

                raise ValueError(
                    "Could not determine recurrence frequency."
                )

            if rule["frequency"] not in self.config.get(
                "supported_frequencies",
                ["daily", "weekly", "monthly"]
            ):

                raise ValueError(
                    "This recurrence frequency is disabled."
                )

            maximum = self.config.get(
                "maximum_interval", 365
            )

            if not 1 <= rule["interval"] <= maximum:

                raise ValueError(
                    "Invalid recurrence interval."
                )

            next_time = self.next_occurrence(
                rule,
                after=now
            )

            return {

                "success": True,

                "expression": expression,

                "rule": rule,

                "description": self.describe(rule),

                "next_local_time": next_time.isoformat(
                    timespec="microseconds"
                ),

                "next_scheduled_at": next_time.astimezone(
                    timezone.utc
                ).isoformat(
                    timespec="microseconds"
                )
            }

        except Exception as error:

            return {
                "success": False,
                "expression": expression,
                "error": str(error)
            }

    # ======================================================
    # CALCULATE NEXT OCCURRENCE
    # ======================================================

    def next_occurrence(self, rule, after=None):

        zone = ZoneInfo(rule["timezone"])

        if after is None:

            after = datetime.now(zone)

        elif after.tzinfo is None:

            raise ValueError(
                "Reference time must be timezone-aware."
            )

        else:

            after = after.astimezone(zone)

        frequency = rule["frequency"]

        interval = int(rule.get("interval", 1))

        hour = int(rule["hour"])

        minute = int(rule["minute"])

        if interval < 1:
            raise ValueError("Invalid recurrence interval.")

        if not 0 <= hour <= 23:
            raise ValueError("Invalid recurrence hour.")

        if not 0 <= minute <= 59:
            raise ValueError("Invalid recurrence minute.")

        candidate = after.replace(
            hour=hour,
            minute=minute,
            second=0,
            microsecond=0
        )

        anchor = datetime.fromisoformat(
            rule["anchor_date"]
        ).date()

        # Daily recurrence with a stable calendar anchor.
        if frequency == "daily":

            days_since_anchor = (
                candidate.date() - anchor
            ).days

            if days_since_anchor < 0:

                candidate += timedelta(
                    days=-days_since_anchor
                )

            else:

                remainder = days_since_anchor % interval

                if remainder:

                    candidate += timedelta(
                        days=interval - remainder
                    )

            if candidate <= after:

                candidate += timedelta(days=interval)

            return candidate

        # Weekly recurrence.
        if frequency == "weekly":

            weekdays = set(rule["weekdays"])

            if not weekdays or not weekdays.issubset(
                set(range(7))
            ):

                raise ValueError(
                    "Invalid recurring weekdays."
                )

            if interval != 1:

                raise ValueError(
                    "Multi-week intervals are not supported yet."
                )

            for offset in range(8):

                target = candidate + timedelta(
                    days=offset
                )

                if (
                    target.weekday() in weekdays
                    and target > after
                    and target.date() >= anchor
                ):

                    return target

        # Monthly recurrence.
        if frequency == "monthly":

            requested_day = int(
                rule["day_of_month"]
            )

            if not 1 <= requested_day <= 31:

                raise ValueError(
                    "Invalid recurring day of month."
                )

            if interval != 1:

                raise ValueError(
                    "Multi-month intervals are not supported yet."
                )

            year = after.year

            month = after.month

            for _ in range(24):

                last_day = calendar.monthrange(
                    year, month
                )[1]

                if requested_day <= last_day:

                    target = datetime(
                        year,
                        month,
                        requested_day,
                        hour,
                        minute,
                        tzinfo=zone
                    )

                    if (
                        target > after
                        and target.date() >= anchor
                    ):

                        return target

                # Skip months without the requested date.
                month += 1

                if month > 12:

                    month = 1

                    year += 1

        raise ValueError(
            "Could not calculate the next occurrence."
        )

    # ======================================================
    # HUMAN-READABLE DESCRIPTION
    # ======================================================

    def describe(self, rule):

        clock = datetime(
            2000,
            1,
            1,
            rule["hour"],
            rule["minute"]
        ).strftime("%I:%M %p")

        frequency = rule["frequency"]

        if frequency == "daily":

            interval = rule["interval"]

            if interval == 1:

                return f"Every day at {clock}"

            return f"Every {interval} days at {clock}"

        if frequency == "weekly":

            names = [
                calendar.day_name[day]
                for day in rule["weekdays"]
            ]

            return (
                f"Every {', '.join(names)} "
                f"at {clock}"
            )

        if frequency == "monthly":

            return (
                f"Every month on day "
                f"{rule['day_of_month']} at {clock}"
            )

        return "Unknown recurrence"


recurrence_parser = RecurrenceParser()
