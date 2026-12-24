
import time
import threading

from core.memory.database import (
    memory_db,
    load_memory_settings,
    utc_now
)

from core.memory.memory_embeddings import (
    memory_embedding_store
)

from core.memory.memory_consolidator import (
    memory_consolidator
)

from core.memory.conversation_manager import (
    conversation_manager
)


class MemoryMaintenance:

    def __init__(
        self,
        database=None,
        store=None,
        consolidator=None,
        conversations=None,
        settings=None
    ):

        self.db = (
            database
            if database is not None
            else memory_db
        )

        self.store = (
            store
            if store is not None
            else memory_embedding_store
        )

        self.consolidator = (
            consolidator
            if consolidator is not None
            else memory_consolidator
        )

        self.conversations = (
            conversations
            if conversations is not None
            else conversation_manager
        )

        self.settings = (
            settings
            if settings is not None
            else load_memory_settings()
        )

        self.config = self.settings.get(
            "maintenance",
            {}
        )

        self.lock = threading.Lock()

        self.last_report = None

    # ==================================================
    # CLEANUP EXPIRED MEMORIES
    # ==================================================

    def cleanup_expired_memories(self):

        now = utc_now()

        with self.db.transaction(
            write=True
        ) as connection:

            deleted = connection.execute(
                """
                DELETE FROM memories

                WHERE expires_at IS NOT NULL

                  AND expires_at <= ?
                """,
                (now,)
            ).rowcount

        return {
            "success": True,
            "deleted_memories": deleted
        }

    # ==================================================
    # CLEANUP ORPHANED EMBEDDINGS
    # ==================================================

    def cleanup_orphan_embeddings(self):

        self.store.initialize()

        with self.db.transaction(
            write=True
        ) as connection:

            deleted = connection.execute(
                """
                DELETE FROM memory_embeddings

                WHERE NOT EXISTS (

                    SELECT 1

                    FROM memories

                    WHERE memories.id =
                        memory_embeddings.memory_id
                )
                """
            ).rowcount

        return {
            "success": True,
            "deleted_embeddings": deleted
        }

    # ==================================================
    # DATABASE STATISTICS
    # ==================================================

    def statistics(self):

        self.store.initialize()

        counts = {}

        tables = [

            "memories",
            "preferences",
            "sessions",
            "conversations",
            "memory_embeddings"
        ]

        for table in tables:

            row = self.db.fetch_one(
                f"""
                SELECT COUNT(*) AS total
                FROM {table}
                """
            )

            counts[table] = row["total"]

        return {
            "success": True,
            "tables": counts,
            "embeddings": self.store.statistics()
        }

    # ==================================================
    # RUN MAINTENANCE
    # ==================================================

    def run(self, dry_run=True):

        if not self.settings.get(
            "enabled",
            True
        ) or not self.config.get(
            "enabled",
            True
        ):

            return {
                "success": False,
                "error": "Memory maintenance disabled."
            }

        if not self.lock.acquire(
            blocking=False
        ):

            return {
                "success": False,
                "error": "Maintenance already running."
            }

        started = time.perf_counter()

        report = {
            "success": True,
            "dry_run": dry_run,
            "started_at": utc_now(),
            "operations": {},
            "errors": []
        }

        def execute(name, function):

            try:

                result = function()

                report["operations"][name] = result

                if not result.get("success", True):

                    report["errors"].append(
                        f"{name}: "
                        f"{result.get('error', 'Failed')}"
                    )

            except Exception as error:

                report["errors"].append(
                    f"{name}: {error}"
                )

        try:

            if self.config.get(
                "database_integrity_check",
                True
            ):

                execute(
                    "database_integrity",
                    self.db.integrity_check
                )

                if report["errors"]:

                    report["success"] = False

                    return report

            if dry_run:

                expired = self.db.fetch_one(
                    """
                    SELECT COUNT(*) AS total

                    FROM memories

                    WHERE expires_at IS NOT NULL

                      AND expires_at <= ?
                    """,
                    (utc_now(),)
                )

                report["operations"][
                    "expired_memories"
                ] = {
                    "would_delete": expired["total"]
                }

            else:

                if self.config.get(
                    "cleanup_expired_memories",
                    True
                ):

                    execute(
                        "expired_memories",
                        self.cleanup_expired_memories
                    )

                if (
                    self.config.get(
                        "cleanup_old_conversations",
                        True
                    )

                    and self.settings.get(
                        "store_conversations",
                        False
                    )
                ):

                    execute(
                        "conversation_retention",
                        self.conversations
                        .cleanup_old_conversations
                    )

                if self.config.get(
                    "cleanup_orphan_embeddings",
                    True
                ):

                    execute(
                        "orphan_embeddings",
                        self.cleanup_orphan_embeddings
                    )

                if self.config.get(
                    "synchronize_embeddings",
                    True
                ):

                    execute(
                        "embedding_sync",
                        self.store.synchronize
                    )

            if self.config.get(
                "detect_duplicates",
                True
            ):

                execute(
                    "consolidation",
                    lambda: self.consolidator.analyze(
                        synchronize=False
                    )
                )

            execute(
                "statistics",
                self.statistics
            )

            report["success"] = not bool(
                report["errors"]
            )

            return report

        finally:

            report["finished_at"] = utc_now()

            report["duration_seconds"] = round(
                time.perf_counter() - started,
                3
            )

            self.last_report = report

            self.lock.release()

    # ==================================================
    # LAST MAINTENANCE REPORT
    # ==================================================

    def get_last_report(self):

        return {
            "success": True,
            "report": self.last_report
        }


memory_maintenance = MemoryMaintenance()
