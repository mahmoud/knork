#!/usr/bin/env python3
"""Coupling recipe: the facts `knork coupling` judges, for a package locked
in poetry.lock, uv.lock or package-lock.json.

    coupling.py --package <ecosystem>:<name> [--module M] [--root P] [--lock P] [--offline]

Is the upstream a library the application calls, or an ecosystem it lives
in? This prints: the locked version; the other locked packages that depend
on it (co-dependents); the first-party files that import it; and, for a
Python application, how often its code subclasses or decorates with the
upstream (inversion) and which other files carry its types in their
annotations (type leak). For a JavaScript package only the importers are
found, by a text search: write a parser-based tool for more.

For each co-dependent it adds what choosing a way out takes: its version,
its constraint on the upstream, the application's own declared dependencies
that bring it in (`via`; for poetry.lock they are read from the
pyproject.toml beside it), the first-party files that import it (null when
no import matches the package's name: the module may be called something
else), and, from PyPI or npm, the newest final release (`latest`) and the
first release of the unbroken run up to it that no longer requires the
upstream (`free_since`). `--offline` leaves out those two and deps.dev's
count of dependents. Standard library only; needs `_pyscan.py` beside it."""

import argparse
import ast
import json
import os
import re
import sys
import tomllib
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from _pyscan import Bindings, chain, is_test_file, parse, resolve, walk

LOCKFILES = {"poetry.lock": "pypi", "uv.lock": "pypi", "package-lock.json": "npm"}
JS_SUFFIXES = (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".svelte", ".vue")
FIRST_PARTY = {"editable", "virtual", "directory"}  # uv.lock lists the project itself
EXTRA = re.compile(r"""extra\s*==\s*["']([^"']+)["']""")
REQUIREMENT = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)\s*(?:\[([^\]]*)\])?\s*([^;]*)")
FINAL = re.compile(r"^(?:(\d+)!)?(\d+(?:\.\d+)*)(?:\.post(\d+))?$")


def norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def find_lock(root: str, eco: str, given: str | None) -> str:
    if given:
        if not os.path.exists(given):
            sys.exit(f"{given}: no such lockfile")
        return given
    names = [name for name, lock_eco in LOCKFILES.items() if lock_eco == eco.lower()]
    found = [path for name in names if os.path.exists(path := os.path.normpath(os.path.join(root, name)))]
    if not found:
        sys.exit(f"no lockfile in {root} (looked for {', '.join(names or LOCKFILES)}); pass --lock")
    if len(found) > 1:
        sys.exit(f"{' and '.join(found)}: two lockfiles, and they may differ; pass --lock with the one that is installed")
    return found[0]


# --- the lock's dependency graph ----------------------------------------
# A package is {"name", "version", "edges"}; an edge is (dependency's normal
# name, constraint or None, the extras that switch it on or None, the extras
# it asks for).

def requirement(text: str) -> tuple[str, set[str], str]:
    """(name, extras, constraint) of a PEP 508 string, markers dropped."""
    m = REQUIREMENT.match(text)
    if not m:
        return "", set(), ""
    return m[1], {norm(e) for e in (m[2] or "").split(",") if e.strip()}, m[3].strip().strip("()").strip()


def _declared(name: str, extras, constraint: str) -> str:
    asked = f"[{','.join(sorted(extras))}]" if extras else ""
    return f"{name}{asked} {constraint}".strip()


def _table_deps(table: dict):
    """(name, constraint, optional, markers, extras) for each entry of a
    Poetry dependency table."""
    for name, given in table.items():
        for spec in given if isinstance(given, list) else [given]:
            spec = spec if isinstance(spec, dict) else {"version": spec}
            yield (
                name, spec.get("version") or "", bool(spec.get("optional")), spec.get("markers", ""),
                {norm(e) for e in spec.get("extras", [])},
            )


