"""Advisories for an upstream's package, from OSV. The watch continues
after the package is gone from the application's dependencies."""

import json
import urllib.request

from knork.state import Lib

OSV_QUERY = "https://api.osv.dev/v1/query"


class AdvisoryError(Exception):
    pass


def query(ecosystem: str, name: str, version: str | None = None) -> list[dict]:
    """Every OSV record for a package (for one version of it when given)."""
    body: dict = {"package": {"name": name, "ecosystem": ecosystem}}
    if version:
        body["version"] = version
    vulns: list[dict] = []
    while True:
        req = urllib.request.Request(
            OSV_QUERY, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as res:
                page = json.load(res)
        except (OSError, ValueError) as e:
            raise AdvisoryError(f"OSV query for {ecosystem}:{name} failed: {e}") from None
        vulns += page.get("vulns", [])
        if not page.get("next_page_token"):
            return vulns
        body["page_token"] = page["next_page_token"]


def pending(lib: Lib) -> dict:
    """Advisories per upstream package that the ledger has no line for."""
    c, lock = lib.contract, lib.lock()
    known = lib.ledger_ids()
    out = {"packages": [], "count": 0}
    for up in c["upstream"]:
        if not up.get("package"):
            continue
        eco, name = up["package"].split(":", 1)
        tag = lock["upstream"].get(up["id"], {}).get("pin_tag", "")
        version = tag.lstrip("vV") or None
        affecting = {v["id"] for v in query(eco, name, version)} if version else None
        rows = []
        for v in sorted(query(eco, name), key=lambda v: v.get("published", "")):
            aliases = v.get("aliases", [])
            if v["id"] in known or known.intersection(aliases):
                continue
            rows.append({
                "id": v["id"], "aliases": aliases,
                "summary": v.get("summary") or v.get("details", "").strip().split("\n")[0][:200],
                "published": v.get("published", "")[:10],
                "affects_pin": None if affecting is None else v["id"] in affecting,
                "url": f"https://osv.dev/vulnerability/{v['id']}",
            })
        out["packages"].append({"package": up["package"], "upstream": up["id"], "pin_version": version, "advisories": rows})
        out["count"] += len(rows)
    return out
