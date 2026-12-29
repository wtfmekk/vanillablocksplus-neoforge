"""Shared invariants for the Vanilla+ Blocks 2.1.0 parity tools. Python 3.10+."""

import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
UPSTREAM = ROOT / "reference/upstream"
RELEASE_DIR = ROOT / "reference/release"
RELEASE = RELEASE_DIR / "vanillablocksplus-2.1.0.jar"
SOURCE = UPSTREAM / "src/main"
JAVA_ROOT = Path("net/fellter/vanillablocksplus")
COMMIT = "5e2ed75b9176745abc337834a3c69971212fcac9"
NAMESPACE = "vanillablocksplus:"
HASHES = {
    "blocks": "d8e30d289f7edb8d1c6f248ceb5e6ad70f52449ff40769873773edd2b6ddb2ea",
    "items": "54f8c3b85b889d230446c60679570a7e712b0bfe9d76e71c5f3efaefe48befb1",
}
EXPECTED = HERE / "expected.json"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def id_bytes(ids):
    return "".join(key + "\n" for key in sorted(set(ids))).encode("ascii")


def unique_pairs(pairs):
    obj = {}
    for key, value in pairs:
        require(key not in obj, f"Duplicate JSON key {key!r}")
        obj[key] = value
    return obj


def read_json(path):
    with path.open(encoding="utf-8") as file:
        return json.load(file, object_pairs_hook=unique_pairs)


def json_bytes(obj, compact=False):
    options = {"separators": (",", ":")} if compact else {"indent": 2}
    return (json.dumps(obj, sort_keys=True, ensure_ascii=False, allow_nan=False, **options) + "\n").encode("utf-8")


def save_or_check(path, data, write):
    if not write:
        require(path.read_bytes() == data, f"{path} differs from pinned source evidence")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