def pyproject_deps(path: str) -> dict[str, tuple[str, set[str]]]:
    """What a pyproject.toml declares: normal name -> (as declared, extras)."""
    try:
        with open(path, "rb") as f:
            doc = tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError):
        return {}
    out: dict[str, tuple[str, set[str]]] = {}
    project = doc.get("project", {})
    lists = [project.get("dependencies", []), *project.get("optional-dependencies", {}).values()]
    lists += doc.get("dependency-groups", {}).values()
    for text in (t for deps in lists for t in deps if isinstance(t, str)):
        name, extras, constraint = requirement(text)
        out[norm(name)] = (_declared(name, extras, constraint), extras)
    poetry = doc.get("tool", {}).get("poetry", {})
    tables = [poetry.get("dependencies", {}), poetry.get("dev-dependencies", {})]
    tables += [group.get("dependencies", {}) for group in poetry.get("group", {}).values()]
    for table in tables:
        for name, constraint, _, _, extras in _table_deps(table):
            if name != "python":
                out[norm(name)] = (_declared(name, extras, constraint), extras)
    return out


def _poetry_graph(path: str, manifest: bool):
    with open(path, "rb") as f:
        packages = tomllib.load(f).get("package", [])
    out = []
    for pkg in packages:
        edges = [
            (norm(dep), constraint or None, {norm(e) for e in EXTRA.findall(markers)} if optional else None, extras)
            for dep, constraint, optional, markers, extras in _table_deps(pkg.get("dependencies", {}))
        ]
        out.append({"name": pkg["name"], "version": pkg.get("version"), "edges": edges})
    # poetry.lock does not say which packages the application itself asked for
    beside = os.path.join(os.path.dirname(path), "pyproject.toml")
    return out, pyproject_deps(beside) if manifest else {}


def _uv_graph(path: str):
    with open(path, "rb") as f:
        packages = tomllib.load(f).get("package", [])
    out, direct = [], {}
    for pkg in packages:
        optional, dev = pkg.get("optional-dependencies", {}), pkg.get("dev-dependencies", {})
        if pkg.get("source", {}).keys() & FIRST_PARTY:
            for dep in [d for deps in (pkg.get("dependencies", []), *optional.values(), *dev.values()) for d in deps]:
                direct.setdefault(norm(dep["name"]), (dep["name"], set()))[1].update(map(norm, dep.get("extra", [])))
            meta = pkg.get("metadata", {})
            for dep in [d for deps in (meta.get("requires-dist", []), *meta.get("requires-dev", {}).values()) for d in deps]:
                extras = {norm(e) for e in dep.get("extras", [])}
                direct[norm(dep["name"])] = (_declared(dep["name"], extras, dep.get("specifier", "")), extras)
            continue
        edges = [(norm(d["name"]), None, None, {norm(e) for e in d.get("extra", [])}) for d in pkg.get("dependencies", [])]
        edges += [
            (norm(d["name"]), None, {norm(extra)}, {norm(e) for e in d.get("extra", [])})
            for extra, deps in optional.items() for d in deps
        ]
        out.append({"name": pkg["name"], "version": pkg.get("version"), "edges": edges})
    return out, direct


def _npm_graph(path: str):
    with open(path, encoding="utf-8") as f:
        packages = json.load(f).get("packages", {})
    out, direct = [], {}
    for key, pkg in packages.items():
        if pkg.get("link"):
            continue
        if "node_modules/" not in key:  # the root project and workspace members
            for table in ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies"):
                for dep, constraint in pkg.get(table, {}).items():
                    direct.setdefault(dep, (_declared(dep, (), constraint), set()))
            continue
        deps = {**pkg.get("peerDependencies", {}), **pkg.get("dependencies", {})}
        out.append({
            "name": key.rsplit("node_modules/", 1)[1], "version": pkg.get("version"),
            "edges": [(dep, constraint, None, set()) for dep, constraint in deps.items()],
        })
    return out, direct


