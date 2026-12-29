"""Build the test arena as a tiny, deterministic structure NBT with no dependencies."""
import gzip
import struct
from pathlib import Path


def text(value):
    data = value.encode("utf-8")
    return struct.pack(">H", len(data)) + data


def integer(value):
    return struct.pack(">i", value)


def tag(kind, name, value):
    return bytes([kind]) + text(name) + value


def elements(kind, values):
    return bytes([kind]) + integer(len(values)) + b"".join(values)


def position(name, *coords):
    return tag(9, name, elements(3, [integer(n) for n in coords]))


def structure():
    floor = [position("pos", x, 0, z) + tag(3, "state", integer(0)) + b"\0"
             for x in range(13) for z in range(13)]
    return tag(10, "", b"".join((
        tag(3, "DataVersion", integer(3955)),
        position("size", 13, 12, 13),
        tag(9, "palette", elements(10, [tag(8, "Name", text("minecraft:stone")) + b"\0"])),
        tag(9, "blocks", elements(10, floor)),
        tag(9, "entities", elements(10, [])),
        b"\0",
    )))


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    out = root / "port/src/qa/resources/data/vbpqa/structure/arena.nbt"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("wb") as target, gzip.GzipFile("", "wb", fileobj=target, mtime=0) as zipped:
        zipped.write(structure())
