"""Shared by the Python recipes: walking first-party files, and resolving
the names a file binds to an upstream module. Standard library only; copy
it into ``tools/`` beside the recipe that imports it."""

import ast
import os

SKIP_DIRS = {
    "node_modules", "site-packages", "__pycache__", "venv", "env", "dist", "build", "vendor",
}


def walk(root: str, suffixes: tuple[str, ...]):
    """First-party files under root, as (absolute, root-relative) paths."""
    for base, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in SKIP_DIRS)
        for name in sorted(files):
            if name.endswith(suffixes):
                full = os.path.join(base, name)
                yield full, os.path.relpath(full, root).replace(os.sep, "/")


def is_test_file(rel: str) -> bool:
    name = rel.rsplit("/", 1)[-1]
    stem = name.split(".")[0]
    parts = rel.split("/")[:-1]
    return (
        stem.startswith("test_") or stem.endswith("_test") or stem == "conftest"
        or ".test." in name or ".spec." in name
        or any(p in ("tests", "test", "__tests__") for p in parts)
    )


def parse(full: str) -> ast.Module | None:
    try:
        with open(full, "rb") as f:
            return ast.parse(f.read(), filename=full)
    except (SyntaxError, ValueError, OSError):
        return None


def _under(name: str, module: str) -> bool:
    return name == module or name.startswith(module + ".")


class Bindings(ast.NodeVisitor):
    """The local names a file binds to the upstream module: name -> dotted
    upstream path. ``submodules`` collects every dotted module path the
    file's import statements name."""

    def __init__(self, module: str):
        self.module = module
        self.names: dict[str, str] = {}
        self.from_names: set[str] = set()
        self.from_lines: list[tuple[str, int]] = []  # (dotted upstream name, line) per from-import
        self.submodules: set[str] = {module}

    def visit_Import(self, node: ast.Import):
        for alias in node.names:
            if not _under(alias.name, self.module):
                continue
            self._submodule(alias.name)
            if alias.asname:
                self.names[alias.asname] = alias.name
            else:
                top = self.module.split(".")[0]
                self.names[top] = top

    def visit_ImportFrom(self, node: ast.ImportFrom):
        if node.level or not node.module:
            return
        if _under(node.module, self.module):
            self._submodule(node.module)
            for alias in node.names:
                if alias.name != "*":
                    self.names[alias.asname or alias.name] = f"{node.module}.{alias.name}"
                    self.from_names.add(alias.asname or alias.name)
                    self.from_lines.append((f"{node.module}.{alias.name}", node.lineno))
        elif _under(self.module, node.module):  # from google import genai
            for alias in node.names:
                if _under(f"{node.module}.{alias.name}", self.module):
                    self.names[alias.asname or alias.name] = f"{node.module}.{alias.name}"

    def _submodule(self, dotted: str):
        parts = dotted.split(".")
        for i in range(1, len(parts) + 1):
            self.submodules.add(".".join(parts[:i]))


def chain(node: ast.AST) -> list[str] | None:
    """``a.b.c`` as ['a', 'b', 'c']; None for anything else."""
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if not isinstance(node, ast.Name):
        return None
    parts.append(node.id)
    return parts[::-1]


def resolve(node: ast.AST, names: dict[str, str]) -> str | None:
    """The dotted upstream path an expression refers to, if it is rooted in
    a name bound to the upstream."""
    parts = chain(node)
    if not parts or parts[0] not in names:
        return None
    return ".".join([names[parts[0]], *parts[1:]])