def read_lock(path: str, name: str, manifest: bool = True) -> tuple[str | None, list[dict]]:
    """(the upstream's locked version, the other locked packages that
    require it). ``manifest=False`` reads the lockfile and nothing else, so
    poetry.lock has no ``via`` and no extras the application asked for."""
    npm = os.path.basename(path) == "package-lock.json"
    key = (lambda n: n) if npm else norm
    if npm:
        packages, direct = _npm_graph(path)
    elif os.path.basename(path) == "uv.lock":
        packages, direct = _uv_graph(path)
    else:
        packages, direct = _poetry_graph(path, manifest)

    # an optional dependency counts once something asks for its extra
    asked: dict[str, set[str]] = {dep: set(extras) for dep, (_, extras) in direct.items()}
    changed = True
    while changed:
        changed = False
        for pkg in packages:
            on = asked.get(key(pkg["name"]), set())
            for dep, _, needs, extras in pkg["edges"]:
                if (needs is None or needs & on) and not extras <= asked.setdefault(dep, set()):
                    asked[dep] |= extras
                    changed = True

    want = key(name)
    version, found, parents = None, {}, {}
    for pkg in packages:
        me = key(pkg["name"])
        if me == want:
            version = version or pkg["version"]
        constraints = []
        for dep, constraint, needs, _ in pkg["edges"]:
            if needs is None or needs & asked.get(me, set()):
                parents.setdefault(dep, set()).add(me)
                if dep == want:
                    constraints.append(constraint)
        if constraints and me != want:
            found.setdefault(me, {
                "name": pkg["name"], "version": pkg["version"],
                "requires": " || ".join(dict.fromkeys(c for c in constraints if c)) or None,
                "extras": sorted(asked.get(me, set())),
            })
    for me, dependent in found.items():
        above, queue = {me}, [me]
        while queue:
            for parent in parents.get(queue.pop(), set()) - above:
                above.add(parent)
                queue.append(parent)
        dependent["via"] = sorted(direct[p][0] for p in above if p in direct)
    return version, [found[me] for me in sorted(found)]


# --- releases that no longer require the upstream -----------------------

def _get(url: str, accept: str = "application/json"):
    """The JSON at ``url``; None on any network error."""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"Accept": accept}), timeout=15) as res:
            return json.load(res)
    except (OSError, ValueError):
        return None


def _order(version: str) -> tuple | None:
    """Sort key of a final release; None for a pre-release."""
    m = FINAL.match(version)
    if not m:
        return None
    numbers = [int(n) for n in m[2].split(".")]
    while numbers and numbers[-1] == 0:
        numbers.pop()
    return int(m[1] or 0), numbers, int(m[3] or 0)


def _pypi_requires(doc: dict, upstream: str, extras: set[str]) -> bool:
    """Does this release (PyPI's JSON) require the upstream, with these
    extras asked for? A marker other than an extra counts as required."""
    declared = doc["info"].get("requires_dist")
    if declared is None:
        # no metadata is only "no dependencies" when a wheel was there to read it from
        return not any(f.get("packagetype") == "bdist_wheel" for f in doc.get("urls", []))
    me, on = norm(doc["info"]["name"]), set(extras)
    pending = [(requirement(text), {norm(e) for e in EXTRA.findall(text)}) for text in declared]
    changed = True
    while changed:  # an extra may ask for another: `dspy[litellm]; extra == "all"`
        changed = False
        for (name, more, _), needs in pending:
            if norm(name) == me and (not needs or needs & on) and not more <= on:
                on |= more
                changed = True
    return any(norm(name) == upstream and (not needs or needs & on) for (name, _, _), needs in pending)


def free_since(eco: str, dependent: dict, upstream: str) -> tuple[str | None, str | None]:
    """(newest final release, first release of the unbroken run up to it
    that does not require the upstream). (None, None): not looked up."""
    name, locked = dependent["name"], _order(dependent["version"] or "")
    npm = eco.lower() == "npm"
    if npm:
        doc = _get("https://registry.npmjs.org/" + urllib.parse.quote(name, safe="@"), "application/vnd.npm.install-v1+json")
        versions = list((doc or {}).get("versions", {}))
    else:
        base = "https://pypi.org/pypi/" + urllib.parse.quote(name, safe="")
        doc = _get(base + "/json")
        versions = [v for v, files in (doc or {}).get("releases", {}).items() if files and not all(f["yanked"] for f in files)]
    final = sorted((v for v in versions if _order(v)), key=_order, reverse=True)
    if not final:
        return None, None
    since = None
    for version in final:
        if locked is not None and _order(version) <= locked:
            break
        if npm:
            release = doc["versions"][version]
            required = upstream in release.get("dependencies", {}) or upstream in release.get("peerDependencies", {})
        else:
            release = doc if doc["info"]["version"] == version else _get(f"{base}/{version}/json")
            if release is None:
                return None, None
            required = _pypi_requires(release, norm(upstream), set(dependent["extras"]))
        if required:
            break
        since = version
    return final[0], since


