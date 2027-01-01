
import os
import json
import time
import threading
from pathlib import Path

from core.developer.codebase_analyzer import (
    get_project_root
)

from core.developer.embedding_engine import (
    load_rag_settings
)

from core.developer.code_chunker import (
    code_chunker
)

from core.developer.vector_store import (
    vector_store
)

from core.developer.token_chunker import (
    token_chunker
)


# ==========================================================
# PROJECT INDEXER
# ==========================================================

class CodebaseIndexer:

    def __init__(self):

        self.settings = load_rag_settings()

        self.max_files = int(
            self.settings.get(
                "max_files_per_project",
                2000
            )
        )

        self.max_chunks = int(
            self.settings.get(
                "max_chunks_per_project",
                20000
            )
        )

        self.excluded = {
            name.casefold()
            for name in self.settings.get(
                "excluded_directories",
                []
            )
        }

        self.excluded.update({
            ".git",
            ".venv",
            "venv",
            "env",
            "node_modules",
            "__pycache__",
            "vector_db",
            "site-packages",
            "logs",
            "checkpoints",
            "dataset",
            "datasets"
        })

        self.lock = threading.RLock()

    # ------------------------------------------------------
    # CHECK LINKS AND JUNCTIONS
    # ------------------------------------------------------

    @staticmethod
    def is_link(path):

        path = Path(path)

        if path.is_symlink():

            return True

        if hasattr(path, "is_junction"):

            return path.is_junction()

        return False

    # ------------------------------------------------------
    # DIRECTORY VALIDATION
    # ------------------------------------------------------

    def is_excluded_directory(self, path):

        path = Path(path)

        return (
            path.name.casefold() in self.excluded
            or path.name.startswith(".")
            or self.is_link(path)
        )

    # ------------------------------------------------------
    # DISCOVER SOURCE FILES
    # ------------------------------------------------------

    def discover_source_files(self, project_root):

        root = Path(project_root).resolve()

        files = []

        errors = []

        truncated = False

        def handle_error(error):

            errors.append(str(error))

        for current, directories, filenames in os.walk(
            root,
            followlinks=False,
            onerror=handle_error
        ):

            current = Path(current)

            directories[:] = sorted([
                name
                for name in directories
                if not self.is_excluded_directory(
                    current / name
                )
            ])

            for filename in sorted(filenames):

                path = current / filename

                try:

                    if self.is_link(path):

                        continue

                    path.resolve().relative_to(root)

                    if not code_chunker.is_supported(
                        path
                    ):

                        continue

                    if len(files) >= self.max_files:

                        truncated = True

                        return {
                            "files": files,
                            "truncated": truncated,
                            "errors": errors
                        }

                    files.append(path)

                except (OSError, ValueError) as error:

                    errors.append(
                        f"{path}: {error}"
                    )

        return {
            "files": files,
            "truncated": truncated,
            "errors": errors
        }

    # ------------------------------------------------------
    # DOCUMENT FINGERPRINT
    # ------------------------------------------------------

    @staticmethod
    def document_hash(chunk):

        import hashlib

        document = vector_store.build_document(
            chunk
        )

        return hashlib.sha256(
            document.encode("utf-8")
        ).hexdigest()

    # ------------------------------------------------------
    # INDEX PROJECT
    # ------------------------------------------------------

    def index_project(self, project):

        with self.lock:

            started = time.perf_counter()

            try:

                from core.developer.discovery import workspace_root
                root = workspace_root(project) or get_project_root(project)

                root = Path(root).resolve()

                project = root.name

                print(
                    f"[INDEXER] Project: {project}",
                    flush=True
                )

                print(
                    f"[INDEXER] Root: {root}",
                    flush=True
                )

                discovery = self.discover_source_files(
                    root
                )

                files = discovery["files"]

                errors = list(
                    discovery["errors"]
                )

                scan_complete = (
                    not discovery["truncated"]
                    and not errors
                )

                print(
                    f"[INDEXER] Discovered "
                    f"{len(files)} source files",
                    flush=True
                )

                existing = (
                    vector_store.get_existing_chunks(
                        project,
                        root
                    )
                )

                existing_ids = set(existing)

                current_ids = set()

                new_chunks = 0

                modified_chunks = 0

                unchanged_chunks = 0

                processed_files = 0

                token_limit_splits = 0

                chunk_limit_reached = False

                pending = []

                # ------------------------------------------
                # PROCESS EACH SOURCE FILE
                # ------------------------------------------

                for index, path in enumerate(
                    files,
                    start=1
                ):

                    relative = (
                        path.relative_to(root).as_posix()
                    )

                    try:

                        chunks = code_chunker.chunk_file(
                            file_path=path,
                            project_root=root,
                            project=project
                        )

                        original_count = len(chunks)

                        chunks = (
                            token_chunker.process_chunks(
                                chunks
                            )
                        )

                        token_limit_splits += max(
                            0,
                            len(chunks) - original_count
                        )

                        if (
                            len(current_ids) + len(chunks)
                            > self.max_chunks
                        ):

                            chunk_limit_reached = True

                            scan_complete = False

                            print(
                                "[INDEXER] Chunk limit reached.",
                                flush=True
                            )

                            break

                        for chunk in chunks:

                            # Include embedding metadata
                            # in the change fingerprint.

                            chunk["content_hash"] = (
                                self.document_hash(chunk)
                            )

                            chunk_id = chunk["chunk_id"]

                            current_ids.add(chunk_id)

                            if chunk_id not in existing:

                                new_chunks += 1

                                pending.append(chunk)

                            elif (
                                existing[chunk_id]
                                != chunk["content_hash"]
                            ):

                                modified_chunks += 1

                                pending.append(chunk)

                            else:

                                unchanged_chunks += 1

                        processed_files += 1

                    except Exception as error:

                        scan_complete = False

                        errors.append(
                            f"{relative}: {error}"
                        )

                        continue

                    if (
                        index % 10 == 0
                        or index == len(files)
                    ):

                        print(
                            f"[INDEXER] Scanned "
                            f"{index}/{len(files)} files",
                            flush=True
                        )

                    # Write in bounded batches to
                    # limit memory consumption.

                    if len(pending) >= 64:

                        vector_store.upsert_chunks(
                            project,
                            root,
                            pending
                        )

                        pending.clear()

                # ------------------------------------------
                # STORE REMAINING EMBEDDINGS
                # ------------------------------------------

                if pending:

                    vector_store.upsert_chunks(
                        project,
                        root,
                        pending
                    )

                    pending.clear()

                # ------------------------------------------
                # REMOVE STALE CHUNKS
                # ------------------------------------------

                stale_ids = (
                    existing_ids - current_ids
                )

                deleted_chunks = 0

                # Never delete old records after an
                # incomplete or failed source scan.

                if scan_complete and stale_ids:

                    vector_store.delete_chunks(
                        project,
                        root,
                        stale_ids
                    )

                    deleted_chunks = len(stale_ids)

                elif not scan_complete:

                    print(
                        "[INDEXER] Incomplete scan. "
                        "Stale record deletion skipped.",
                        flush=True
                    )

                # ------------------------------------------
                # FINAL STATISTICS
                # ------------------------------------------

                stats = vector_store.project_statistics(
                    project,
                    root
                )

                report = {
                    "success": scan_complete,
                    "status": (
                        "complete"
                        if scan_complete
                        else "partial"
                    ),
                    "project": project,
                    "project_root": str(root),
                    "discovered_files": len(files),
                    "processed_files": processed_files,
                    "new_chunks": new_chunks,
                    "modified_chunks": modified_chunks,
                    "unchanged_chunks": unchanged_chunks,
                    "deleted_chunks": deleted_chunks,
                    "embeddings_generated": (
                        new_chunks + modified_chunks
                    ),
                    "total_indexed_chunks": (
                        stats["total_chunks"]
                    ),
                    "total_indexed_files": (
                        stats["total_files"]
                    ),
                    "token_limit_splits": (
                        token_limit_splits
                    ),
                    "file_limit_reached": (
                        discovery["truncated"]
                    ),
                    "chunk_limit_reached": (
                        chunk_limit_reached
                    ),
                    "stale_cleanup_skipped": (
                        not scan_complete
                    ),
                    "errors": errors[:20],
                    "duration_seconds": round(
                        time.perf_counter() - started,
                        2
                    )
                }

                if scan_complete:
                    from core.workspace.project_registry import indexed
                    indexed(root)
                print(
                    "[INDEXER] Indexing finished.",
                    flush=True
                )

                return report

            except Exception as error:

                return {
                    "success": False,
                    "project": project,
                    "error": str(error),
                    "duration_seconds": round(
                        time.perf_counter() - started,
                        2
                    )
                }

    # ------------------------------------------------------
    # INDEX STATUS
    # ------------------------------------------------------

    def index_status(self, project):
        from core.developer.discovery import workspace_root

        try:

            root = Path(
                workspace_root(project) or get_project_root(project)
            ).resolve()

            return vector_store.project_statistics(
                root.name,
                root
            )

        except Exception as error:

            return {
                "success": False,
                "error": str(error)
            }

    # ------------------------------------------------------
    # LIST INDEXED PROJECTS
    # ------------------------------------------------------

    def list_indexed_projects(self):

        try:

            return {
                "success": True,
                "projects": (
                    vector_store.list_collections()
                )
            }

        except Exception as error:

            return {
                "success": False,
                "error": str(error)
            }


# ==========================================================
# GLOBAL INDEXER
# ==========================================================

codebase_indexer = CodebaseIndexer()
