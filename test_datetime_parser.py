
import unittest

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from core.productivity.datetime_parser import (
    DateTimeParser
)

from core.productivity.recurrence_parser import (
    RecurrenceParser
)


class TestDateTimeParser(unittest.TestCase):

    def setUp(self):

        self.parser = DateTimeParser()

        self.now = datetime(
            2026, 12, 26, 10, 0,
            tzinfo=ZoneInfo("Asia/Kolkata")
        )

    def parse(self, expression):

        result = self.parser.parse(
            expression,
            now=self.now
        )

        self.assertTrue(
            result["success"],
            result.get("error")
        )

        return datetime.fromisoformat(
            result["local_time"]
        )

    def test_relative_seconds(self):

        result = self.parse("in 30 seconds")

        self.assertEqual(
            result,
            self.now + timedelta(seconds=30)
        )

    def test_relative_minutes(self):

        result = self.parse("in 30 minutes")

        self.assertEqual(
            result,
            self.now + timedelta(minutes=30)
        )

    def test_number_words(self):

        result = self.parse("in five minutes")

        self.assertEqual(
            result,
            self.now + timedelta(minutes=5)
        )

    def test_compound_number_words(self):

        result = self.parse(
            "in twenty five minutes"
        )

        self.assertEqual(
            result,
            self.now + timedelta(minutes=25)
        )

    def test_half_hour(self):

        result = self.parse("in half an hour")

        self.assertEqual(
            result,
            self.now + timedelta(minutes=30)
        )

    def test_relative_hours(self):

        result = self.parse("in two hours")

        self.assertEqual(
            result,
            self.now + timedelta(hours=2)
        )

    def test_tomorrow(self):

        result = self.parse("tomorrow at 8 am")

        self.assertEqual(
            result.day, 27
        )

        self.assertEqual(
            result.hour, 8
        )

    def test_tomorrow_morning(self):

        result = self.parse("tomorrow morning")

        self.assertEqual(
            result.hour, 8
        )

    def test_tonight(self):

        result = self.parse("tonight at 11")

        self.assertEqual(
            result.hour, 23
        )

    def test_next_monday(self):

        result = self.parse(
            "next Monday at 10 am"
        )

        self.assertEqual(
            result.day, 28
        )

        self.assertEqual(
            result.weekday(), 0
        )

    def test_clock_rollover(self):

        result = self.parse("at 7 am")

        self.assertEqual(
            result.day, 27
        )

        self.assertEqual(
            result.hour, 7
        )

    def test_explicit_date(self):

        result = self.parse(
            "31 December 2026 at 9 am"
        )

        self.assertEqual(result.day, 31)

        self.assertEqual(result.hour, 9)

    def test_past_time(self):

        result = self.parser.parse(
            "today at 7 am",
            now=self.now
        )

        self.assertFalse(result["success"])

    def test_invalid_clock(self):

        result = self.parser.parse(
            "tomorrow at 29:00",
            now=self.now
        )

        self.assertFalse(result["success"])

    def test_missing_time(self):

        result = self.parser.parse(
            "tomorrow",
            now=self.now
        )

        self.assertFalse(result["success"])

    def test_invalid_expression(self):

        result = self.parser.parse(
            "some random words",
            now=self.now
        )

        self.assertFalse(result["success"])

    def test_utc_conversion(self):

        result = self.parser.parse(
            "tomorrow at 8 am",
            now=self.now
        )

        utc = datetime.fromisoformat(
            result["scheduled_at"]
        )

        self.assertEqual(utc.hour, 2)

        self.assertEqual(utc.minute, 30)


class TestRecurrenceParser(unittest.TestCase):

    def setUp(self):

        self.parser = RecurrenceParser()

        self.now = datetime(
            2026, 12, 26, 10, 0,
            tzinfo=ZoneInfo("Asia/Kolkata")
        )

    def parse(self, expression):

        result = self.parser.parse(
            expression,
            now=self.now
        )

        self.assertTrue(
            result["success"],
            result.get("error")
        )

        return result

    def test_daily(self):

        result = self.parse(
            "every day at 7 am"
        )

        self.assertEqual(
            result["rule"]["frequency"],
            "daily"
        )

        next_time = datetime.fromisoformat(
            result["next_local_time"]
        )

        self.assertEqual(next_time.day, 27)

    def test_daily_interval(self):

        result = self.parse(
            "every two days at 9 am"
        )

        self.assertEqual(
            result["rule"]["interval"], 2
        )

        next_time = datetime.fromisoformat(
            result["next_local_time"]
        )

        self.assertEqual(next_time.day, 28)

    def test_weekly(self):

        result = self.parse(
            "every Monday at 10 am"
        )

        self.assertEqual(
            result["rule"]["weekdays"],
            [0]
        )

    def test_multiple_weekdays(self):

        result = self.parse(
            "every Monday and Friday at 6 pm"
        )

        self.assertEqual(
            result["rule"]["weekdays"],
            [0, 4]
        )

    def test_weekdays(self):

        result = self.parse(
            "every weekday at 8 am"
        )

        self.assertEqual(
            result["rule"]["weekdays"],
            [0, 1, 2, 3, 4]
        )

    def test_weekends(self):

        result = self.parse(
            "every weekend at 10 am"
        )

        self.assertEqual(
            result["rule"]["weekdays"],
            [5, 6]
        )

    def test_monthly(self):

        result = self.parse(
            "every month on day 15 at 9 am"
        )

        self.assertEqual(
            result["rule"]["day_of_month"],
            15
        )

    def test_first_of_month(self):

        result = self.parse(
            "on the first of every month at 8 am"
        )

        self.assertEqual(
            result["rule"]["day_of_month"],
            1
        )

    def test_monthly_skip(self):

        result = self.parse(
            "every month on day 31 at 9 am"
        )

        after = datetime(
            2027, 1, 31, 10, 0,
            tzinfo=ZoneInfo("Asia/Kolkata")
        )

        next_time = self.parser.next_occurrence(
            result["rule"],
            after=after
        )

        self.assertEqual(next_time.month, 3)

        self.assertEqual(next_time.day, 31)

    def test_invalid_monthly_day(self):

        result = self.parser.parse(
            "every month on day 35 at 9 am",
            now=self.now
        )

        self.assertFalse(result["success"])

    def test_default_evening(self):

        result = self.parse("every evening")

        self.assertEqual(
            result["rule"]["hour"],
            18
        )

    def test_next_occurrence(self):

        result = self.parse(
            "every Monday and Friday at 6 pm"
        )

        monday = datetime(
            2026, 12, 28, 18, 0,
            tzinfo=ZoneInfo("Asia/Kolkata")
        )

        next_time = self.parser.next_occurrence(
            result["rule"],
            after=monday
        )

        self.assertEqual(
            next_time.weekday(), 4
        )

        self.assertEqual(
            next_time.day, 1
        )

        self.assertEqual(
            next_time.year, 2027
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)
