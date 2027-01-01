
from core import identity as brand
import re
from pathlib import Path

from core.developer.codebase_analyzer import (
    get_project_root
)

from core.developer.embedding_engine import (
    load_rag_settings
)

from core.developer.vector_store import (
    vector_store
)


# ==========================================================
# CONFIGURATION
# ==========================================================

STOP_WORDS = {
    "a", "an", "the", "is", "are", "was",
    "were", "be", "been", "being", "how",
    "what", "which", "where", "when", "why",
    "does", "do", "did", "can", "could",
    "would", "should", "will", "of", "to",
    "in", "on", "for", "with", "by", "from",
    "and", "or", "this", "that", "it", "its",
    "my", "me", "please", brand.NAME.lower(), "explain",
    "tell", "show", "about"
}


# ==========================================================
# SEMANTIC RETRIEVAL ENGINE
# ==========================================================

class SemanticSearch:

    def __init__(self):

        settings = load_rag_settings()

        config = settings.get("retrieval", {})

        weights = [
            float(config.get("semantic_weight", 0.65)),
            float(config.get("keyword_weight", 0.25)),
            float(config.get("symbol_weight", 0.10))
        ]

        if any(weight < 0 for weight in weights):

            raise ValueError(
                "Retrieval weights cannot be negative."
            )

        total = sum(weights)

        if total <= 0:

            raise ValueError(
                "Retrieval weights must have a positive sum."
            )

        self.semantic_weight = weights[0] / total

        self.keyword_weight = weights[1] / total

        self.symbol_weight = weights[2] / total

        self.candidate_pool = max(
            1,
            min(int(config.get("candidate_pool", 20)), 20)
        )

        self.top_k = int(
            config.get("top_k", 5)
        )

        self.max_context_characters = int(
            config.get(
                "max_context_characters",
                10000
            )
        )

        self.minimum_similarity = float(
            config.get("minimum_similarity", 0.15)
        )

        self.overlap_threshold = float(
            config.get("overlap_threshold", 0.70)
        )

        self.max_query_characters = int(
            config.get("max_query_characters", 1000)
        )

    # ------------------------------------------------------
    # TOKENIZE NATURAL LANGUAGE AND SOURCE CODE
    # ------------------------------------------------------

    @staticmethod
    def tokenize(text):

        text = str(text)

        # Convert camelCase into separate words.
        text = re.sub(
            r"([a-z0-9])([A-Z])",
            r"\1 \2",
            text
        )

        # Split acronyms followed by regular words.
        text = re.sub(
            r"([A-Z]+)([A-Z][a-z])",
            r"\1 \2",
            text
        )

        # Convert snake_case into separate words.
        text = text.replace("_", " ")

        tokens = re.findall(
            r"[a-zA-Z0-9]+",
            text.casefold()
        )

        return {
            token
            for token in tokens
            if len(token) > 1
            and token not in STOP_WORDS
        }

    # ------------------------------------------------------
    # KEYWORD RELEVANCE
    # ------------------------------------------------------

    def keyword_score(
        self,
        query_tokens,
        document
    ):

        if not query_tokens:
            return 0.0

        document_tokens = self.tokenize(
            document
        )

        matches = (
            query_tokens & document_tokens
        )

        return (
            len(matches) / len(query_tokens)
        )

    # ------------------------------------------------------
    # SYMBOL RELEVANCE
    # ------------------------------------------------------

    def symbol_score(
        self,
        query_tokens,
        symbol,
        file_path
    ):

        if not query_tokens:
            return 0.0

        symbol_tokens = self.tokenize(
            symbol
        )

        filename_tokens = self.tokenize(
            Path(file_path).stem
        )

        symbol_matches = (
            query_tokens & symbol_tokens
        )

        filename_matches = (
            query_tokens & filename_tokens
        )

        symbol_relevance = (
            len(symbol_matches)
            / len(query_tokens)
        )

        filename_relevance = (
            len(filename_matches)
            / len(query_tokens)
        )

        return max(
            symbol_relevance,
            filename_relevance * 0.75
        )

    # ------------------------------------------------------
    # METADATA FILTERS
    # ------------------------------------------------------

    @staticmethod
    def build_filter(
        language=None,
        file_path=None,
        symbol=None
    ):

        conditions = []

        if language:

            conditions.append({
                "language": language.casefold()
            })

        if file_path:

            conditions.append({
                "file_path": (
                    file_path.replace("\\", "/")
                )
            })

        if symbol:

            conditions.append({
                "symbol": symbol
            })

        if not conditions:
            return None

        if len(conditions) == 1:
            return conditions[0]

        return {
            "$and": conditions
        }

    # ------------------------------------------------------
    # SOURCE LINE OVERLAP
    # ------------------------------------------------------

    @staticmethod
    def line_overlap(first, second):

        if (
            first["file_path"]
            != second["file_path"]
        ):
            return 0.0

        first_start = first["start_line"]

        first_end = first["end_line"]

        second_start = second["start_line"]

        second_end = second["end_line"]

        intersection = max(
            0,
            min(first_end, second_end)
            - max(first_start, second_start)
            + 1
        )

        first_length = (
            first_end - first_start + 1
        )

        second_length = (
            second_end - second_start + 1
        )

        denominator = min(
            first_length,
            second_length
        )

        if denominator <= 0:
            return 0.0

        return intersection / denominator

    # ------------------------------------------------------
    # DEDUPLICATE RETRIEVED CHUNKS
    # ------------------------------------------------------

    def deduplicate(self, results):

        selected = []

        seen_ids = set()

        for result in results:

            chunk_id = result["chunk_id"]

            if chunk_id in seen_ids:

                continue

            duplicate = False

            for previous in selected:

                if (
                    result["file_path"]
                    != previous["file_path"]
                ):
                    continue

                if (
                    result["content_hash"]
                    == previous["content_hash"]
                ):

                    duplicate = True

                    break

                overlap = self.line_overlap(
                    result,
                    previous
                )

                # Require both overlapping lines and
                # substantial textual similarity.
                current_tokens = self.tokenize(
                    result["document"]
                )

                previous_tokens = self.tokenize(
                    previous["document"]
                )

                union = (
                    current_tokens | previous_tokens
                )

                textual_similarity = (
                    len(
                        current_tokens & previous_tokens
                    ) / len(union)
                    if union else 0.0
                )

                if (
                    overlap >= self.overlap_threshold
                    and textual_similarity >= 0.80
                ):

                    duplicate = True

                    break

            if duplicate:

                continue

            selected.append(result)

            seen_ids.add(chunk_id)

        return selected

    # ------------------------------------------------------
    # HYBRID RANKING
    # ------------------------------------------------------

    def rank_results(
        self,
        query,
        results
    ):

        query_tokens = self.tokenize(query)

        ranked = []

        for item in results:

            raw_similarity = float(
                item["similarity"]
            )

            if (
                raw_similarity
                < self.minimum_similarity
            ):
                continue

            semantic = max(
                0.0,
                min(raw_similarity, 1.0)
            )

            keyword = self.keyword_score(
                query_tokens,
                item["document"]
            )

            symbol = self.symbol_score(
                query_tokens,
                item.get("symbol", ""),
                item["file_path"]
            )

            relevance = (
                self.semantic_weight * semantic
                + self.keyword_weight * keyword
                + self.symbol_weight * symbol
            )

            ranked.append({
                **item,
                "semantic_score": round(semantic, 4),
                "keyword_score": round(keyword, 4),
                "symbol_score": round(symbol, 4),
                "relevance_score": round(relevance, 4)
            })

        ranked.sort(
            key=lambda item: item["relevance_score"],
            reverse=True
        )

        return ranked

    # ------------------------------------------------------
    # BUILD BOUNDED SOURCE CONTEXT
    # ------------------------------------------------------

    def build_context(
        self,
        project,
        results
    ):

        sections = []

        sources = []

        used_characters = 0

        for item in results:

            reference = len(sources) + 1

            section = (
                f"[SOURCE {reference}]\n"
                f"Project: {project}\n"
                f"File: {item['file_path']}\n"
                f"Symbol: {item.get('symbol') or 'Module'}\n"
                f"Lines: {item['start_line']}-"
                f"{item['end_line']}\n"
                f"Relevance: {item['relevance_score']}\n"
                f"Source code:\n"
                f"{item['document']}\n"
                f"[END SOURCE {reference}]\n"
            )

            remaining = (
                self.max_context_characters
                - used_characters
            )

            if len(section) > remaining:

                # Do not silently truncate source
                # references or individual code chunks.
                continue

            sections.append(section)

            used_characters += len(section) + 2

            sources.append({
                "reference": reference,
                "file_path": item["file_path"],
                "symbol": item.get("symbol", ""),
                "start_line": item["start_line"],
                "end_line": item["end_line"],
                "relevance_score": (
                    item["relevance_score"]
                )
            })

        return {
            "context": "\n\n".join(sections),
            "sources": sources,
            "context_characters": len(
                "\n\n".join(sections)
            )
        }

    # ------------------------------------------------------
    # MAIN SEARCH FUNCTION
    # ------------------------------------------------------

    def search(
        self,
        project,
        query,
        top_k=None,
        language=None,
        file_path=None,
        symbol=None,
        *,
        registered_root=None
    ):

        try:

            query = str(query).strip()

            if not query:

                return {
                    "success": False,
                    "error": "Search query is empty."
                }

            if len(query) > self.max_query_characters:

                return {
                    "success": False,
                    "error": "Search query is too long."
                }

            from core.developer.discovery import workspace_root
            from core.workspace.project_registry import stale
            root = Path(
                registered_root if registered_root is not None else workspace_root(project) or get_project_root(project)
            ).resolve()
            if stale(root):
                return {"success":False,"error":"Workspace changed. Request an approved index refresh."}

            project = root.name

            top_k = max(
                1,
                min(
                    int(
                        top_k
                        if top_k is not None
                        else self.top_k
                    ),
                    10
                )
            )

            where = self.build_filter(
                language=language,
                file_path=file_path,
                symbol=symbol
            )

            # Retrieve semantic candidates.
            response = vector_store.search(
                project=project,
                project_root=root,
                query=query,
                top_k=max(
                    top_k,
                    self.candidate_pool
                ),
                where=where
            )

            if not response["success"]:

                return response

            candidates = response["results"]

            # Rerank using lexical and symbol relevance.
            ranked = self.rank_results(
                query,
                candidates
            )

            unique = self.deduplicate(
                ranked
            )

            results = unique[:top_k]

            for index, item in enumerate(
                results,
                start=1
            ):

                item["rank"] = index

            context = self.build_context(
                project,
                results
            )

            return {
                "success": True,
                "project": project,
                "query": query,
                "candidate_count": len(candidates),
                "total_results": len(results),
                "results": results,
                "context": context["context"],
                "sources": context["sources"],
                "context_characters": (
                    context["context_characters"]
                ),
                "message": (
                    "Relevant source code retrieved."
                    if results
                    else "No sufficiently relevant chunks found."
                )
            }

        except Exception as error:

            return {
                "success": False,
                "project": project,
                "error": str(error)
            }


# ==========================================================
# GLOBAL SEMANTIC SEARCH ENGINE
# ==========================================================

semantic_search = SemanticSearch()


# ==========================================================
# PUBLIC INTERFACE
# ==========================================================

def search_project_semantically(
    project,
    query,
    top_k=5,
    language=None,
    file_path=None,
    symbol=None
):

    return semantic_search.search(
        project=project,
        query=query,
        top_k=top_k,
        language=language,
        file_path=file_path,
        symbol=symbol
    )
