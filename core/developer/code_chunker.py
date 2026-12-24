
import ast
import hashlib
from pathlib import Path

from core.developer.embedding_engine import (
    load_rag_settings
)


# ==========================================================
# CONFIGURATION
# ==========================================================

LANGUAGES = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".java": "java",
    ".c": "c",
    ".cpp": "cpp",
    ".h": "c_header",
    ".hpp": "cpp_header",
    ".cu": "cuda",
    ".cuh": "cuda_header",
    ".html": "html",
    ".css": "css",
    ".sql": "sql",
    ".md": "markdown",
    ".go": "go",
    ".rs": "rust"
}


# ==========================================================
# CODE CHUNKER
# ==========================================================

class CodeChunker:

    def __init__(self):

        self.settings = load_rag_settings()

        self.chunk_size = int(
            self.settings.get("chunk_size", 800)
        )

        self.chunk_overlap = int(
            self.settings.get("chunk_overlap", 150)
        )

        if not (
            0 <= self.chunk_overlap < self.chunk_size
        ):
            raise ValueError(
                "Invalid chunk size or overlap."
            )

        self.max_file_size = int(
            self.settings.get(
                "max_file_size_bytes",
                200000
            )
        )

        self.extensions = set(
            self.settings.get(
                "supported_extensions",
                LANGUAGES.keys()
            )
        )

        self.excluded = {
            name.casefold()
            for name in self.settings.get(
                "excluded_directories", []
            )
        }

    # ------------------------------------------------------
    # HASH GENERATION
    # ------------------------------------------------------

    @staticmethod
    def hash_content(content):

        return hashlib.sha256(
            content.encode("utf-8")
        ).hexdigest()

    # ------------------------------------------------------
    # FILE VALIDATION
    # ------------------------------------------------------

    def is_supported(self, file_path):

        path = Path(file_path)

        if not path.is_file():
            return False

        if path.is_symlink():
            return False

        if path.suffix.lower() not in self.extensions:
            return False

        name = path.name.casefold()

        if name.startswith(".env"):
            return False

        sensitive_keywords = [
            "secret",
            "credential",
            "password",
            "private_key",
            "api_key",
            "token"
        ]

        if any(
            keyword in name
            for keyword in sensitive_keywords
        ):
            return False

        if path.stat().st_size > self.max_file_size:
            return False

        return True

    # ------------------------------------------------------
    # CREATE CHUNK
    # ------------------------------------------------------

    def create_chunk(
        self,
        project,
        file_path,
        language,
        content,
        start_line,
        end_line,
        symbol="",
        chunk_type="text",
        part=0
    ):

        if not content.strip():
            return None

        content_hash = self.hash_content(content)

        identity = (
            f"{project}|"
            f"{file_path}|"
            f"{symbol}|"
            f"{chunk_type}|"
            f"{start_line}|"
            f"{end_line}|"
            f"{part}"
        )

        chunk_id = self.hash_content(identity)

        return {
            "chunk_id": chunk_id,
            "project": project,
            "file_path": file_path,
            "language": language,
            "symbol": symbol,
            "chunk_type": chunk_type,
            "start_line": start_line,
            "end_line": end_line,
            "content": content,
            "content_hash": content_hash
        }

    # ------------------------------------------------------
    # SPLIT SOURCE REGION
    # ------------------------------------------------------

    def split_region(
        self,
        lines,
        project,
        file_path,
        language,
        start_line=1,
        symbol="",
        chunk_type="text"
    ):

        chunks = []

        start = 0
        part = 0

        while start < len(lines):

            end = start
            length = 0

            while end < len(lines):

                next_length = len(lines[end])

                if (
                    end > start
                    and length + next_length
                    > self.chunk_size
                ):
                    break

                length += next_length
                end += 1

                if length >= self.chunk_size:
                    break

            content = "".join(lines[start:end])

            # Handle unusually long individual lines.
            step = (
                self.chunk_size
                - self.chunk_overlap
            )

            offsets = (
                range(0, len(content), step)
                if len(content) > self.chunk_size
                else [0]
            )

            for offset in offsets:

                fragment = content[
                    offset:offset + self.chunk_size
                ]

                chunk = self.create_chunk(
                    project=project,
                    file_path=file_path,
                    language=language,
                    content=fragment,
                    start_line=start_line + start,
                    end_line=start_line + end - 1,
                    symbol=symbol,
                    chunk_type=chunk_type,
                    part=part
                )

                if chunk:
                    chunks.append(chunk)

                part += 1

                if (
                    offset + self.chunk_size
                    >= len(content)
                ):
                    break

            if end >= len(lines):
                break

            # Preserve overlapping source lines.
            next_start = end
            overlap_length = 0

            while next_start > start + 1:

                previous_length = len(
                    lines[next_start - 1]
                )

                if (
                    overlap_length + previous_length
                    > self.chunk_overlap
                ):
                    break

                overlap_length += previous_length
                next_start -= 1

            start = max(start + 1, next_start)

        return chunks

    # ------------------------------------------------------
    # PYTHON AST CHUNKING
    # ------------------------------------------------------

    def chunk_python(
        self,
        content,
        project,
        file_path
    ):

        lines = content.splitlines(
            keepends=True
        )

        try:
            tree = ast.parse(content)

        except SyntaxError:

            print(
                f"[CHUNKER] AST parsing failed: "
                f"{file_path}. Using text chunking."
            )

            return self.split_region(
                lines,
                project,
                file_path,
                "python"
            )

        chunks = []
        covered = set()

        def emit_region(
            start,
            end,
            symbol,
            chunk_type
        ):

            if end < start:
                return

            chunks.extend(
                self.split_region(
                    lines=lines[start - 1:end],
                    project=project,
                    file_path=file_path,
                    language="python",
                    start_line=start,
                    symbol=symbol,
                    chunk_type=chunk_type
                )
            )

            covered.update(
                range(start, end + 1)
            )

        def node_start(node):

            decorators = getattr(
                node,
                "decorator_list",
                []
            )

            return min(
                [node.lineno]
                + [
                    decorator.lineno
                    for decorator in decorators
                ]
            )

        def process_node(node, scope=""):

            if isinstance(node, ast.ClassDef):

                qualified_name = (
                    f"{scope}.{node.name}"
                    if scope
                    else node.name
                )

                members = [
                    child
                    for child in node.body
                    if isinstance(
                        child,
                        (
                            ast.FunctionDef,
                            ast.AsyncFunctionDef,
                            ast.ClassDef
                        )
                    )
                ]

                cursor = node_start(node)

                for member in members:

                    member_start = node_start(
                        member
                    )

                    # Preserve class declarations,
                    # docstrings and class attributes.
                    emit_region(
                        cursor,
                        member_start - 1,
                        qualified_name,
                        "class_context"
                    )

                    process_node(
                        member,
                        qualified_name
                    )

                    cursor = (
                        member.end_lineno + 1
                    )

                emit_region(
                    cursor,
                    node.end_lineno,
                    qualified_name,
                    "class_context"
                )

            elif isinstance(
                node,
                (
                    ast.FunctionDef,
                    ast.AsyncFunctionDef
                )
            ):

                qualified_name = (
                    f"{scope}.{node.name}"
                    if scope
                    else node.name
                )

                chunk_type = (
                    "method"
                    if scope
                    else "function"
                )

                if isinstance(
                    node,
                    ast.AsyncFunctionDef
                ):
                    chunk_type = (
                        f"async_{chunk_type}"
                    )

                emit_region(
                    node_start(node),
                    node.end_lineno,
                    qualified_name,
                    chunk_type
                )

        # Process top-level functions and classes.
        for node in tree.body:

            process_node(node)

        # Preserve module-level imports, constants,
        # assignments and executable statements.
        cursor = 1

        while cursor <= len(lines):

            if cursor in covered:

                cursor += 1
                continue

            start = cursor

            while (
                cursor <= len(lines)
                and cursor not in covered
            ):
                cursor += 1

            emit_region(
                start,
                cursor - 1,
                "",
                "module_context"
            )

        return sorted(
            chunks,
            key=lambda chunk: (
                chunk["start_line"],
                chunk["end_line"]
            )
        )

    # ------------------------------------------------------
    # CHUNK SOURCE FILE
    # ------------------------------------------------------

    def chunk_file(
        self,
        file_path,
        project_root,
        project
    ):

        original = Path(file_path)

        root = Path(project_root).resolve()

        path = original.resolve()

        try:
            relative = path.relative_to(root)

        except ValueError:

            raise ValueError(
                "Source file is outside project root."
            )

        if original.is_symlink():
            return []

        if any(
            part.casefold() in self.excluded
            or part.startswith(".")
            for part in relative.parts[:-1]
        ):
            return []

        if not self.is_supported(path):
            return []

        content = path.read_text(
            encoding="utf-8",
            errors="replace"
        )

        if not content.strip():
            return []

        relative_path = relative.as_posix()

        language = LANGUAGES.get(
            path.suffix.lower(),
            "text"
        )

        if language == "python":

            return self.chunk_python(
                content,
                project,
                relative_path
            )

        return self.split_region(
            lines=content.splitlines(
                keepends=True
            ),
            project=project,
            file_path=relative_path,
            language=language
        )


# ==========================================================
# GLOBAL CHUNKER
# ==========================================================

code_chunker = CodeChunker()
