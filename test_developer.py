
import json

from core.developer.server_manager import server_manager

from core.developer.process_monitor import (
    monitor_services,
    system_resources
)


def display(result):

    print(json.dumps(
        result,
        indent=4,
        default=str
    ))


def main():

    while True:

        print("""
========================================
        JARVIS DEVELOPER CONSOLE
========================================

1. List configured services
2. Start service
3. Stop service
4. Restart service
5. Show service status
6. Open development website
7. Read server logs
8. Monitor resource usage
9. Stop all services
0. Exit

========================================
""")

        choice = input("Select option: ").strip()

        try:

            if choice == "0":
                break

            elif choice == "1":

                display(server_manager.load_config())

            elif choice in ["2", "3", "4", "6", "7"]:

                project = input("Project: ").strip()
                service = input("Service: ").strip()

                actions = {
                    "2": server_manager.start,
                    "3": server_manager.stop,
                    "4": server_manager.restart,
                    "6": server_manager.open_website,
                    "7": server_manager.read_logs
                }

                display(actions[choice](project, service))

            elif choice == "5":

                display(server_manager.status())

            elif choice == "8":

                display({
                    "system": system_resources(),
                    "services": monitor_services()
                })

            elif choice == "9":

                display(server_manager.stop_all())

            else:
                print("Invalid option.")

        except Exception as error:

            print(f"ERROR: {error}")


if __name__ == "__main__":

    try:
        main()

    except KeyboardInterrupt:
        pass

    finally:
        server_manager.stop_all()
