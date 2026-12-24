
import hashlib

from core.developer.embedding_engine import (
    embedding_engine
)

from core.developer.vector_store import (
    vector_store
)


class TokenChunker:

    def __init__(self):

        self.overlap_tokens = 24

    def count_tokens(self, text):

        model = embedding_engine.initialize()

        return len(
            model.tokenizer(
                text,
                add_special_tokens=True,
                truncation=False,
                verbose=False
            )["input_ids"]
        )

    def split_chunk(self, chunk):

        model = embedding_engine.initialize()

        tokenizer = model.tokenizer

        max_tokens = model.max_seq_length

        document = vector_store.build_document(
            chunk
        )

        if self.count_tokens(document) <= max_tokens:

            return [chunk]

        # Calculate the token budget remaining
        # after adding file and symbol metadata.

        header_chunk = {
            **chunk,
            "content": ""
        }

        header = vector_store.build_document(
            header_chunk
        )

        available_tokens = (
            max_tokens
            - self.count_tokens(header)
            - 8
        )

        if available_tokens < 16:

            raise ValueError(
                "Chunk metadata exceeds token budget."
            )

        content = chunk["content"]

        encoded = tokenizer(
            content,
            add_special_tokens=False,
            return_offsets_mapping=True,
            truncation=False,
            verbose=False
        )

        offsets = encoded["offset_mapping"]

        if not offsets:

            return [chunk]

        overlap = min(
            self.overlap_tokens,
            available_tokens // 4
        )

        results = []

        start = 0

        while start < len(offsets):

            end = min(
                start + available_tokens,
                len(offsets)
            )

            while end > start:

                char_start = (
                    0 if start == 0
                    else offsets[start][0]
                )

                char_end = (
                    len(content)
                    if end == len(offsets)
                    else offsets[end][0]
                )

                fragment = content[
                    char_start:char_end
                ]

                updated = {
                    **chunk,
                    "content": fragment
                }

                if self.count_tokens(
                    vector_store.build_document(updated)
                ) <= max_tokens:

                    break

                end -= 1

            if end <= start:

                raise ValueError(
                    "Unable to split oversized chunk."
                )

            if fragment.strip():

                identity = (
                    f"{chunk['chunk_id']}|"
                    f"token-v1|{start}|{end}"
                )

                updated["chunk_id"] = (
                    hashlib.sha256(
                        identity.encode("utf-8")
                    ).hexdigest()
                )

                updated["content_hash"] = (
                    hashlib.sha256(
                        fragment.encode("utf-8")
                    ).hexdigest()
                )

                updated["start_line"] = (
                    chunk["start_line"]
                    + content[:char_start].count("\n")
                )

                updated["end_line"] = min(
                    chunk["end_line"],
                    updated["start_line"]
                    + fragment.rstrip("\n").count("\n")
                )

                results.append(updated)

            if end >= len(offsets):

                break

            start = max(
                start + 1,
                end - overlap
            )

        return results

    def process_chunks(self, chunks):

        results = []

        for chunk in chunks:

            results.extend(
                self.split_chunk(chunk)
            )

        return results


token_chunker = TokenChunker()
