
import json

from jarvis import TOOLS, FUNCS
from core.developer.discovery import discover_project_summary
from core.tool_router import select_tools


print("=" * 60)
print("JARVIS BACKEND VALIDATION")
print("=" * 60)

print(f"Registered tools: {len(TOOLS)}")
print(f"Registered handlers: {len(FUNCS)}")

names = []
failures = []

for tool in TOOLS:

    name = tool["function"]["name"]

    names.append(name)

    try:

        json.dumps(tool)

        if not callable(FUNCS.get(name)):
            raise ValueError("Missing or non-callable handler")

        print(f"[PASS] {name}")

    except Exception as error:

        failures.append(name)
        print(f"[FAIL] {name}: {error}")


duplicates = {
    name for name in names
    if names.count(name) > 1
}

print("\nDuplicate tools:", duplicates)


commands = [
    "Search the internet for Python",
    "Tell me the latest AI news",
    "What is the temperature in London",
    "Inspect the architecture of JARVIS",
    "Give me all my development projects",
    "Open calculator"
]

for command in commands:

    print(f"\nCommand: {command}")

    try:

        selected = select_tools(command, TOOLS)

        json.dumps(selected)

        print([
            tool["function"]["name"]
            for tool in selected
        ])

    except Exception as error:

        failures.append(command)
        print(f"[FAILED] {error}")

json.dumps(discover_project_summary())

if failures or duplicates:
    raise AssertionError(f"Validation failures: {failures}, duplicates: {duplicates}")
