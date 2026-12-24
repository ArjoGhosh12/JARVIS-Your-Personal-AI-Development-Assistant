
import json
import hashlib
import threading

import numpy as np

from core.memory.database import (
    memory_db,
    load_memory_settings,
    utc_now
)

from core.developer.embedding_engine import (
    embedding_engine
)


# ==========================================================
# EMBEDDING TABLE
# ==========================================================

EMBEDDING_SCHEMA = """
CREATE TABLE IF NOT EXISTS memory_embeddings (

    memory_id TEXT PRIMARY KEY,

    embedding BLOB NOT NULL,

    dimension INTEGER NOT NULL,

    model_name TEXT NOT NULL,

    content_hash TEXT NOT NULL,

    updated_at TEXT NOT NULL,

    FOREIGN KEY (memory_id)
        REFERENCES memories(id)
        ON DELETE CASCADE
)
"""


# ==========================================================
# MEMORY EMBEDDING STORE
# ==========================================================

class MemoryEmbeddingStore:

    def __init__(
        self,
        database=None,
        engine=None,
        settings=None
    ):

        self.db = (
            database
            if database is not None
            else memory_db
        )

        self.engine = (
            engine
            if engine is not None
            else embedding_engine
        )

        self.settings = (
            settings
            if settings is not None
            else load_memory_settings()
        )

        config = self.settings.get(
            "semantic_retrieval",
            {}
        )

        self.model_name = self.engine.model_name

        configured_model = config.get(
            "embedding_model",
            self.model_name
        )

        if configured_model != self.model_name:

            raise ValueError(
                "Memory embedding model must match "
                "the shared embedding engine."
            )

        self.batch_size = max(
            1,
            min(
                int(config.get("batch_size", 16)),
                64
            )
        )

        self.max_candidates = max(
            1,
            int(
                config.get(
                    "max_candidate_memories",
                    5000
                )
            )
        )

        self.lock = threading.RLock()

        self.initialized = False

    # ======================================================
    # INITIALIZE EMBEDDING STORAGE
    # ======================================================

    def initialize(self):

        with self.lock:

            if self.initialized:
                return

            self.db.initialize()

            self.db.execute(
                EMBEDDING_SCHEMA
            )

            self.initialized = True

    # ======================================================
    # BUILD EMBEDDING DOCUMENT
    # ======================================================

    @staticmethod
    def build_document(memory):

        tags = memory.get(
            "tags",
            "[]"
        )

        if isinstance(tags, str):

            try:
                tags = json.loads(tags)

            except ValueError:
                tags = []

        return (
            f"{memory['content']}\n"
            f"Project: {memory.get('project', '')}\n"
            f"Type: {memory['memory_type']}\n"
            f"Tags: {', '.join(map(str, tags))}"
        )

    # ======================================================
    # DOCUMENT FINGERPRINT
    # ======================================================

    def fingerprint(self, memory):

        document = self.build_document(
            memory
        )

        return hashlib.sha256(
            document.encode("utf-8")
        ).hexdigest()

    # ======================================================
    # SERIALIZE VECTOR
    # ======================================================

    @staticmethod
    def serialize(vector):

        vector = np.asarray(
            vector,
            dtype="<f4"
        )

        if (
            vector.ndim != 1
            or not np.isfinite(vector).all()
        ):

            raise ValueError(
                "Invalid embedding vector."
            )

        return vector.tobytes()

    # ======================================================
    # DESERIALIZE VECTOR
    # ======================================================

    @staticmethod
    def deserialize(blob, dimension):

        vector = np.frombuffer(
            blob,
            dtype="<f4"
        )

        if len(vector) != dimension:

            raise ValueError(
                "Embedding dimension mismatch."
            )

        if not np.isfinite(vector).all():

            raise ValueError(
                "Invalid stored embedding."
            )

        return vector.copy()

    # ======================================================
    # SYNCHRONIZE MEMORY EMBEDDINGS
    # ======================================================

    def synchronize(self):

        if not self.settings.get(
            "enabled",
            True
        ) or not self.settings.get(
            "semantic_retrieval",
            {}
        ).get("enabled", True):

            return {
                "success": False,
                "error": "Semantic memory disabled."
            }

        with self.lock:

            self.initialize()

            memories = self.db.fetch_all(
                """
                SELECT
                    m.*,
                    e.content_hash AS embedding_hash,
                    e.model_name AS embedding_model,
                    e.dimension AS embedding_dimension

                FROM memories m

                LEFT JOIN memory_embeddings e
                  ON e.memory_id = m.id

                WHERE m.expires_at IS NULL
                   OR m.expires_at > ?

                ORDER BY m.importance DESC,
                         m.updated_at DESC,
                         m.id

                LIMIT ?
                """,
                (
                    utc_now(),
                    self.max_candidates + 1
                )
            )

            truncated = (
                len(memories) > self.max_candidates
            )

            memories = memories[
                :self.max_candidates
            ]

            if not memories:

                return {
                    "success": True,
                    "total_memories": 0,
                    "generated": 0,
                    "reused": 0,
                    "truncated": False
                }

            dimension = self.engine.dimension()

            pending = []

            reused = 0

            for memory in memories:

                fingerprint = self.fingerprint(
                    memory
                )

                if (
                    memory["embedding_hash"]
                    == fingerprint

                    and memory["embedding_model"]
                    == self.model_name

                    and memory["embedding_dimension"]
                    == dimension
                ):

                    reused += 1

                    continue

                pending.append(
                    (memory, fingerprint)
                )

            generated = 0

            skipped_changed = 0

            # Generate embeddings outside the SQL
            # write transaction.

            for start in range(
                0,
                len(pending),
                self.batch_size
            ):

                batch = pending[
                    start:start + self.batch_size
                ]

                documents = [

                    self.build_document(memory)

                    for memory, _ in batch
                ]

                vectors = self.engine.encode(
                    documents
                )

                if vectors.shape != (
                    len(batch),
                    dimension
                ):

                    raise ValueError(
                        "Unexpected embedding shape."
                    )

                with self.db.transaction(
                    write=True
                ) as connection:

                    for (
                        memory,
                        fingerprint
                    ), vector in zip(
                        batch,
                        vectors
                    ):

                        # Ensure the memory was not
                        # changed during embedding.

                        current = connection.execute(
                            """
                            SELECT *
                            FROM memories

                            WHERE id = ?

                              AND (
                                  expires_at IS NULL
                                  OR expires_at > ?
                              )
                            """,
                            (
                                memory["id"],
                                utc_now()
                            )
                        ).fetchone()

                        if (
                            current is None
                            or self.fingerprint(
                                dict(current)
                            ) != fingerprint
                        ):

                            skipped_changed += 1

                            continue

                        connection.execute(
                            """
                            INSERT INTO memory_embeddings (
                                memory_id,
                                embedding,
                                dimension,
                                model_name,
                                content_hash,
                                updated_at
                            )

                            VALUES (?, ?, ?, ?, ?, ?)

                            ON CONFLICT(memory_id)

                            DO UPDATE SET

                                embedding =
                                    excluded.embedding,

                                dimension =
                                    excluded.dimension,

                                model_name =
                                    excluded.model_name,

                                content_hash =
                                    excluded.content_hash,

                                updated_at =
                                    excluded.updated_at
                            """,
                            (
                                memory["id"],
                                self.serialize(vector),
                                dimension,
                                self.model_name,
                                fingerprint,
                                utc_now()
                            )
                        )

                        generated += 1

                print(
                    f"[MEMORY EMBEDDINGS] "
                    f"Generated {generated}/"
                    f"{len(pending)}",
                    flush=True
                )

            return {
                "success": True,
                "total_memories": len(memories),
                "generated": generated,
                "reused": reused,
                "skipped_changed": skipped_changed,
                "truncated": truncated
            }

    # ======================================================
    # RETRIEVE EMBEDDING CANDIDATES
    # ======================================================

    def get_candidates(
        self,
        project=None,
        memory_type=None
    ):

        self.initialize()

        conditions = [

            "e.model_name = ?",

            """
            (
                m.expires_at IS NULL
                OR m.expires_at > ?
            )
            """
        ]

        parameters = [
            self.model_name,
            utc_now()
        ]

        if project is not None:

            conditions.append(
                "m.project = ?"
            )

            parameters.append(
                str(project).strip().casefold()
            )

        if memory_type:

            conditions.append(
                "m.memory_type = ?"
            )

            parameters.append(memory_type)

        where = " AND ".join(
            conditions
        )

        parameters.append(
            self.max_candidates
        )

        rows = self.db.fetch_all(
            f"""
            SELECT
                m.*,
                e.embedding,
                e.dimension,
                e.content_hash AS embedding_hash

            FROM memories m

            JOIN memory_embeddings e
              ON e.memory_id = m.id

            WHERE {where}

            ORDER BY m.importance DESC,
                     m.updated_at DESC,
                     m.id

            LIMIT ?
            """,
            tuple(parameters)
        )

        candidates = []

        for row in rows:

            # Exclude stale embeddings.

            if (
                self.fingerprint(row)
                != row["embedding_hash"]
            ):

                continue

            try:

                row["vector"] = self.deserialize(
                    row.pop("embedding"),
                    row["dimension"]
                )

            except ValueError:

                continue

            candidates.append(row)

        return candidates

    # ======================================================
    # EMBEDDING STATISTICS
    # ======================================================

    def statistics(self):

        self.initialize()

        result = self.db.fetch_one(
            """
            SELECT
                COUNT(*) AS total_embeddings,
                COALESCE(
                    SUM(LENGTH(embedding)),
                    0
                ) AS embedding_bytes

            FROM memory_embeddings
            """
        )

        return {
            "success": True,
            "model": self.model_name,
            "total_embeddings": result[
                "total_embeddings"
            ],
            "embedding_size_kb": round(
                result["embedding_bytes"] / 1024,
                2
            )
        }


memory_embedding_store = MemoryEmbeddingStore()
