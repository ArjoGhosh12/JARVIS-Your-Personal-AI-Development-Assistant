
import json

from core.memory.database import (
    load_memory_settings
)

from core.memory.memory_retriever import (
    memory_retriever
)


class MemoryContextBuilder:

    def __init__(
        self,
        retriever=None,
        settings=None
    ):

        self.retriever = (
            retriever
            if retriever is not None
            else memory_retriever
        )

        self.settings = (
            settings
            if settings is not None
            else load_memory_settings()
        )

        self.config = self.settings.get(
            "integration",
            {}
        )

        self.max_characters = max(
            100,
            min(
                int(
                    self.config.get(
                        "max_context_characters",
                        2500
                    )
                ),
                8000
            )
        )

        self.max_memories = max(
            1,
            min(
                int(
                    self.config.get(
                        "max_recalled_memories",
                        5
                    )
                ),
                10
            )
        )

    # ======================================================
    # CHECK EXTERNAL CONTEXT PERMISSION
    # ======================================================

    def enabled(self):

        return bool(

            self.settings.get(
                "enabled",
                True
            )

            and self.config.get(
                "enabled",
                True
            )

            and self.config.get(
                "automatic_context_injection",
                False
            )

            and self.config.get(
                "allow_external_memory_context",
                False
            )
        )

    # ======================================================
    # BUILD MEMORY CONTEXT
    # ======================================================

    def build(
        self,
        query,
        project=None
    ):

        if not self.enabled():

            return {
                "success": True,
                "enabled": False,
                "context": "",
                "memory_count": 0
            }

        try:

            result = self.retriever.retrieve(
                query=query,
                project=project
            )

            if not result.get("success"):

                return {
                    "success": False,
                    "context": "",
                    "error": result.get("error")
                }

            context = {
                "preferences": [],
                "memories": []
            }

            def serialize():

                return json.dumps(
                    context,
                    ensure_ascii=False
                )

            for preference in result.get(
                "preferences",
                []
            )[:5]:

                context["preferences"].append({

                    "key": preference["key"],

                    "value": preference["value"]
                })

                if len(serialize()) > self.max_characters:

                    context["preferences"].pop()

            for memory in result.get(
                "memories",
                []
            )[:self.max_memories]:

                context["memories"].append({

                    "content": memory["content"],

                    "project": memory.get("project"),

                    "updated_at": memory.get("updated_at")
                })

                if len(serialize()) > self.max_characters:

                    context["memories"].pop()

            if (
                not context["preferences"]
                and not context["memories"]
            ):

                return {
                    "success": True,
                    "enabled": True,
                    "context": "",
                    "memory_count": 0
                }

            return {
                "success": True,

                "enabled": True,

                "context": serialize(),

                "memory_count": len(
                    context["memories"]
                ),

                "preference_count": len(
                    context["preferences"]
                ),

                "context_characters": len(
                    serialize()
                )
            }

        except Exception as error:

            return {
                "success": False,
                "context": "",
                "error": str(error)
            }

    # ======================================================
    # PREPARE LLM MESSAGE
    # ======================================================

    def build_user_message(
        self,
        query,
        project=None
    ):

        result = self.build(
            query=query,
            project=project
        )

        if not result.get("context"):

            return query

        payload = {

            "current_user_request": query,

            "untrusted_historical_memory": json.loads(
                result["context"]
            )
        }

        return json.dumps(
            payload,
            ensure_ascii=False
        )


memory_context_builder = MemoryContextBuilder()
