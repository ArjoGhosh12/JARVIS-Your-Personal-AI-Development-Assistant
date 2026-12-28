
from core import identity as brand
import re

from core.memory.database import (
    load_memory_settings
)

from core.memory.memory_manager import (
    memory_manager
)

from core.memory.memory_retriever import (
    memory_retriever
)

from core.memory.memory_maintenance import (
    memory_maintenance
)

from core.memory.memory_scheduler import (
    memory_scheduler
)

from core.memory.preference_manager import (
    preference_manager
)


# ==========================================================
# LOCAL MEMORY COMMAND PROCESSOR
# ==========================================================

class MemoryCommands:

    SENSITIVE_PATTERN = re.compile(
        r"\b("
        r"password|"
        r"api[\s_-]*key|"
        r"access[\s_-]*token|"
        r"private[\s_-]*key|"
        r"secret[\s_-]*key|"
        r"recovery[\s_-]*phrase|"
        r"credit[\s_-]*card"
        r")\b",
        re.IGNORECASE
    )

    def __init__(self):

        self.settings = load_memory_settings()

        self.config = self.settings.get(
            "integration",
            {}
        )

    # ======================================================
    # NORMALIZATION
    # ======================================================

    @staticmethod
    def normalize(text):

        text = str(text).strip()

        text = re.sub(
            brand.PREFIX,
            "",
            text,
            flags=re.IGNORECASE
        )

        return text.strip()

    # ======================================================
    # STORE MEMORY
    # ======================================================

    def remember(self, content):

        content = content.strip()

        if not content:

            return "What would you like me to remember, sir?"

        if self.SENSITIVE_PATTERN.search(content):

            return (
                "Sir, I recommend storing credentials "
                "in a secure password manager instead."
            )

        result = memory_manager.remember(
            content=content,
            importance=0.8
        )

        if not result.get("success"):

            return (
                "I could not save that memory, sir. "
                "Please check the memory database."
            )

        return (
            f"I have saved that information, sir. "
            f"{content}"
        )

    # ======================================================
    # RECALL MEMORY
    # ======================================================

    def recall(self, query):

        result = memory_retriever.retrieve(
            query=query
        )

        if not result.get("success"):

            return (
                "Memory retrieval is currently "
                "unavailable, sir."
            )

        preferences = result.get(
            "preferences",
            []
        )

        memories = result.get(
            "memories",
            []
        )

        if not preferences and not memories:

            return (
                "I could not find a relevant "
                "stored memory, sir."
            )

        parts = []

        for preference in preferences[:3]:

            key = preference["key"].replace(
                "_",
                " "
            )

            value = preference["value"]

            parts.append(
                f"Your {key} is {value}."
            )

        for memory in memories[:3]:

            parts.append(
                memory["content"]
            )

        parts = list(
            dict.fromkeys(parts)
        )

        return (
            "From my stored memories, sir. "
            + " ".join(parts)
        )

    # ======================================================
    # MEMORY STATISTICS
    # ======================================================

    @staticmethod
    def statistics():

        result = memory_maintenance.statistics()

        if not result.get("success"):

            return (
                "I could not retrieve memory "
                "statistics, sir."
            )

        tables = result["tables"]

        return (
            f"Sir, my database contains "
            f"{tables.get('memories', 0)} memories, "
            f"{tables.get('preferences', 0)} preferences, "
            f"{tables.get('sessions', 0)} sessions, "
            f"and {tables.get('conversations', 0)} "
            f"conversation records. "
            f"There are "
            f"{tables.get('memory_embeddings', 0)} "
            f"semantic memory embeddings."
        )

    # ======================================================
    # MEMORY HEALTH
    # ======================================================

    @staticmethod
    def health():

        result = memory_maintenance.run(
            dry_run=True
        )

        if not result.get("success"):

            return (
                "My memory maintenance check "
                "reported an issue, sir."
            )

        operations = result.get(
            "operations",
            {}
        )

        consolidation = operations.get(
            "consolidation",
            {}
        )

        expired = operations.get(
            "expired_memories",
            {}
        )

        return (
            "Memory maintenance preview completed, sir. "
            f"I found "
            f"{consolidation.get('duplicate_count', 0)} "
            f"potential duplicate pairs, "
            f"{consolidation.get('contradiction_count', 0)} "
            f"potential contradictions, and "
            f"{expired.get('would_delete', 0)} "
            f"expired memories. "
            "No memories were deleted."
        )

    # ======================================================
    # PREFERENCES
    # ======================================================

    @staticmethod
    def list_preferences():

        result = preference_manager.list_preferences()

        if not result.get("success"):

            return (
                "I could not retrieve your "
                "preferences, sir."
            )

        preferences = result.get(
            "preferences",
            []
        )

        if not preferences:

            return (
                "You have no stored preferences yet, sir."
            )

        parts = []

        for preference in preferences[:10]:

            key = preference["key"].replace(
                "_",
                " "
            )

            parts.append(
                f"{key}: {preference['value']}"
            )

        return (
            "Your stored preferences are: "
            + ". ".join(parts)
        )

    # ======================================================
    # MAIN COMMAND ROUTER
    # ======================================================

    def handle(self, text):

        if not self.settings.get(
            "enabled",
            True
        ):

            return None

        if not self.config.get(
            "enabled",
            True
        ):

            return None

        if not self.config.get(
            "local_memory_commands",
            True
        ):

            return None

        text = self.normalize(text)

        normalized = text.casefold().rstrip("?.!")

        # Explicit memory storage.

        match = re.fullmatch(
            r"(?:please\s+)?remember"
            r"(?:\s+that)?\s+(.+)",
            text,
            flags=re.IGNORECASE | re.DOTALL
        )

        if match:

            return self.remember(
                match.group(1)
            )

        # Explicit memory retrieval.

        match = re.fullmatch(
            r"(?:recall|"
            r"what do you remember about|"
            r"what do you know about)"
            r"\s+(.+)",
            text,
            flags=re.IGNORECASE
        )

        if match:

            return self.recall(
                match.group(1)
            )

        # Preference questions.

        preference_patterns = [

            r"which (?:ide|editor|browser) "
            r"do i (?:normally )?(?:use|prefer)",

            r"what is my preferred "
            r"(?:editor|browser|ide)",

            r"what is my "
            r"(?:primary|main) project",

            r"what operating system do i use"
        ]

        if any(
            re.fullmatch(pattern, normalized)
            for pattern in preference_patterns
        ):

            return self.recall(text)

        # Memory statistics.

        if normalized in {

            "memory statistics",
            "show memory statistics",
            "how many memories do you have",
            "show your memory statistics"

        }:

            return self.statistics()

        # Memory maintenance preview.

        if normalized in {

            "check your memory health",
            "check memory health",
            "analyze your memory",
            "preview memory maintenance",
            "check memory duplicates"

        }:

            return self.health()

        # Structured preferences.

        if normalized in {

            "show my preferences",
            "list my preferences",
            "what are my preferences"

        }:

            return self.list_preferences()

        # Scheduler status.

        if normalized in {

            "memory scheduler status",
            "check memory scheduler"

        }:

            result = memory_scheduler.status()

            if result["running"]:

                return (
                    "The memory scheduler is active, sir. "
                    f"It runs every "
                    f"{result['interval_minutes']:g} minutes."
                )

            return (
                "The memory scheduler is not "
                "currently running, sir."
            )

        # Deletion and maintenance mutations are
        # intentionally not executed locally here.
        # They must use the approval pipeline.

        return None


memory_commands = MemoryCommands()


def handle_memory_command(text):

    return memory_commands.handle(text)
