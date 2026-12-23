
import ast

from core.developer.codebase_analyzer import (
    get_project_root,
    source_files
)


class SymbolVisitor(ast.NodeVisitor):

    def __init__(self):

        self.symbols = []
        self.scope = []

    def visit_ClassDef(self, node):

        self.symbols.append({
            "type": "class",
            "name": ".".join(
                self.scope + [node.name]
            ),
            "line": node.lineno,
            "docstring": (
                ast.get_docstring(node) or ""
            )[:150]
        })

        self.scope.append(node.name)

        self.generic_visit(node)

        self.scope.pop()

    def visit_FunctionDef(self, node):

        self.symbols.append({
            "type": (
                "async_function"
                if isinstance(node, ast.AsyncFunctionDef)
                else "function"
            ),
            "name": ".".join(
                self.scope + [node.name]
            ),
            "line": node.lineno,
            "parameters": [
                argument.arg
                for argument in (
                    node.args.posonlyargs
                    + node.args.args
                    + node.args.kwonlyargs
                )
            ],
            "docstring": (
                ast.get_docstring(node) or ""
            )[:150]
        })

        self.scope.append(node.name)

        self.generic_visit(node)

        self.scope.pop()

    visit_AsyncFunctionDef = visit_FunctionDef


def list_python_symbols(project, query=""):

    try:

        root = get_project_root(project)

        symbols = []
        syntax_errors = []

        query = query.casefold().strip()

        for path in source_files(root):

            if path.suffix.lower() != ".py":
                continue

            relative_path = (
                path.relative_to(root).as_posix()
            )

            try:

                tree = ast.parse(
                    path.read_text(
                        encoding="utf-8",
                        errors="replace"
                    )
                )

                visitor = SymbolVisitor()

                visitor.visit(tree)

                for symbol in visitor.symbols:

                    if query and query not in (
                        symbol["name"].casefold()
                    ):
                        continue

                    symbol["file"] = relative_path

                    symbols.append(symbol)

                    if len(symbols) >= 60:
                        break

            except SyntaxError as error:

                if len(syntax_errors) < 10:

                    syntax_errors.append({
                        "file": relative_path,
                        "line": error.lineno,
                        "error": error.msg
                    })

            except OSError:
                continue

            if len(symbols) >= 60:
                break

        return {
            "success": True,
            "project": root.name,
            "total_symbols": len(symbols),
            "truncated": len(symbols) >= 60,
            "symbols": symbols,
            "syntax_errors": syntax_errors
        }

    except Exception as error:

        return {
            "success": False,
            "error": str(error)
        }