# --- first-party code ---------------------------------------------------

def _js_importers(root: str, names: list[str]) -> dict[str, list[str]]:
    """package name -> the files that import it or a path inside it."""
    pattern = re.compile(r"""(?:from\s+|require\(\s*|import\(\s*|import\s+)['"]([^'"]+)['"]""")
    out: dict[str, list[str]] = {name: [] for name in names}
    for full, rel in walk(root, JS_SUFFIXES):
        try:
            with open(full, encoding="utf-8", errors="replace") as f:
                specifiers = pattern.findall(f.read())
        except OSError:
            continue
        for name in {"/".join(s.split("/")[: 2 if s.startswith("@") else 1]) for s in specifiers}:
            if name in out:
                out[name].append(rel)
    return out


def _imported(tree: ast.Module) -> set[str]:
    """Every dotted module a file imports, and each package above it, as
    normal distribution names: ``google.genai`` is also ``google-genai``."""
    dotted = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            dotted |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            dotted |= {f"{node.module}.{alias.name}" for alias in node.names}
    return {norm(".".join(d.split(".")[:i])) for d in dotted for i in range(1, d.count(".") + 2)}


def _annotation_names(tree: ast.Module) -> set[str]:
    """Every bare name used in an annotation, string annotations included."""
    found: set[str] = set()

    def take(node: ast.AST | None):
        if node is None:
            return
        for sub in ast.walk(node):
            if isinstance(sub, ast.Name):
                found.add(sub.id)
            elif isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                try:
                    take(ast.parse(sub.value, mode="eval").body)
                except SyntaxError:
                    pass

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            take(node.returns)
            a = node.args
            for arg in [*a.posonlyargs, *a.args, *a.kwonlyargs, a.vararg, a.kwarg]:
                if arg is not None:
                    take(arg.annotation)
        elif isinstance(node, ast.AnnAssign):
            take(node.annotation)
    return found


def _first_party_source(rel: str, node: ast.ImportFrom, candidates: dict[str, set[str]]) -> set[str]:
    """The names an importer file exports from the upstream, if this
    ``from X import ...`` reads that file."""
    if node.level:
        base = rel.split("/")[:-1]
        base = base[: len(base) - (node.level - 1)] if node.level > 1 else base
        target = "/".join([*base, *(node.module.split(".") if node.module else [])])
        matches = [p for p in candidates if p in (target + ".py", target + "/__init__.py")]
    else:
        target = (node.module or "").replace(".", "/")
        matches = [
            p for p in candidates
            if p in (target + ".py", target + "/__init__.py")
            or p.endswith(("/" + target + ".py", "/" + target + "/__init__.py"))
        ]
    out: set[str] = set()
    for p in matches:
        out |= candidates[p]
    return out


