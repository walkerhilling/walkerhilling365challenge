"""Machine-readable model settings used by the simulator.

SHA256 identifies the declaration for run records.
"""
import copy
import hashlib
import json
from pathlib import Path

PATH = Path(__file__).with_name("declared_assumptions.json")


def digest(raw):
    # A Windows checkout (CRLF) of the same declaration must give the same hash.
    return hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest()


def load(raw):
    entries = json.loads(raw)["entries"]
    by_id = {e["id"]: e for e in entries}
    if len(by_id) != len(entries):
        raise ValueError("DECLARED_ASSUMPTION_DUPLICATE_ID")
    return by_id


_RAW = PATH.read_bytes()
SHA256 = digest(_RAW)
ENTRIES = load(_RAW)


def value(name):
    """An undeclared name raises KeyError; there is no fallback default."""
    return copy.deepcopy(ENTRIES[name]["value"])
