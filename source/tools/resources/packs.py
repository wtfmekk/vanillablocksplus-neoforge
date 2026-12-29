"""Read immutable resource inputs. No downloading, extraction, or game installation required."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PORT = ROOT / "port" if (ROOT / "port").is_dir() else ROOT
TARGET = PORT / "src/main/resources"
VANILLA = ROOT / ".work/vanilla/client.jar"
SOURCE = ROOT / "reference/upstream"
RELEASE = ROOT / "reference/release/vanillablocksplus-2.1.0.jar"
EXPECTED = ROOT / "tools/parity/expected.json"
MOD = "vanillablocksplus"
LANG = f"assets/{MOD}/lang/en_us.json"
VANILLA_SHA1 = "30c73b1c5da787909b2f73340419fdf13b9def88"
RELEASE_SHA512 = (
    "1bb4754fb74713579b660cd0d8960d546cf85960e56cf7c36690091ab82a4e8b"
    "8d1710da1bf366bb02cb94f144a71fb5788260d8878f61d3b8c0a8a8137257c8"
)
Pack = dict[str, bytes]


def require(value, message: str) -> None:
    if not value:
        raise ValueError(message)


def unique_object(pairs):
    out = dict(pairs)
    require(len(out) == len(pairs), "duplicate JSON key")
    return out


def parse(raw: bytes) -> dict:
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object)
    require(isinstance(data, dict), "expected a JSON object")
    return data


def encode(obj: dict) -> bytes:
    return (json.dumps(obj, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def emit(path: Path | None, obj: dict) -> None:
    if path is not None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(encode(obj))


def read_jar(path: Path, digest: str | None = None) -> Pack:
    if digest is not None:
        actual = hashlib.new("sha1" if len(digest) == 40 else "sha512", path.read_bytes()).hexdigest()
        require(actual == digest, f"{path} integrity mismatch: {actual}")
    files = {}
    with ZipFile(path) as archive:
        for part in archive.infolist():
            name = part.filename
            if name.startswith(("assets/", "data/")) and not part.is_dir():
                require(name not in files, f"duplicate file {name}")
                files[name] = archive.read(part)
    return files


def read_folder(path: Path) -> Pack:
    files = {}
    for base in ("assets", "data"):
        for part in sorted((path / base).rglob("*")):
            require(not part.is_symlink(), f"unexpected symlink {part}")
            if part.is_file():
                files[part.relative_to(path).as_posix()] = part.read_bytes()
    return files


def target_files(path: Path) -> Pack:
    """Only compare ordinary resources. NeoForge data maps have a separate generator."""
    files = read_folder(path) if path.is_dir() else read_jar(path)
    return {n: b for n, b in files.items()
            if not (n.startswith("data/") and n.split("/")[2:3] == ["data_maps"])}


def fingerprint(files: Pack) -> str:
    """Path and content hash, independent of the enclosing ZIP, mtimes, or traversal order."""
    digest = hashlib.sha256()
    for name, raw in sorted(files.items()):
        digest.update((hashlib.sha256(raw).hexdigest() + "  " + name + "\n").encode("utf-8"))
    return digest.hexdigest()


def texture_id(path: str) -> str:
    return path.split("/")[1] + ":" + path.split("/textures/")[1].removesuffix(".png")


def asset(kind: str, rid: str, suffix: str = ".json") -> str:
    ns, name = rid.split(":", 1) if ":" in rid else ("minecraft", rid)
    return f"assets/{ns}/{kind}/{name}{suffix}"
