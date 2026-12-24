"""One bare partial clone per upstream, under the user's cache directory,
and the queries the commands run against it."""

import datetime
import os
import re
import subprocess
from urllib.parse import urlsplit

_PRERELEASE = ("nightly", "rc", "dev", "alpha", "beta")
_FOLLOWUP = re.compile(r"\b(fix|revert|regress|hotfix)", re.I)
_PR = re.compile(r"\(#(\d+)\)\s*$")
_REVERTS = re.compile(r"This reverts commit ([0-9a-f]{7,40})")
_SEP, _FIELD = "\x1e", "\x1f"


class GitError(Exception):
    pass


def cache_root() -> str:
    base = os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache")
    return os.path.join(base, "knork", "git")


def cache_path(url: str) -> str:
    """``<cache>/knork/git/<host>/<owner>/<repo>.git``."""
    parts = urlsplit(url)
    if not parts.scheme and ":" in url and "@" in url.split(":")[0]:  # git@host:owner/repo
        host, _, path = url.split("@", 1)[1].partition(":")
    else:
        host, path = parts.netloc or "local", parts.path
    path = path.strip("/").removesuffix(".git")
    return os.path.join(cache_root(), host.replace(":", "_"), *path.split("/")) + ".git"


def glob_to_re(glob: str) -> re.Pattern:
    """``*`` stays inside one path segment, ``**`` crosses them, and a
    pattern that names a directory covers everything under it, so
    ``pkg/router*`` matches ``pkg/router.py`` and ``pkg/router_utils/x.py``."""
    out = []
    segments = glob.strip("/").split("/")
    for i, seg in enumerate(segments):
        last = i == len(segments) - 1
        if seg == "**":
            out.append(".*" if last else "(?:.*/)?")
            continue
        piece = "".join(
            "[^/]*" if ch == "*" else "[^/]" if ch == "?" else re.escape(ch)
            for ch in seg
        )
        out.append(piece if last else piece + "/")
    return re.compile("^" + "".join(out) + "(?:/.*)?$")


def pathspecs(globs: list[str], exclude: list[str] = ()) -> list[str]:
    """Git pathspecs with the same meaning as :func:`glob_to_re`."""
    out = []
    for magic, patterns in (("glob", globs), ("glob,exclude", exclude)):
        for g in patterns:
            g = g.strip("/")
            out.append(f":({magic}){g}")
            if not g.endswith("**"):
                out.append(f":({magic}){g}/**")
    return out


def matcher(globs: list[str]):
    patterns = [glob_to_re(g) for g in globs]
    return lambda path: any(p.match(path) for p in patterns)


def is_release(tag: str) -> bool:
    return not any(word in tag.lower() for word in _PRERELEASE)


