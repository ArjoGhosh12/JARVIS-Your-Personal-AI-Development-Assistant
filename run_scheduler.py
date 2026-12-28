
from core import identity as brand
import time
import json

from core.productivity.reminder_scheduler import (
    reminder_scheduler
)

from core.productivity.notification_manager import (
    notification_manager
)


def main():

    print("=" * 55)

    print(brand.DISPLAY+" PRODUCTIVITY ENGINE")

    print("BACKGROUND REMINDER SCHEDULER")

    print("=" * 55)

    result = reminder_scheduler.start()

    if not result["success"]:

        print(
            "[ERROR]",
            result.get("error")
        )

        return

    print("[SYSTEM] Scheduler started.")

    print("[SYSTEM] Press Ctrl+C to stop.")

    displayed = set()

    try:

        while True:

            result = notification_manager.list_pending(
                limit=100
            )

            for notification in result["notifications"]:

                notification_id = notification["id"]

                if notification_id in displayed:

                    continue

                displayed.add(notification_id)

                print()

                print("=" * 55)

                print(f"[{brand.NAME} NOTIFICATION]")

                print(
                    notification["message"]
                )

                print(
                    "Priority:",
                    notification["priority"]
                )

                print(
                    "Notification ID:",
                    notification_id
                )

                print("=" * 55)

            time.sleep(1)

    except KeyboardInterrupt:

        print("\n[SYSTEM] Stopping scheduler.")

    finally:

        result = reminder_scheduler.stop()

        print(
            json.dumps(
                reminder_scheduler.status(),
                indent=2
            )
        )

        print("[SYSTEM] Shutdown:", result)


if __name__ == "__main__":

    main()
