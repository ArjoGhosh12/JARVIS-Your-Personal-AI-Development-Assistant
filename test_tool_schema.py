
import json

from jarvis import TOOLS, FUNCS

from core.tool_router import select_tools

from core.developer.discovery import (
    discover_project_summary
)


print("=" * 60)
print("JARVIS TOOL SERIALIZATION TEST")
print("=" * 60)

errors = 0

for index, tool in enumerate(TOOLS):

    try:

        json.dumps(tool)

        name = tool["function"]["name"]

        print(f"[PASS] {name}")

    except Exception as error:

        errors += 1

        print(f"[FAIL] Tool index: {index}")
        print(f"Definition: {tool!r}")
        print(f"Error: {error}")


print("\n[TEST] Selected tool definitions")

try:

    selected = select_tools(
        "All my development project",
        TOOLS
    )

    json.dumps(selected)

    print("[PASS] Selected tools are JSON serializable")

except Exception as error:

    errors += 1
    print(f"[FAIL] {error}")


print("\n[TEST] Project discovery result")

try:

    result = discover_project_summary()

    json.dumps(result)

    print("[PASS] Discovery result is JSON serializable")

except Exception as error:

    errors += 1
    print(f"[FAIL] {error}")


print("\n" + "=" * 60)
print(f"Registered tools: {len(TOOLS)}")
print(f"Registered handlers: {len(FUNCS)}")
print(f"Errors detected: {errors}")
print("=" * 60)
