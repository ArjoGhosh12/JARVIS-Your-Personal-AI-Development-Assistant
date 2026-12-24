
import re
import hashlib
import threading

import numpy as np

from core.memory.database import (
    load_memory_settings,
    utc_now
)

from core.memory.memory_embeddings import (
    memory_embedding_store
)


class MemoryConsolidator:

    NEGATIONS = {
        "not",
        "never",
        "no",
        "cannot",
        "don't",
        "doesn't",
        "isn't",
        "wasn't",
        "won't"
    }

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

        self.db = self.store.db

        self.settings = (
            settings
            if settings is not None
            else load_memory_settings()
        )

        config = self.settings.get(
            "consolidation",
            {}
        )

        self.duplicate_threshold = float(
            config.get(
                "duplicate_similarity_threshold",
                0.90
            )
        )

        self.contradiction_threshold = float(
            config.get(
                "contradiction_similarity_threshold",
                0.65
            )
        )

        self.max_candidates = max(
            2,
            min(
                int(
                    config.get(
                        "max_candidate_memories",
                        1000
                    )
                ),
                2000
            )
        )

        self.max_pairs = max(
            1,
            int(
                config.get(
                    "max_report_pairs",
                    100
                )
            )
        )

        self.lock = threading.RLock()

    # ==================================================
    # NORMALIZATION
    # ==================================================

    @staticmethod
    def normalize(content):

        content = str(content).casefold()

        return " ".join(
            content.split()
        )

    @classmethod
    def tokenize(cls, content):

        return set(
            re.findall(
                r"\b[\w']+\b",
                cls.normalize(content)
            )
        )

    @classmethod
    def has_negation(cls, content):

        return bool(
            cls.tokenize(content)
            & cls.NEGATIONS
        )

    @classmethod
    def lexical_similarity(cls, first, second):

        first_tokens = cls.tokenize(first)

        second_tokens = cls.tokenize(second)

        union = first_tokens | second_tokens

        if not union:
            return 0.0

        return len(
            first_tokens & second_tokens
        ) / len(union)

    # ==================================================
    # MEMORY FINGERPRINT
    # ==================================================

    @staticmethod
    def fingerprint(memory):

        value = (
            f"{memory['id']}|"
            f"{memory['content']}|"
            f"{memory['updated_at']}"
        )

        return hashlib.sha256(
            value.encode("utf-8")
        ).hexdigest()

    # ==================================================
    # COMPATIBILITY CHECK
    # ==================================================

    @staticmethod
    def compatible(first, second):

        return (
            first.get("project")
            == second.get("project")

            and first.get("memory_type")
            == second.get("memory_type")
        )

    # ==================================================
    # MEMORY PRIORITY
    # ==================================================

    @staticmethod
    def priority(memory):

        return (
            float(memory.get("importance", 0)),
            int(memory.get("access_count", 0)),
            memory.get("updated_at", "")
        )

    def select_preferred(self, first, second):

        if self.priority(first) >= self.priority(second):

            return first, second

        return second, first

    # ==================================================
    # BUILD CONSOLIDATION PROPOSAL
    # ==================================================

    def build_proposal(
        self,
        first,
        second,
        similarity,
        category
    ):

        keep, review = self.select_preferred(
            first,
            second
        )

        return {
            "category": category,

            "similarity": round(
                float(similarity),
                4
            ),

            "project": keep.get("project"),

            "memory_type": keep.get("memory_type"),

            "keep_id": keep["id"],

            "review_id": review["id"],

            "keep_content": keep["content"],

            "review_content": review["content"],

            "keep_fingerprint": self.fingerprint(
                keep
            ),

            "review_fingerprint": self.fingerprint(
                review
            ),

            "requires_approval": True
        }

    # ==================================================
    # DETECT POTENTIAL CONTRADICTION
    # ==================================================

    def possible_contradiction(
        self,
        first,
        second,
        similarity
    ):

        if similarity < self.contradiction_threshold:
            return False

        first_content = first["content"]

        second_content = second["content"]

        negation_difference = (
            self.has_negation(first_content)
            != self.has_negation(second_content)
        )

        lexical_overlap = self.lexical_similarity(
            first_content,
            second_content
        )

        return (
            negation_difference
            and lexical_overlap >= 0.40
        )

    # ==================================================
    # ANALYZE MEMORY DATABASE
    # ==================================================

    def analyze(self, synchronize=True):

        try:

            if not self.settings.get(
                "enabled",
                True
            ) or not self.settings.get(
                "consolidation",
                {}
            ).get("enabled", True):

                return {
                    "success": False,
                    "error": "Consolidation disabled."
                }

            with self.lock:

                if synchronize:

                    sync = self.store.synchronize()

                    if not sync["success"]:
                        return sync

                candidates = (
                    self.store.get_candidates()
                )

                truncated = (
                    len(candidates)
                    > self.max_candidates
                )

                candidates = candidates[
                    :self.max_candidates
                ]

                if len(candidates) < 2:

                    return {
                        "success": True,
                        "total_memories": len(candidates),
                        "duplicates": [],
                        "contradictions": [],
                        "duplicate_count": 0,
                        "contradiction_count": 0
                    }

                dimension = self.store.engine.dimension()

                candidates = [

                    memory

                    for memory in candidates

                    if memory["vector"].shape
                    == (dimension,)
                ]

                if len(candidates) < 2:

                    return {
                        "success": True,
                        "total_memories": len(candidates),
                        "duplicates": [],
                        "contradictions": [],
                        "duplicate_count": 0,
                        "contradiction_count": 0
                    }

                matrix = np.stack([

                    memory["vector"]

                    for memory in candidates
                ])

                norms = np.linalg.norm(
                    matrix,
                    axis=1,
                    keepdims=True
                )

                matrix = np.divide(
                    matrix,
                    norms,
                    out=np.zeros_like(matrix),
                    where=norms > 0
                )

                similarities = np.clip(
                    matrix @ matrix.T,
                    -1.0,
                    1.0
                )

                duplicates = []

                contradictions = []

                for i in range(len(candidates)):

                    for j in range(
                        i + 1,
                        len(candidates)
                    ):

                        first = candidates[i]

                        second = candidates[j]

                        if not self.compatible(
                            first,
                            second
                        ):

                            continue

                        similarity = float(
                            similarities[i, j]
                        )

                        exact = (
                            self.normalize(
                                first["content"]
                            )
                            ==
                            self.normalize(
                                second["content"]
                            )
                        )

                        if exact:

                            duplicates.append(
                                self.build_proposal(
                                    first,
                                    second,
                                    similarity,
                                    "exact_duplicate"
                                )
                            )

                        elif self.possible_contradiction(
                            first,
                            second,
                            similarity
                        ):

                            contradictions.append(
                                self.build_proposal(
                                    first,
                                    second,
                                    similarity,
                                    "possible_contradiction"
                                )
                            )

                        elif (
                            similarity
                            >= self.duplicate_threshold
                        ):

                            duplicates.append(
                                self.build_proposal(
                                    first,
                                    second,
                                    similarity,
                                    "semantic_duplicate"
                                )
                            )

                duplicates.sort(
                    key=lambda item: item["similarity"],
                    reverse=True
                )

                contradictions.sort(
                    key=lambda item: item["similarity"],
                    reverse=True
                )

                return {
                    "success": True,

                    "total_memories": len(candidates),

                    "duplicate_count": len(duplicates),

                    "contradiction_count": len(
                        contradictions
                    ),

                    "duplicates": duplicates[
                        :self.max_pairs
                    ],

                    "contradictions": contradictions[
                        :self.max_pairs
                    ],

                    "scan_truncated": truncated,

                    "requires_review": bool(
                        duplicates or contradictions
                    )
                }

        except Exception as error:

            return {
                "success": False,
                "error": str(error)
            }

    # ==================================================
    # APPROVED EXACT DUPLICATE CONSOLIDATION
    # ==================================================

    def merge_duplicate(
        self,
        proposal,
        confirmed=False
    ):

        if confirmed is not True:

            return {
                "success": False,
                "error": "User confirmation required."
            }

        try:

            if proposal["category"] != "exact_duplicate":

                return {
                    "success": False,
                    "error": (
                        "Only exact duplicates can be "
                        "merged by this method."
                    )
                }

            keep_id = proposal["keep_id"]

            remove_id = proposal["review_id"]

            if keep_id == remove_id:

                raise ValueError(
                    "Memory IDs must be different."
                )

            with self.lock:

                with self.db.transaction(
                    write=True
                ) as connection:

                    keep = connection.execute(
                        """
                        SELECT *
                        FROM memories
                        WHERE id = ?
                        """,
                        (keep_id,)
                    ).fetchone()

                    remove = connection.execute(
                        """
                        SELECT *
                        FROM memories
                        WHERE id = ?
                        """,
                        (remove_id,)
                    ).fetchone()

                    if keep is None or remove is None:

                        raise ValueError(
                            "Memory no longer exists."
                        )

                    keep = dict(keep)

                    remove = dict(remove)

                    if (
                        self.fingerprint(keep)
                        != proposal["keep_fingerprint"]

                        or self.fingerprint(remove)
                        != proposal["review_fingerprint"]
                    ):

                        raise ValueError(
                            "Memory changed after review."
                        )

                    if not self.compatible(
                        keep,
                        remove
                    ):

                        raise ValueError(
                            "Incompatible memories."
                        )

                    if (
                        self.normalize(keep["content"])
                        != self.normalize(remove["content"])
                    ):

                        raise ValueError(
                            "Memories are not exact duplicates."
                        )

                    # Avoid discarding distinct metadata.

                    for field in (
                        "tags",
                        "source",
                        "expires_at",
                        "metadata"
                    ):

                        if keep.get(field) != remove.get(field):

                            raise ValueError(
                                f"Different {field}; "
                                "manual review required."
                            )

                    connection.execute(
                        """
                        UPDATE memories

                        SET importance = ?,

                            access_count = ?,

                            updated_at = ?

                        WHERE id = ?
                        """,
                        (
                            max(
                                keep["importance"],
                                remove["importance"]
                            ),

                            keep["access_count"]
                            + remove["access_count"],

                            utc_now(),

                            keep_id
                        )
                    )

                    connection.execute(
                        """
                        DELETE FROM memories
                        WHERE id = ?
                        """,
                        (remove_id,)
                    )

            return {
                "success": True,
                "retained_memory_id": keep_id,
                "removed_memory_id": remove_id
            }

        except Exception as error:

            return {
                "success": False,
                "error": str(error)
            }


memory_consolidator = MemoryConsolidator()
