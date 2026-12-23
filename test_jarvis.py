
import requests
import time
import sys

BASE_URL = "http://127.0.0.1:8765"

session = requests.Session()

TESTS = [
    # General intelligence
    ("General", "Hello Jarvis"),
    ("General", "Who is Alan Turing?"),

    # System information
    ("System", "What is my CPU and RAM usage?"),

    # Internet research
    ("Internet", "Search the internet for the latest Python release"),
    ("Internet", "Search online for recent AI developments"),
    ("Internet", "Research the differences between PyTorch and TensorFlow"),

    # Live news
    ("News", "Tell me the latest news about India"),
    ("News", "Give me the latest AI news"),
    ("News", "Latest news about ISRO"),

    # Weather and time
    ("Weather", "What is the temperature in Kolkata?"),
    ("Weather", "What is the weather in London?"),
    ("Weather", "Give me the weather forecast for Bhubaneswar"),
    ("Time", "What is the current time in Tokyo?"),
    ("Time", "What is the current time in New York?"),

    # Project discovery
    ("Projects", "Give me all my development projects"),
    ("Projects", "List my registered projects"),

    # Git intelligence
    ("Git", "Check the Git status of JARVIS"),

    # Environment intelligence
    ("Environment", "Inspect the Python environment of JARVIS"),

    # Codebase intelligence
    ("Codebase", "Inspect the project structure of JARVIS"),
    ("Codebase", "Find the speak function in JARVIS"),
    ("Codebase", "Search the JARVIS source code for Groq"),
    ("Codebase", "Find all TODO comments in JARVIS"),

    # Development services
    ("Services", "List all running development services")
]


def check_backend():

    try:
        response = session.get(
            f"{BASE_URL}/health",
            timeout=10
        )

        response.raise_for_status()

        data = response.json()

        print("\n" + "=" * 65)
        print("JARVIS BACKEND HEALTH")
        print("=" * 65)

        for key, value in data.items():
            print(f"{key}: {value}")

        return True

    except Exception as error:

        print(f"\n[BACKEND ERROR] {error}")
        print("Start JARVIS before running this test.")

        return False


def run_test(index, category, command):

    print("\n" + "=" * 65)
    print(f"TEST {index} | {category.upper()}")
    print("=" * 65)
    print(f"YOU: {command}")

    start = time.perf_counter()

    try:

        response = session.post(
            f"{BASE_URL}/chat",
            json={"text": command},
            timeout=120
        )

        response.raise_for_status()

        data = response.json()

        elapsed = time.perf_counter() - start

        reply = data.get("reply", "")

        print(f"\nJARVIS: {reply}")
        print(f"\nResponse time: {elapsed:.2f}s")

        if data.get("confirm"):

            confirmation = data["confirm"]

            print("[APPROVAL REQUIRED]")
            print(confirmation.get("what", ""))

            # Reject automatically to avoid executing
            # operations or exposing private source code.
            rejection = session.post(
                f"{BASE_URL}/reject",
                json={"id": confirmation["id"]},
                timeout=15
            )

            rejection.raise_for_status()

            print("[APPROVAL CANCELLED]")

            return "APPROVAL"

        failure_patterns = [
            "something failed",
            "encountered an error",
            "could not retrieve",
            "could not find",
            "all search backends failed",
            "rate limit",
            "failed, sir",
            "timed out",
            "maximum number of processing steps",
            "awaiting your approval"
        ]

        if not reply.strip():

            print("[FAILED] Empty response")

            return "FAILED"

        if any(
            pattern in reply.casefold()
            for pattern in failure_patterns
        ):

            print("[FAILED] Error response detected")

            return "FAILED"

        print("[RESPONSE RECEIVED]")

        return "RECEIVED"

    except Exception as error:

        print(f"[FAILED] {type(error).__name__}: {error}")

        return "FAILED"


def main():

    if not check_backend():
        sys.exit(1)

    selected_tests = TESTS

    # Optional category filter.
    if len(sys.argv) > 1:

        category_filter = sys.argv[1].casefold()

        selected_tests = [
            test for test in TESTS
            if test[0].casefold() == category_filter
        ]

    if not selected_tests:

        print("No matching test category.")

        return

    results = {
        "RECEIVED": 0,
        "FAILED": 0,
        "APPROVAL": 0
    }

    failed_tests = []

    total_start = time.perf_counter()

    for index, (category, command) in enumerate(
        selected_tests,
        start=1
    ):

        result = run_test(index, category, command)

        results[result] += 1

        if result == "FAILED":
            failed_tests.append(command)

        # Reduce pressure on the Groq API.
        time.sleep(5)

    elapsed = time.perf_counter() - total_start

    print("\n" + "=" * 65)
    print("FINAL TEST REPORT")
    print("=" * 65)

    print(f"Total tests       : {len(selected_tests)}")
    print(f"Responses received: {results['RECEIVED']}")
    print(f"Failed            : {results['FAILED']}")
    print(f"Approval required : {results['APPROVAL']}")
    print(f"Total duration    : {elapsed:.2f}s")

    if failed_tests:

        print("\nFAILED COMMANDS:")

        for command in failed_tests:
            print(f" - {command}")

    print("\nTesting completed.")


if __name__ == "__main__":
    main()
