
import hashlib
import threading
from pathlib import Path

import numpy as np

from core.developer.embedding_engine import (
    embedding_engine,
    load_rag_settings
)


BASE_DIR = Path(__file__).resolve().parents[2]


# ==========================================================
# VECTOR STORE
# ==========================================================

class VectorStore:

    def __init__(self):

        self.settings = load_rag_settings()

        self.db_path = (
            BASE_DIR
            / self.settings.get(
                "vector_db_path",
                "vector_db/codebase"
            )
        ).resolve()

        self.batch_size = 64

        self.client = None

        self.lock = threading.RLock()

    # ------------------------------------------------------
    # LAZY DATABASE INITIALIZATION
    # ------------------------------------------------------

    def initialize(self):

        with self.lock:

            if self.client is not None:
                return self.client

            import chromadb

            self.db_path.mkdir(
                parents=True,
                exist_ok=True
            )

            print(
                f"[VECTOR DB] Initializing: {self.db_path}",
                flush=True
            )

            self.client = chromadb.PersistentClient(
                path=str(self.db_path)
            )

            print(
                "[VECTOR DB] Database ready.",
                flush=True
            )

            return self.client

    # ------------------------------------------------------
    # COLLECTION NAME
    # ------------------------------------------------------

    def collection_name(self, project_root):

        root = Path(project_root).resolve()

        identity = (
            str(root).casefold()
            + "|"
            + self.settings["embedding_model"]
            + "|"
            + str(self.settings["chunk_size"])
            + "|"
            + str(self.settings["chunk_overlap"])
            + "|schema-v1"
        )

        digest = hashlib.sha256(
            identity.encode("utf-8")
        ).hexdigest()[:32]

        return f"jarvis_{digest}"

    # ------------------------------------------------------
    # CREATE OR RETRIEVE COLLECTION
    # ------------------------------------------------------

    def get_collection(
        self,
        project,
        project_root
    ):

        with self.lock:

            client = self.initialize()

            name = self.collection_name(
                project_root
            )

            collection = client.get_or_create_collection(
                name=name,
                embedding_function=None,
                metadata={
                    "project": project,
                    "project_root": str(
                        Path(project_root).resolve()
                    ),
                    "embedding_model": self.settings[
                        "embedding_model"
                    ],
                    "hnsw:space": "cosine",
                    "schema_version": 1
                }
            )

            return collection

    # ------------------------------------------------------
    # BUILD EMBEDDING DOCUMENT
    # ------------------------------------------------------

    @staticmethod
    def build_document(chunk):

        return (
            f"File: {chunk['file_path']}\n"
            f"Language: {chunk['language']}\n"
            f"Symbol: {chunk['symbol']}\n"
            f"Type: {chunk['chunk_type']}\n"
            f"{chunk['content']}"
        )

    # ------------------------------------------------------
    # BUILD METADATA
    # ------------------------------------------------------

    @staticmethod
    def build_metadata(chunk):

        return {
            "project": str(chunk["project"]),
            "file_path": str(chunk["file_path"]),
            "language": str(chunk["language"]),
            "symbol": str(chunk["symbol"]),
            "chunk_type": str(chunk["chunk_type"]),
            "start_line": int(chunk["start_line"]),
            "end_line": int(chunk["end_line"]),
            "content_hash": str(chunk["content_hash"])
        }

    # ------------------------------------------------------
    # INSERT OR UPDATE CHUNKS
    # ------------------------------------------------------

    def upsert_chunks(
        self,
        project,
        project_root,
        chunks
    ):

        if not chunks:

            return {
                "success": True,
                "processed": 0
            }

        with self.lock:

            collection = self.get_collection(
                project,
                project_root
            )

            processed = 0
            truncated_documents = 0

            model = embedding_engine.initialize()

            tokenizer = model.tokenizer

            max_tokens = model.max_seq_length

            for start in range(
                0,
                len(chunks),
                self.batch_size
            ):

                batch = chunks[
                    start:start + self.batch_size
                ]

                ids = [
                    chunk["chunk_id"]
                    for chunk in batch
                ]

                documents = [
                    self.build_document(chunk)
                    for chunk in batch
                ]

                # Detect documents that exceed the
                # embedding model's token limit.
                for document in documents:

                    tokens = tokenizer(
                        document,
                        truncation=False,
                        verbose=False
                    )["input_ids"]

                    if len(tokens) > max_tokens:

                        truncated_documents += 1

                metadata = [
                    self.build_metadata(chunk)
                    for chunk in batch
                ]

                vectors = embedding_engine.encode(
                    documents
                )

                if not np.isfinite(vectors).all():

                    raise ValueError(
                        "Invalid embedding values."
                    )

                collection.upsert(
                    ids=ids,
                    embeddings=vectors.tolist(),
                    documents=documents,
                    metadatas=metadata
                )

                processed += len(batch)

                print(
                    f"[VECTOR DB] Stored "
                    f"{processed}/{len(chunks)} chunks",
                    flush=True
                )

            return {
                "success": True,
                "project": project,
                "processed": processed,
                "collection": collection.name,
                "total_chunks": collection.count(),
                "documents_over_token_limit": (
                    truncated_documents
                )
            }

    # ------------------------------------------------------
    # SEMANTIC SEARCH
    # ------------------------------------------------------

    def search(
        self,
        project,
        project_root,
        query,
        top_k=5,
        where=None
    ):

        query = str(query).strip()

        if not query:

            return {
                "success": False,
                "error": "Search query is empty."
            }

        top_k = max(
            1,
            min(int(top_k), 20)
        )

        with self.lock:

            collection = self.get_collection(
                project,
                project_root
            )

            count = collection.count()

            if count == 0:

                return {
                    "success": False,
                    "error": "Project index is empty."
                }

            query_vector = (
                embedding_engine.encode_query(query)
            )

            parameters = {
                "query_embeddings": [
                    query_vector.tolist()
                ],
                "n_results": min(top_k, count),
                "include": [
                    "documents",
                    "metadatas",
                    "distances"
                ]
            }

            if where:

                parameters["where"] = where

            response = collection.query(
                **parameters
            )

            results = []

            ids = response["ids"][0]

            documents = response["documents"][0]

            metadatas = response["metadatas"][0]

            distances = response["distances"][0]

            for index, chunk_id in enumerate(ids):

                distance = float(
                    distances[index]
                )

                similarity = float(
                    np.clip(
                        1.0 - distance,
                        -1.0,
                        1.0
                    )
                )

                results.append({
                    "chunk_id": chunk_id,
                    "rank": index + 1,
                    "similarity": round(
                        similarity, 4
                    ),
                    "distance": round(
                        distance, 4
                    ),
                    "document": documents[index],
                    **metadatas[index]
                })

            return {
                "success": True,
                "project": project,
                "query": query,
                "total_results": len(results),
                "results": results
            }

    # ------------------------------------------------------
    # RETRIEVE EXISTING CHUNK HASHES
    # ------------------------------------------------------

    def get_existing_chunks(
        self,
        project,
        project_root,
        file_path=None
    ):

        with self.lock:

            collection = self.get_collection(
                project,
                project_root
            )

            parameters = {
                "include": ["metadatas"]
            }

            if file_path is not None:

                parameters["where"] = {
                    "file_path": file_path
                }

            response = collection.get(
                **parameters
            )

            return {
                chunk_id: metadata["content_hash"]

                for chunk_id, metadata in zip(
                    response["ids"],
                    response["metadatas"]
                )
            }

    # ------------------------------------------------------
    # DELETE SPECIFIC CHUNKS
    # ------------------------------------------------------

    def delete_chunks(
        self,
        project,
        project_root,
        chunk_ids
    ):

        chunk_ids = list(
            dict.fromkeys(chunk_ids)
        )

        if not chunk_ids:

            return {
                "success": True,
                "requested_deletions": 0
            }

        with self.lock:

            collection = self.get_collection(
                project,
                project_root
            )

            for start in range(
                0,
                len(chunk_ids),
                self.batch_size
            ):

                collection.delete(
                    ids=chunk_ids[
                        start:start + self.batch_size
                    ]
                )

            return {
                "success": True,
                "requested_deletions": len(
                    chunk_ids
                ),
                "remaining_chunks": (
                    collection.count()
                )
            }

    # ------------------------------------------------------
    # DELETE CHUNKS ASSOCIATED WITH A FILE
    # ------------------------------------------------------

    def delete_file(
        self,
        project,
        project_root,
        file_path
    ):

        with self.lock:

            existing = self.get_existing_chunks(
                project,
                project_root,
                file_path=file_path
            )

            return self.delete_chunks(
                project,
                project_root,
                existing.keys()
            )

    # ------------------------------------------------------
    # COLLECTION STATISTICS
    # ------------------------------------------------------

    def project_statistics(
        self,
        project,
        project_root
    ):

        with self.lock:

            collection = self.get_collection(
                project,
                project_root
            )

            response = collection.get(
                include=["metadatas"]
            )

            files = set()

            languages = {}

            for metadata in response["metadatas"]:

                files.add(
                    metadata["file_path"]
                )

                language = metadata["language"]

                languages[language] = (
                    languages.get(language, 0) + 1
                )

            return {
                "success": True,
                "project": project,
                "collection": collection.name,
                "total_chunks": collection.count(),
                "total_files": len(files),
                "languages": languages,
                "database_path": str(self.db_path)
            }

    # ------------------------------------------------------
    # LIST PROJECT COLLECTIONS
    # ------------------------------------------------------

    def list_collections(self):

        with self.lock:

            client = self.initialize()

            collections = []

            for item in client.list_collections():

                name = (
                    item
                    if isinstance(item, str)
                    else item.name
                )

                if not name.startswith("jarvis_"):
                    continue

                collection = client.get_collection(
                    name=name,
                    embedding_function=None
                )

                metadata = collection.metadata or {}

                collections.append({
                    "collection": name,
                    "project": metadata.get(
                        "project", ""
                    ),
                    "project_root": metadata.get(
                        "project_root", ""
                    ),
                    "total_chunks": collection.count()
                })

            return collections


# ==========================================================
# GLOBAL VECTOR STORE
# ==========================================================

vector_store = VectorStore()
