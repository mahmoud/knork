"""Advisories from OSV, replayed from one recorded exchange.

Re-record with KNORK_RECORD=once after deleting the cassette. The recorded
response bodies have each advisory's long `affected` list dropped; nothing
in knork reads it."""

import json
import os
from pathlib import Path

import vcr

from conftest import EXAMPLE

from knork import advisories
from knork.state import Lib

CASSETTE = Path(__file__).parent / "cassettes" / "osv_litellm.yaml"


def _slim(response):
    body = json.loads(response["body"]["string"])
    for vuln in body.get("vulns", []):
        vuln.pop("affected", None)
        vuln.pop("database_specific", None)
    response["body"]["string"] = json.dumps(body).encode()
    response["headers"].pop("Content-Length", None)
    return response


osv = vcr.VCR(
    record_mode=os.environ.get("KNORK_RECORD", "none"),
    match_on=["method", "scheme", "host", "port", "path", "query", "body"],
    decode_compressed_response=True,
    before_record_response=_slim,
)


def test_advisories_not_yet_in_the_ledger(example):
    with osv.use_cassette(str(CASSETTE)) as tape:
        doc = advisories.pending(Lib(str(example)))
        # one query for everything, one for the pinned version
        assert tape.play_count == 2 or tape.dirty
    package = doc["packages"][0]
    assert package["package"] == "PyPI:litellm" and package["pin_version"] == "1.113.3"
    assert doc["count"] == len(package["advisories"]) >= 85
    ids = {a["id"] for a in package["advisories"]}
    first = package["advisories"][0]
    assert first["url"] == "https://osv.dev/vulnerability/" + first["id"]
    assert all(a["affects_pin"] in (True, False) for a in package["advisories"])
    assert [a["published"] for a in package["advisories"]] == sorted(a["published"] for a in package["advisories"])

    # a ledger line for one advisory also settles the records that alias it
    known = next(a for a in package["advisories"] if a["aliases"])
    (example / "ledger.jsonl").write_text(json.dumps({
        "id": known["id"], "upstream": "litellm", "seen": "2026-12-17", "class": "security",
        "capability": None, "cites": [], "maturity": None, "verdict": "not_applicable", "action": None,
        "local_commit": None, "divergence": None, "brief": None,
        "vex": {"status": "not_affected", "justification": "component_not_present"},
        "recheck_after": None, "note": "",
    }) + "\n")
    with osv.use_cassette(str(CASSETTE)):
        again = advisories.pending(Lib(str(example)))
    left = {a["id"] for a in again["packages"][0]["advisories"]}
    gone = ids - left
    assert known["id"] in gone
    assert all(known["id"] in ([a["id"]] + a["aliases"]) for a in package["advisories"] if a["id"] in gone)
    assert len(gone) >= 2
