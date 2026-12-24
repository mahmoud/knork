#!/usr/bin/env python3
"""Inventory recipe for a Python application: what its first-party code
uses of an upstream module. A static scan (imports, attribute references,
calls with their keyword names) plus, from a coverage report, the upstream
files its tests execute.

    inventory.py --upstream <id>=<module> [--upstream ...] [--root DIR] [--coverage-json FILE]

Run it from the repository root. It prints the one JSON object `knork
inventory` reads; paths are relative to the current directory. The coverage
report is `coverage json` output from the application's tests run under
`coverage run --source=<module>`. Standard library only; needs `_pyscan.py`
beside it."""

import argparse
import ast
import json
import os
import sys

from _pyscan import Bindings, _under, is_test_file, parse, resolve, walk


class _Uses(ast.NodeVisitor):
    def __init__(self, path: str, bindings: Bindings, submodules: set[str], symbols: dict):
        self.path = path
        self.b = bindings
        self.submodules = submodules
        self.symbols = symbols

    def _symbol(self, dotted: str) -> tuple[str | None, bool]:
        """(symbol, exact): the symbol is the first name past the longest
        known module prefix; exact is False when the expression reaches on
        into a member of it (``litellm.model_cost.get``)."""
        if not _under(dotted, self.b.module):
            return None, False
        parts = dotted.split(".")
        n = len(parts)
        while n > 0 and ".".join(parts[:n]) not in self.submodules:
            n -= 1
        if n == 0 or n == len(parts):
            return None, False  # the module itself
        prefix = len(self.b.module.split("."))
        return ".".join(parts[prefix:n + 1]), n + 1 == len(parts)

    def _record(self, kind: str, symbol: str, site: dict):
        entry = self.symbols.setdefault(symbol, {"calls": [], "refs": []})
        entry[kind].append(site)

    def visit_Call(self, node: ast.Call):
        dotted = resolve(node.func, self.b.names)
        symbol, exact = self._symbol(dotted) if dotted else (None, False)
        if symbol and exact:
            self._record("calls", symbol, {
                "path": self.path, "line": node.lineno,
                "args": [kw.arg for kw in node.keywords if kw.arg],
                "spread": any(kw.arg is None for kw in node.keywords),
            })
        else:
            self.visit(node.func)
        for arg in node.args:
            self.visit(arg)
        for kw in node.keywords:
            self.visit(kw.value)

    def _ref(self, node: ast.AST) -> bool:
        dotted = resolve(node, self.b.names)
        symbol, _ = self._symbol(dotted) if dotted else (None, False)
        if symbol:
            self._record("refs", symbol, {"path": self.path, "line": node.lineno})
        return bool(symbol)

    def visit_Attribute(self, node: ast.Attribute):
        if not self._ref(node):
            self.generic_visit(node)

    def visit_Name(self, node: ast.Name):
        if isinstance(node.ctx, ast.Load):
            self._ref(node)


def executed(coverage_json: str, module: str) -> dict[str, int]:
    """Upstream files with at least one executed line, from ``coverage json``
    output: path from the package directory -> executed lines."""
    with open(coverage_json, encoding="utf-8") as f:
        report = json.load(f)
    top = module.split(".")[0]
    prefix = module.replace(".", "/") + "/"
    files: dict[str, int] = {}
    for path, entry in report.get("files", {}).items():
        parts = path.replace("\\", "/").split("/")
        dirs = parts[:-1]
        lines = len(entry.get("executed_lines", []))
        if top not in dirs or not lines:
            continue
        key = "/".join(parts[len(dirs) - 1 - dirs[::-1].index(top):])
        if key.startswith(prefix):
            files[key] = lines
    return dict(sorted(files.items()))


def scan(root: str, upstreams: list[tuple[str, str]], coverage_json: str | None = None) -> dict:
    """The tool output for these (upstream id, module) pairs."""
    parsed = []
    for full, rel in walk(root, (".py",)):
        tree = parse(full)
        if tree is not None:
            parsed.append((os.path.relpath(full).replace(os.sep, "/"), is_test_file(rel), tree))
    out = {}
    for uid, module in upstreams:
        per_file = []
        submodules = {module}
        for path, is_test, tree in parsed:
            b = Bindings(module)
            b.visit(tree)
            if b.names:
                per_file.append((path, is_test, tree, b))
                submodules |= b.submodules
        symbols: dict[str, dict] = {}
        for path, _, tree, b in per_file:
            uses = _Uses(path, b, submodules, symbols)
            for dotted, line in b.from_lines:  # an imported name counts even when only re-exported
                symbol, _ = uses._symbol(dotted)
                if symbol:
                    uses._record("refs", symbol, {"path": path, "line": line})
            uses.visit(tree)
        for entry in symbols.values():
            for kind in ("calls", "refs"):
                entry[kind].sort(key=lambda s: (s["path"], s["line"]))
        out[uid] = {
            "files": [path for path, _, _, _ in per_file],
            "test_files": [path for path, is_test, _, _ in per_file if is_test],
            "symbols": dict(sorted(symbols.items())),
        }
        if coverage_json:
            out[uid]["executed"] = {"files": executed(coverage_json, module)}
    return {"upstreams": out}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--upstream", action="append", required=True, metavar="ID=MODULE",
                    help="the Contract's upstream id and the module it is imported as; repeatable")
    ap.add_argument("--root", default=".", help="where the application's code is; default: .")
    ap.add_argument("--coverage-json", help="`coverage json` output from the application's tests")
    args = ap.parse_args(argv)
    pairs = []
    for item in args.upstream:
        uid, sep, module = item.partition("=")
        if not sep or not uid or not module:
            ap.error(f"--upstream is \"{item}\"; expected <id>=<module>")
        pairs.append((uid, module))
    json.dump(scan(args.root, pairs, args.coverage_json), sys.stdout, indent=2)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
