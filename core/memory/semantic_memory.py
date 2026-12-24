
import math

import numpy as np

from datetime import datetime, timezone

from core.memory.database import (
    load_memory_settings,
    utc_now
)

from core.memory.memory_manager import (
    MemoryManager
)

from core.memory.memory_embeddings import (
    memory_embedding_store
)


# ==========================================================
# SEMANTIC MEMORY ENGINE
# ==========================================================

class SemanticMemory:

    def __init__(
        self,
        store=None,
        settings=None
    ):

        self.store = (
            store
            if store is not None
            else memory_embedding_store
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

        self.minimum_similarity = float(
            config.get(
                "minimum_similarity",
                0.30
            )
        )

        self.top_k = int(
            config.get("top_k", 5)
        )

        self.half_life = max(
            1.0,
            float(
                config.get(
                    "recency_half_life_days",
                    30
                )
            )
        )

        self.max_query_characters = int(
            config.get(
                "max_query_characters",
                1000
            )
        )

        weights = [

            float(
                config.get(
                    "semantic_weight",
                    0.65
                )
            ),

            float(
                config.get(
                    "importance_weight",
                    0.20
                )
            ),

            float(
                config.get(
                    "recency_weight",
                    0.10
                )
            ),

            float(
                config.get(
                    "access_weight",
                    0.05
                )
            )
        ]

        if (
            any(
                not math.isfinite(w) or w < 0
                for w in weights
            )
            or sum(weights) <= 0
        ):

            raise ValueError(
                "Invalid memory ranking weights."
            )

        total = sum(weights)

        self.weights = [
            weight / total
            for weight in weights
        ]

    # ======================================================
    # RECENCY SCORE
    # ======================================================

    def recency_score(self, timestamp):

        try:

            updated = datetime.fromisoformat(
                timestamp
            )

            age_days = max(
                0.0,
                (
                    datetime.now(timezone.utc)
                    - updated
                ).total_seconds() / 86400
            )

            return math.pow(
                2,
                -age_days / self.half_life
            )

        except (
            TypeError,
            ValueError
        ):

            return 0.0

    # ======================================================
    # ACCESS FREQUENCY SCORE
    # ======================================================

    @staticmethod
    def access_score(access_count):

        count = max(
            0,
            int(access_count)
        )

        return min(
            1.0,
            math.log1p(count)
            / math.log1p(20)
        )

    # ======================================================
    # CALCULATE COSINE SIMILARITIES
    # ======================================================

    @staticmethod
    def calculate_similarities(
        query_vector,
        matrix
    ):

        query_vector = np.asarray(
            query_vector,
            dtype=np.float32
        )

        matrix = np.asarray(
            matrix,
            dtype=np.float32
        )

        query_norm = np.linalg.norm(
            query_vector
        )

        row_norms = np.linalg.norm(
            matrix,
            axis=1
        )

        denominators = (
            row_norms * query_norm
        )

        scores = np.divide(
            matrix @ query_vector,
            denominators,
            out=np.zeros(
                len(matrix),
                dtype=np.float32
            ),
            where=denominators > 0
        )

        return np.clip(
            scores,
            -1.0,
            1.0
        )

    # ======================================================
    # SEMANTIC SEARCH
    # ======================================================

    def search(
        self,
        query,
        project=None,
        memory_type=None,
        top_k=None,
        synchronize=True,
        track_access=False
    ):

        try:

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

            query = str(query).strip()

            if (
                not query
                or len(query) > self.max_query_characters
            ):

                return {
                    "success": False,
                    "error": "Invalid memory query."
                }

            top_k = max(
                1,
                min(
                    int(
                        top_k
                        if top_k is not None
                        else self.top_k
                    ),
                    20
                )
            )

            synchronization = None

            if synchronize:

                synchronization = (
                    self.store.synchronize()
                )

                if not synchronization["success"]:

                    return synchronization

            candidates = self.store.get_candidates(
                project=project,
                memory_type=memory_type
            )

            if not candidates:

                return {
                    "success": True,
                    "query": query,
                    "total_results": 0,
                    "memories": [],
                    "synchronization": synchronization
                }

            query_vector = (
                self.store.engine.encode_query(
                    query
                )
            )

            candidates = [

                candidate

                for candidate in candidates

                if candidate["vector"].shape
                == query_vector.shape
            ]

            if not candidates:

                return {
                    "success": True,
                    "query": query,
                    "total_results": 0,
                    "memories": [],
                    "synchronization": synchronization
                }

            matrix = np.stack([

                candidate["vector"]

                for candidate in candidates
            ])

            similarities = (
                self.calculate_similarities(
                    query_vector,
                    matrix
                )
            )

            ranked = []

            for memory, similarity in zip(
                candidates,
                similarities
            ):

                similarity = float(
                    similarity
                )

                if (
                    similarity
                    < self.minimum_similarity
                ):

                    continue

                semantic = max(
                    0.0,
                    similarity
                )

                importance = float(
                    memory["importance"]
                )

                recency = self.recency_score(
                    memory["updated_at"]
                )

                access = self.access_score(
                    memory["access_count"]
                )

                relevance = sum(

                    weight * value

                    for weight, value in zip(
                        self.weights,
                        [
                            semantic,
                            importance,
                            recency,
                            access
                        ]
                    )
                )

                record = {

                    key: value

                    for key, value in memory.items()

                    if key not in {
                        "vector",
                        "embedding_hash",
                        "dimension"
                    }
                }

                record = (
                    MemoryManager.decode_record(
                        record
                    )
                )

                record.update({

                    "semantic_score": round(
                        semantic,
                        4
                    ),

                    "importance_score": round(
                        importance,
                        4
                    ),

                    "recency_score": round(
                        recency,
                        4
                    ),

                    "access_score": round(
                        access,
                        4
                    ),

                    "relevance_score": round(
                        relevance,
                        4
                    )
                })

                ranked.append(record)

            ranked.sort(
                key=lambda memory: (
                    memory["relevance_score"],
                    memory["semantic_score"],
                    memory["updated_at"]
                ),
                reverse=True
            )

            results = ranked[:top_k]

            if track_access and results:

                with self.store.db.transaction(
                    write=True
                ) as connection:

                    for memory in results:

                        connection.execute(
                            """
                            UPDATE memories

                            SET access_count =
                                access_count + 1,

                                last_accessed_at = ?

                            WHERE id = ?

                              AND (
                                  expires_at IS NULL
                                  OR expires_at > ?
                              )
                            """,
                            (
                                utc_now(),
                                memory["id"],
                                utc_now()
                            )
                        )

            return {
                "success": True,
                "query": query,
                "candidate_count": len(candidates),
                "total_results": len(results),
                "memories": results,
                "synchronization": synchronization
            }

        except Exception as error:

            return {
                "success": False,
                "error": str(error)
            }


semantic_memory = SemanticMemory()

import math

import numpy as np

from datetime import datetime, timezone

from core.memory.database import (
    load_memory_settings,
    utc_now
)

from core.memory.memory_manager import (
    MemoryManager
)

from core.memory.memory_embeddings import (
    memory_embedding_store
)


# ==========================================================
# SEMANTIC MEMORY ENGINE
# ==========================================================

class SemanticMemory:

    def __init__(
        self,
        store=None,
        settings=None
    ):

        self.store = (
            store
            if store is not None
            else memory_embedding_store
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

        self.minimum_similarity = float(
            config.get(
                "minimum_similarity",
                0.30
            )
        )

        self.top_k = int(
            config.get("top_k", 5)
        )

        self.half_life = max(
            1.0,
            float(
                config.get(
                    "recency_half_life_days",
                    30
                )
            )
        )

        self.max_query_characters = int(
            config.get(
                "max_query_characters",
                1000
            )
        )

        weights = [

            float(
                config.get(
                    "semantic_weight",
                    0.65
                )
            ),

            float(
                config.get(
                    "importance_weight",
                    0.20
                )
            ),

            float(
                config.get(
                    "recency_weight",
                    0.10
                )
            ),

            float(
                config.get(
                    "access_weight",
                    0.05
                )
            )
        ]

        if (
            any(
                not math.isfinite(w) or w < 0
                for w in weights
            )
            or sum(weights) <= 0
        ):

            raise ValueError(
                "Invalid memory ranking weights."
            )

        total = sum(weights)

        self.weights = [
            weight / total
            for weight in weights
        ]

    # ======================================================
    # RECENCY SCORE
    # ======================================================

    def recency_score(self, timestamp):

        try:

            updated = datetime.fromisoformat(
                timestamp
            )

            age_days = max(
                0.0,
                (
                    datetime.now(timezone.utc)
                    - updated
                ).total_seconds() / 86400
            )

            return math.pow(
                2,
                -age_days / self.half_life
            )

        except (
            TypeError,
            ValueError
        ):

            return 0.0

    # ======================================================
    # ACCESS FREQUENCY SCORE
    # ======================================================

    @staticmethod
    def access_score(access_count):

        count = max(
            0,
            int(access_count)
        )

        return min(
            1.0,
            math.log1p(count)
            / math.log1p(20)
        )

    # ======================================================
    # CALCULATE COSINE SIMILARITIES
    # ======================================================

    @staticmethod
    def calculate_similarities(
        query_vector,
        matrix
    ):

        query_vector = np.asarray(
            query_vector,
            dtype=np.float32
        )

        matrix = np.asarray(
            matrix,
            dtype=np.float32
        )

        query_norm = np.linalg.norm(
            query_vector
        )

        row_norms = np.linalg.norm(
            matrix,
            axis=1
        )

        denominators = (
            row_norms * query_norm
        )

        scores = np.divide(
            matrix @ query_vector,
            denominators,
            out=np.zeros(
                len(matrix),
                dtype=np.float32
            ),
            where=denominators > 0
        )

        return np.clip(
            scores,
            -1.0,
            1.0
        )

    # ======================================================
    # SEMANTIC SEARCH
    # ======================================================

    def search(
        self,
        query,
        project=None,
        memory_type=None,
        top_k=None,
        synchronize=True,
        track_access=False
    ):

        try:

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

            query = str(query).strip()

            if (
                not query
                or len(query) > self.max_query_characters
            ):

                return {
                    "success": False,
                    "error": "Invalid memory query."
                }

            top_k = max(
                1,
                min(
                    int(
                        top_k
                        if top_k is not None
                        else self.top_k
                    ),
                    20
                )
            )

            synchronization = None

            if synchronize:

                synchronization = (
                    self.store.synchronize()
                )

                if not synchronization["success"]:

                    return synchronization

            candidates = self.store.get_candidates(
                project=project,
                memory_type=memory_type
            )

            if not candidates:

                return {
                    "success": True,
                    "query": query,
                    "total_results": 0,
                    "memories": [],
                    "synchronization": synchronization
                }

            query_vector = (
                self.store.engine.encode_query(
                    query
                )
            )

            candidates = [

                candidate

                for candidate in candidates

                if candidate["vector"].shape
                == query_vector.shape
            ]

            if not candidates:

                return {
                    "success": True,
                    "query": query,
                    "total_results": 0,
                    "memories": [],
                    "synchronization": synchronization
                }

            matrix = np.stack([

                candidate["vector"]

                for candidate in candidates
            ])

            similarities = (
                self.calculate_similarities(
                    query_vector,
                    matrix
                )
            )

            ranked = []

            for memory, similarity in zip(
                candidates,
                similarities
            ):

                similarity = float(
                    similarity
                )

                if (
                    similarity
                    < self.minimum_similarity
                ):

                    continue

                semantic = max(
                    0.0,
                    similarity
                )

                importance = float(
                    memory["importance"]
                )

                recency = self.recency_score(
                    memory["updated_at"]
                )

                access = self.access_score(
                    memory["access_count"]
                )

                relevance = sum(

                    weight * value

                    for weight, value in zip(
                        self.weights,
                        [
                            semantic,
                            importance,
                            recency,
                            access
                        ]
                    )
                )

                record = {

                    key: value

                    for key, value in memory.items()

                    if key not in {
                        "vector",
                        "embedding_hash",
                        "dimension"
                    }
                }

                record = (
                    MemoryManager.decode_record(
                        record
                    )
                )

                record.update({

                    "semantic_score": round(
                        semantic,
                        4
                    ),

                    "importance_score": round(
                        importance,
                        4
                    ),

                    "recency_score": round(
                        recency,
                        4
                    ),

                    "access_score": round(
                        access,
                        4
                    ),

                    "relevance_score": round(
                        relevance,
                        4
                    )
                })

                ranked.append(record)

            ranked.sort(
                key=lambda memory: (
                    memory["relevance_score"],
                    memory["semantic_score"],
                    memory["updated_at"]
                ),
                reverse=True
            )

            results = ranked[:top_k]

            if track_access and results:

                with self.store.db.transaction(
                    write=True
                ) as connection:

                    for memory in results:

                        connection.execute(
                            """
                            UPDATE memories

                            SET access_count =
                                access_count + 1,

                                last_accessed_at = ?

                            WHERE id = ?

                              AND (
                                  expires_at IS NULL
                                  OR expires_at > ?
                              )
                            """,
                            (
                                utc_now(),
                                memory["id"],
                                utc_now()
                            )
                        )

            return {
                "success": True,
                "query": query,
                "candidate_count": len(candidates),
                "total_results": len(results),
                "memories": results,
                "synchronization": synchronization
            }

        except Exception as error:

            return {
                "success": False,
                "error": str(error)
            }


semantic_memory = SemanticMemory()