def python_signals(root: str, module: str, dependents: list[str]) -> tuple[dict, dict[str, list[str]]]:
    """(the upstream's signals, co-dependent -> the files that import it)."""
    importers, test_importers, sites = [], [], []
    used_by: dict[str, list[str]] = {name: [] for name in dependents}
    exports: dict[str, set[str]] = {}  # importer file -> names it binds from the upstream
    others = []
    for full, rel in walk(root, (".py",)):
        tree = parse(full)
        if tree is None:
            continue
        if used_by:
            imported = _imported(tree)
            for name, files in used_by.items():
                if norm(name) in imported:
                    files.append(rel)
        b = Bindings(module)
        b.visit(tree)
        if not b.names:
            others.append((rel, tree))
            continue
        importers.append(rel)
        if is_test_file(rel):
            test_importers.append(rel)
        exported = set(b.from_names)
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                for base in node.bases:
                    if resolve(base, b.names):
                        sites.append({
                            "path": rel, "line": node.lineno, "kind": "subclass",
                            "name": node.name, "of": ".".join(chain(base)),
                        })
            if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                for dec in node.decorator_list:
                    target = dec.func if isinstance(dec, ast.Call) else dec
                    if resolve(target, b.names):
                        sites.append({
                            "path": rel, "line": dec.lineno, "kind": "decorator",
                            "name": node.name, "of": ".".join(chain(target)),
                        })
        for node in tree.body:  # module-level aliases: Response = litellm.ModelResponse
            if isinstance(node, ast.Assign) and resolve(node.value, b.names):
                exported |= {t.id for t in node.targets if isinstance(t, ast.Name)}
        exports[rel] = exported
    leaks = []
    for rel, tree in others:
        borrowed: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                available = _first_party_source(rel, node, exports)
                borrowed |= {a.asname or a.name for a in node.names if a.name in available}
        if borrowed and borrowed & _annotation_names(tree):
            leaks.append(rel)
    return {
        "importers": importers, "test_importers": test_importers,
        "inversion": len(sites), "inversion_sites": sites, "type_leak": leaks,
    }, used_by


def dependents_global(eco: str, name: str, version: str | None) -> int | None:
    """deps.dev's count of packages that depend on this version."""
    if not version:
        return None
    doc = _get(
        "https://api.deps.dev/v3alpha/systems/" + urllib.parse.quote(eco.lower(), safe="")
        + "/packages/" + urllib.parse.quote(name, safe="")
        + "/versions/" + urllib.parse.quote(version, safe="") + ":dependents"
    )
    return (doc or {}).get("dependentCount")


def facts(package: str, root: str, lock: str | None, module: str | None, offline: bool) -> dict:
    """The coupling facts. File paths are relative to ``root``."""
    if ":" not in package:
        sys.exit(f"--package is \"{package}\"; expected <ecosystem>:<name>, e.g. PyPI:litellm")
    eco, name = package.split(":", 1)
    lock_path = find_lock(root, eco, lock)
    version, dependents = read_lock(lock_path, name)
    if version is None:
        sys.exit(f"{name} is not in {lock_path}")
    names = [d["name"] for d in dependents]
    if eco.lower() == "pypi":
        signals, used_by = python_signals(root, module or name.replace("-", "_"), names)
        # no match may only mean the module has another name than the package
        used_by = {d: files or None for d, files in used_by.items()}
    else:
        used_by = _js_importers(root, [name, *names])
        importers = used_by[name]
        signals = {
            "importers": importers, "test_importers": [p for p in importers if is_test_file(p)],
            "inversion": None, "inversion_sites": [], "type_leak": None,
        }
    if offline:
        releases = [(None, None)] * len(dependents)
    else:
        with ThreadPoolExecutor(8) as pool:
            releases = list(pool.map(lambda d: free_since(eco, d, name), dependents))
    out = {
        "package": package,
        "version": version,
        "lock": lock_path,
        "co_dependents": [
            {
                "name": d["name"], "plugin_like": norm(d["name"]).startswith(norm(name) + "-"),
                "version": d["version"], "requires": d["requires"], "via": d["via"],
                "importers": used_by[d["name"]], "latest": latest, "free_since": since,
            }
            for d, (latest, since) in zip(dependents, releases)
        ],
        **signals,
    }
    out["dependents_global"] = None if offline else dependents_global(eco, name, version)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--package", required=True, metavar="ECOSYSTEM:NAME", help="e.g. PyPI:litellm, npm:react")
    ap.add_argument("--module", help="Python import name; default: the package name with - as _")
    ap.add_argument("--root", default=".", help="where the application's code is; default: .")
    ap.add_argument("--lock", help="lockfile; default: the one in root (poetry.lock or uv.lock; package-lock.json)")
    ap.add_argument("--offline", action="store_true", help="ask neither deps.dev nor the package registry")
    args = ap.parse_args(argv)
    json.dump(facts(args.package, args.root, args.lock, args.module, args.offline), sys.stdout, indent=2)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
