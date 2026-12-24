
import json
import threading
from pathlib import Path

import numpy as np


# ==========================================================
# CONFIGURATION
# ==========================================================

BASE_DIR = Path(__file__).resolve().parents[2]

CONFIG_PATH = (
    BASE_DIR
    / "config"
    / "rag_settings.json"
)


def load_rag_settings():

    with CONFIG_PATH.open(
        "r",
        encoding="utf-8"
    ) as file:

        return json.load(file)


# ==========================================================
# EMBEDDING ENGINE
# ==========================================================

class EmbeddingEngine:

    def __init__(self):

        self.settings = load_rag_settings()

        self.model_name = self.settings[
            "embedding_model"
        ]

        self.device = self.settings.get(
            "device",
            "cpu"
        )

        self.batch_size = self.settings.get(
            "embedding_batch_size",
            16
        )

        self.model = None

        self.lock = threading.RLock()

    # ------------------------------------------------------
    # LAZY MODEL INITIALIZATION
    # ------------------------------------------------------

    def initialize(self):

        with self.lock:

            if self.model is not None:
                return self.model

            from sentence_transformers import (
                SentenceTransformer
            )

            print(
                "[EMBEDDINGS] Loading model...",
                flush=True
            )

            print(
                f"[EMBEDDINGS] Model: {self.model_name}",
                flush=True
            )

            print(
                f"[EMBEDDINGS] Device: {self.device}",
                flush=True
            )

            self.model = SentenceTransformer(
                self.model_name,
                device=self.device,
                trust_remote_code=False
            )

            print(
                "[EMBEDDINGS] Model ready.",
                flush=True
            )

            return self.model

    # ------------------------------------------------------
    # GENERATE MULTIPLE EMBEDDINGS
    # ------------------------------------------------------

    def encode(self, texts):

        if isinstance(texts, str):
            texts = [texts]

        texts = list(texts)

        if not texts:
            return np.empty(
                (0, self.dimension()),
                dtype=np.float32
            )

        if any(
            not isinstance(text, str)
            or not text.strip()
            for text in texts
        ):

            raise ValueError(
                "Embedding inputs must be non-empty strings."
            )

        with self.lock:

            model = self.initialize()

            embeddings = model.encode(
                texts,
                batch_size=self.batch_size,
                convert_to_numpy=True,
                normalize_embeddings=True,
                show_progress_bar=False
            )

        return np.asarray(
            embeddings,
            dtype=np.float32
        )

    # ------------------------------------------------------
    # GENERATE SINGLE QUERY EMBEDDING
    # ------------------------------------------------------

    def encode_query(self, query):

        return self.encode([query])[0]

    # ------------------------------------------------------
    # EMBEDDING DIMENSION
    # ------------------------------------------------------

    def dimension(self):

        with self.lock:

            model = self.initialize()

            return model.get_sentence_embedding_dimension()

    # ------------------------------------------------------
    # COSINE SIMILARITY
    # ------------------------------------------------------

    def similarity(self, first, second):

        first = np.asarray(
            first,
            dtype=np.float32
        )

        second = np.asarray(
            second,
            dtype=np.float32
        )

        denominator = (
            np.linalg.norm(first)
            * np.linalg.norm(second)
        )

        if denominator == 0:
            return 0.0

        score = np.dot(
            first,
            second
        ) / denominator

        return float(
            np.clip(score, -1.0, 1.0)
        )

    # ------------------------------------------------------
    # MODEL STATUS
    # ------------------------------------------------------

    def status(self):

        return {
            "model": self.model_name,
            "device": self.device,
            "loaded": self.model is not None,
            "batch_size": self.batch_size
        }


# ==========================================================
# GLOBAL EMBEDDING ENGINE
# ==========================================================

embedding_engine = EmbeddingEngine()
