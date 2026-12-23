
from jarvis import TOOLS
from core.tool_router import select_tools


TESTS = [
    (
        "Check the Git status of Jarvis",
        "project_git_status"
    ),
    (
        "Show the latest Git commits of FloodWatch",
        "project_git_history"
    ),
    (
        "Search the internet for Python",
        "search_internet"
    ),
    (
        "Tell me the latest news about India",
        "search_news"
    ),
    (
        "What is the temperature in London?",
        "get_weather"
    ),
    (
        "What is the current time in Tokyo?",
        "get_city_time"
    ),
    (
        "Inspect the project structure of Jarvis",
        "inspect_project_structure"
    ),
    (
        "Find Python classes in VisionDrive",
        "list_python_symbols"
    ),
    (
        "Open Chrome",
        "open_app"
    ),
    (
        "Give me all my development projects",
        "discover_development_projects"
    )
]


passed = 0

for command, expected_tool in TESTS:

    print("\n" + "=" * 60)
    print(f"COMMAND: {command}")

    try:

        tools = select_tools(command, TOOLS)

        names = [
            tool["function"]["name"]
            for tool in tools
        ]

        print(f"TOOLS: {names}")
        print(f"EXPECTED: {expected_tool}")

        if expected_tool in names:

            print("[PASS]")
            passed += 1

        else:

            print("[FAIL] Expected tool missing")

    except Exception as error:

        print(f"[FAIL] {error}")


print("\n" + "=" * 60)
print(f"RESULT: {passed}/{len(TESTS)} tests passed")
print("=" * 60)