class Repo:
    def __init__(self, url: str, offline: bool = False):
        self.url = url
        self.offline = offline
        self.path = cache_path(url)
        self._fetched = False

    # --- plumbing -----------------------------------------------------
    def git(self, *args: str, input: str | None = None, check: bool = True, env: dict | None = None) -> str:
        res = subprocess.run(
            ["git", "--git-dir", self.path, *args],
            input=input, capture_output=True, text=True, errors="replace",
            env={**os.environ, **(env or {})},
        )
        if check and res.returncode != 0:
            raise GitError(f"git {' '.join(args[:3])}… failed in {self.path}: {res.stderr.strip()}")
        return res.stdout

    def ensure(self, since: str | None = None, fetch: bool = False) -> "Repo":
        """Clone on first use; ``fetch`` refreshes branches and tags once per
        process. ``since`` (a date) bounds the first clone's history."""
        if not os.path.isdir(self.path):
            if self.offline:
                raise GitError(f"--offline, and {self.url} is not in the cache at {self.path}")
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            base = ["git", "clone", "--quiet", "--bare", "--single-branch", "--filter=blob:none"]
            res = None
            if since:
                res = subprocess.run([*base, f"--shallow-since={since}", self.url, self.path], capture_output=True, text=True)
            if res is None or res.returncode != 0:
                # nothing that recent, or a server without shallow-since: take it all
                res = subprocess.run([*base, self.url, self.path], capture_output=True, text=True)
            if res.returncode != 0:
                raise GitError(f"cannot clone {self.url}: {res.stderr.strip()}")
            branch = self.git("symbolic-ref", "HEAD").strip()
            self.git("config", "remote.origin.fetch", f"+{branch}:{branch}")
            fetch = True
        if fetch and not self.offline and not self._fetched:
            self.git("fetch", "--quiet", "--tags", "--force", "origin")
            self._fetched = True
        return self

    def resolve(self, ref: str) -> str:
        """A full sha for a tag, branch or sha. Reaches past a shallow
        boundary, and fetches, before giving up."""
        for attempt in ("local", "fetch", "unshallow"):
            out = self.git("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}", check=False).strip()
            if out:
                return out
            if self.offline:
                break
            if attempt == "local":
                self.ensure(fetch=True)
            elif attempt == "fetch" and os.path.exists(os.path.join(self.path, "shallow")):
                self.git("fetch", "--quiet", "--unshallow", "--tags", "origin", check=False)
        raise GitError(f"{ref}: no such commit in {self.url}")

    def head(self) -> str:
        return self.git("rev-parse", "HEAD").strip()

    def commit_date(self, sha: str) -> str:
        return self.git("log", "-1", "--format=%cs", sha).strip()

    def count(self, rng: str, paths: list[str] = (), since: str | None = None) -> int:
        args = ["rev-list", "--count", "--no-merges", rng]
        if since:
            args.append(f"--since={since}")
        return int(self.git(*args, "--", *paths).strip() or 0)

    def dated(self, rng: str, paths: list[str], since: str) -> list[tuple[str, str]]:
        """(commit date, author email) of each commit touching ``paths``."""
        out = self.git("log", "--no-merges", "--format=%cs %ae", f"--since={since}", rng, "--", *paths)
        return [tuple(line.split(" ", 1)) for line in out.splitlines() if line]

    def files(self, sha: str, globs: list[str]) -> list[tuple[str, str]]:
        """(path, blob sha) of the files under ``globs`` at a commit."""
        if not globs:
            return []
        out = self.git("ls-tree", "-r", "--format=%(objectname) %(path)", sha)
        match = matcher(globs)
        found = []
        for line in out.splitlines():
            oid, _, path = line.partition(" ")
            if match(path):
                found.append((path, oid))
        return found

    def blob_id(self, sha: str, path: str) -> str | None:
        return self.git("rev-parse", "--verify", "--quiet", f"{sha}:{path}", check=False).strip() or None

    def read(self, sha: str, path: str) -> bytes:
        # offline, a blob the partial clone lacks is an error, not a fetch
        env = {**os.environ, **({"GIT_NO_LAZY_FETCH": "1"} if self.offline else {})}
        res = subprocess.run(["git", "--git-dir", self.path, "show", f"{sha}:{path}"], capture_output=True, env=env)
        if res.returncode != 0:
            raise GitError(f"{path} is not in {self.url} at {sha[:12]}")
        return res.stdout

    def prefetch(self, oids: list[str]):
        """Fetch the missing blobs among ``oids`` in one request (a partial
        clone would otherwise fetch them one by one on first read)."""
        if not oids or self.offline:
            return
        out = self.git(
            "cat-file", "--batch-check=%(objectname) %(objecttype)", input="\n".join(oids) + "\n",
            env={"GIT_NO_LAZY_FETCH": "1"},
        )
        missing = [line.split()[0] for line in out.splitlines() if line.endswith(" missing")]
        if missing:
            self.git(
                "-c", "fetch.negotiationAlgorithm=noop", "fetch", "origin", "--no-tags",
                "--no-write-fetch-head", "--recurse-submodules=no", "--filter=blob:none", "--stdin",
                input="\n".join(missing) + "\n", check=False,
            )

    # --- history ------------------------------------------------------
    def log(self, rng: str, paths: list[str] = ()) -> list[dict]:
        """Commits in a range, oldest first, each with the files it touched
        (limited to ``paths``). Renames are not followed: that would fetch
        blobs."""
        fmt = _SEP + _FIELD.join(("%H", "%cs", "%s", "%b")) + _FIELD
        out = self.git("log", "--no-merges", "--reverse", "--no-renames", "--name-only", f"--format={fmt}", rng, "--", *paths)
        commits = []
        for record in out.split(_SEP)[1:]:
            sha, date, subject, body, files = record.split(_FIELD)
            commits.append({
                "sha": sha, "date": date, "subject": subject, "body": body,
                "files": [f for f in files.splitlines() if f],
            })
        return commits

    def release_tags(self, pattern: str = "v*") -> list[dict]:
        """Release tags (no nightly, rc, dev, alpha or beta), oldest first."""
        out = self.git(
            "for-each-ref", "--sort=creatordate",
            "--format=%(refname:short)" + _FIELD + "%(creatordate:short)", f"refs/tags/{pattern}",
        )
        tags = []
        for line in out.splitlines():
            name, _, date = line.partition(_FIELD)
            if is_release(name):
                tags.append({"tag": name, "date": date})
        return tags

    def tag_at(self, sha: str, pattern: str = "v*") -> str:
        """The release tag that points at a commit, else the nearest one
        behind it, else ''."""
        exact = [t for t in self.git("tag", "--points-at", sha, "--list", pattern).split() if is_release(t)]
        if exact:
            return exact[0]
        return self.git("describe", "--tags", "--abbrev=0", "--match", pattern, sha, check=False).strip()

    def maturity(self, pin: str, target: str, commits: list[dict], pattern: str = "v*") -> None:
        """Adds ``maturity`` to each commit of ``pin..target`` in place."""
        today = datetime.date.today()
        wanted = {c["sha"] for c in commits}
        contained: dict[str, list[str]] = {sha: [] for sha in wanted}
        if wanted:
            pin_date = self.commit_date(pin)
            for tag in self.release_tags(pattern):
                if tag["date"] < pin_date:
                    continue
                reach = self.git("rev-list", f"{pin}..{tag['tag']}", check=False).split()
                for sha in wanted.intersection(reach):
                    contained[sha].append(tag["date"])
        for i, c in enumerate(commits):
            later = commits[i + 1:]
            files = set(c["files"])
            dates = contained[c["sha"]]
            first = datetime.date.fromisoformat(dates[0]) if dates else None
            c["maturity"] = {
                "age_days": (today - first).days if first else 0,
                "releases": len(dates),
                "followups": sum(1 for o in later if _FOLLOWUP.search(o["subject"]) and files.intersection(o["files"])),
                "reverted": any(
                    c["sha"].startswith(m.group(1)) for o in later for m in _REVERTS.finditer(o["body"])
                ),
            }


