
import json

from jarvis import TOOLS, FUNCS
from core.tool_router import select_tools


print("=" * 60)
print("JARVIS BACKEND VALIDATION")
print("=" * 60)

print(f"Registered tools: {len(TOOLS)}")
print(f"Registered handlers: {len(FUNCS)}")

names = []

for tool in TOOLS:

    name = tool["function"]["name"]

    names.append(name)

    try:

        json.dumps(tool)

        assert callable(FUNCS.get(name))

        print(f"[PASS] {name}")

    except Exception as error:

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

        print(f"[FAILED] {error}")
