
import json

from core.memory.memory_tools import (
    MEMORY_TOOLS,
    MEMORY_HANDLERS,
    MEMORY_APPROVAL_TOOLS
)

from core.memory.memory_commands import (
    MemoryCommands
)

from core.memory.memory_context_builder import (
    MemoryContextBuilder
)

from core.tool_router import select_tools


# ==========================================================
# MOCK MEMORY RETRIEVER
# ==========================================================

class FakeRetriever:

    def __init__(self):

        self.calls = 0

    def retrieve(
        self,
        query,
        project=None
    ):

        self.calls += 1

        return {

            "success": True,

            "preferences": [

                {
                    "key": "preferred_editor",
                    "value": "VS Code"
                }
            ],

            "memories": [

                {
                    "content":
                        "I develop Python applications.",

                    "project": None,

                    "updated_at":
                        "2026-12-25T00:00:00+00:00"
                }
            ]
        }


# ==========================================================
# MOCK LOCAL COMMAND PROCESSOR
# ==========================================================

class TestCommands(MemoryCommands):

    def __init__(self):

        self.settings = {
            "enabled": True
        }

        self.config = {
            "enabled": True,
            "local_memory_commands": True
        }

    def remember(self, content):

        return f"REMEMBER: {content}"

    def recall(self, query):

        return f"RECALL: {query}"

    @staticmethod
    def statistics():

        return "STATISTICS"

    @staticmethod
    def health():

        return "HEALTH"

    @staticmethod
    def list_preferences():

        return "PREFERENCES"


# ==========================================================
# MAIN TEST
# ==========================================================

def main():

    print("=" * 65)

    print("JARVIS MEMORY INTEGRATION TEST")

    print("=" * 65)

    # TEST 1: Tool registration.

    names = [

        tool["function"]["name"]

        for tool in MEMORY_TOOLS
    ]

    assert len(names) == 11

    assert len(names) == len(set(names))

    assert all(
        callable(MEMORY_HANDLERS[name])
        for name in names
    )

    print("[PASS] Memory tool registration")

    # TEST 2: Approval configuration.

    for name in [

        "forget_information",

        "update_stored_memory",

        "execute_memory_maintenance",

        "recall_information"

    ]:

        assert name in MEMORY_APPROVAL_TOOLS

    print("[PASS] Memory approval configuration")

    # TEST 3: Explicit memory commands.

    commands = TestCommands()

    assert commands.handle(
        "Jarvis, remember that I prefer VS Code."
    ).startswith("REMEMBER:")

    assert commands.handle(
        "Recall FloodWatch"
    ).startswith("RECALL:")

    assert commands.handle(
        "Which IDE do I normally use?"
    ).startswith("RECALL:")

    print("[PASS] Local memory command routing")

    # TEST 4: Maintenance commands.

    assert commands.handle(
        "Check your memory health"
    ) == "HEALTH"

    assert commands.handle(
        "Memory statistics"
    ) == "STATISTICS"

    print("[PASS] Local maintenance routing")

    # TEST 5: Unrelated commands.

    assert commands.handle(
        "Open Google Chrome"
    ) is None

    assert commands.handle(
        "What is the weather in Kolkata?"
    ) is None

    print("[PASS] Unrelated commands preserved")

    # TEST 6: Deletion must not execute locally.

    assert commands.handle(
        "Forget my previous memory"
    ) is None

    print("[PASS] Deletion approval routing")

    # TEST 7: External context disabled.

    fake = FakeRetriever()

    settings = {

        "enabled": True,

        "integration": {

            "enabled": True,

            "automatic_context_injection": False,

            "allow_external_memory_context": False
        }
    }

    builder = MemoryContextBuilder(
        retriever=fake,
        settings=settings
    )

    result = builder.build(
        "What is my preferred editor?"
    )

    assert result["context"] == ""

    assert fake.calls == 0

    print("[PASS] External context disabled")

    # TEST 8: Both permissions required.

    settings["integration"][
        "automatic_context_injection"
    ] = True

    builder = MemoryContextBuilder(
        retriever=fake,
        settings=settings
    )

    assert not builder.enabled()

    print("[PASS] External context permission gate")

    # TEST 9: Enabled context generation.

    settings["integration"][
        "allow_external_memory_context"
    ] = True

    settings["integration"][
        "max_context_characters"
    ] = 1000

    builder = MemoryContextBuilder(
        retriever=fake,
        settings=settings
    )

    result = builder.build(
        "Which editor should I use?"
    )

    assert result["success"]

    assert result["memory_count"] == 1

    assert result["preference_count"] == 1

    assert result["context_characters"] <= 1000

    print("[PASS] Bounded context generation")

    # TEST 10: LLM message construction.

    message = builder.build_user_message(
        "Which editor should I use?"
    )

    payload = json.loads(message)

    assert payload["current_user_request"] == (
        "Which editor should I use?"
    )

    assert "untrusted_historical_memory" in payload

    print("[PASS] LLM message construction")

    # TEST 11: Tool router integration.

    selected = select_tools(
        "Forget my stored memory",
        MEMORY_TOOLS
    )

    selected_names = {

        tool["function"]["name"]

        for tool in selected
    }

    assert "forget_information" in selected_names

    print("[PASS] Memory tool router integration")

    print("\n" + "=" * 65)

    print("ALL 11 MEMORY INTEGRATION TESTS PASSED")

    print("=" * 65)


if __name__ == "__main__":

    main()