def commit_id(upstream_id: str, commit: dict) -> tuple[str, int | None]:
    """(ledger id, PR number): ``<upstream>#<pr>`` when the subject ends in
    ``(#N)``, else ``<upstream>@<sha12>``."""
    m = _PR.search(commit["subject"])
    if m:
        return f"{upstream_id}#{m.group(1)}", int(m.group(1))
    return f"{upstream_id}@{commit['sha'][:12]}", None


def since_for(pin_date: str | None) -> str:
    """The first clone reaches 400 days behind the pin: the churn window."""
    base = datetime.date.fromisoformat(pin_date) if pin_date else datetime.date.today() - datetime.timedelta(days=400)
    return (base - datetime.timedelta(days=400)).isoformat()


def open_upstream(up: dict, lock: dict, offline: bool = False, fetch: bool = False) -> Repo:
    pin_date = lock["upstream"].get(up["id"], {}).get("pin_date") or None
    return Repo(up["url"], offline=offline).ensure(since=since_for(pin_date), fetch=fetch)


def pinned(repo: Repo, lock: dict, uid: str) -> str:
    """The upstream's pin as a full sha."""
    pin = lock["upstream"].get(uid, {}).get("pin")
    if not pin:
        raise GitError(f"lock.toml has no pin for {uid}; run `knork lock bump --upstream {uid} --to <ref>`")
    return repo.resolve(pin)


def based(repo: Repo, lock: dict, uid: str) -> str:
    """A fork's base as a full sha: the upstream commit its tree started from."""
    base = lock["upstream"].get(uid, {}).get("base")
    if not base:
        raise GitError(
            f"lock.toml has no base for {uid}; run `knork lock bump --upstream {uid} --to <ref> --base <fork point>`"
        )
    return repo.resolve(base)
