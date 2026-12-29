"""Make a deterministic, allowlisted source distribution from an already checked tree."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import stat
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from audit import WRAPPER

ROOT = Path(__file__).resolve().parents[2]
STATIC = [
    "README.md", "port/.gitattributes", "port/.gitignore", "port/build.gradle", "port/settings.gradle",
    "port/gradle.properties", "port/gradlew", "port/gradlew.bat", "port/LICENSE", "port/NOTICE.md",
    "port/TEMPLATE_LICENSE.txt", "port/notices/UPSTREAM-README.md", "port/notices/Mo-Glass-LICENSE.txt",
    "port/gradle/wrapper/gradle-wrapper.jar", "port/gradle/wrapper/gradle-wrapper.properties",
    "port/gradle/wrapper/GRADLE-LICENSE.txt", "port/gradle/wrapper/GRADLE-NOTICE.txt",
]
TREE = {
    "port/src/main/java": {".java"}, "port/src/main/resources": {".json", ".png", ".mcmeta", ".mcfunction"},
    "port/src/main/templates": {".toml"}, "port/src/qa/java": {".java"},
    "port/src/qa/resources": {".toml", ".nbt", ".json"},
    "tools": {".py", ".md", ".json", ".java", ".txt", ".sha256", ".gz"},
}
FROZEN = {"tools/qa/states/fabric-states.tsv.gz", "tools/qa/recipes/fabric.json.gz",
          "tools/qa/descriptors/fabric.json.gz"}


def checked_names():
    names = list(STATIC)
    for folder, suffixes in TREE.items():
        for file in (ROOT / folder).rglob("*"):
            rel = file.relative_to(ROOT)
            if file.is_symlink():
                raise ValueError(f"Refusing symlink {rel}")
            if file.is_dir() or "__pycache__" in rel.parts:
                continue
            if file.suffix not in suffixes or any(part.startswith(".") for part in rel.parts):
                raise ValueError(f"Unexpected input {rel}")
            names.append(rel.as_posix())
    if len({name.casefold() for name in names}) != len(names):
        raise ValueError("Duplicate or case collision in inputs")
    if {n for n in names if n.endswith(".gz")} != FROZEN:
        raise ValueError("Unexpected compressed inputs")
    for name in names:
        path = ROOT / name
        if not path.is_file() or path.is_symlink() or path.resolve() != path:
            raise ValueError("Missing or linked input " + name)
        if name.endswith(".jar") and sha256(path.read_bytes()).hexdigest() != WRAPPER:
            raise ValueError("Wrapper checksum mismatch")
    return sorted(names)


def write(dest):
    names = checked_names()
    counts = Counter()
    data_hash = sha256()
    with ZipFile(dest, "x") as out:
        for name in names:
            file = ROOT / name
            contents = file.read_bytes()
            if name.startswith("tools/") and (str(Path.home()).encode() + b"/" in contents or b"PRIVATE " + b"KEY-----" in contents):
                raise ValueError(f"Review private path or key in {name}")
            counts[name.split("/")[0]] += 1
            data_hash.update(f"{sha256(contents).hexdigest()}  {name}\n".encode())
            info = ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | (0o755 if name == "port/gradlew" else 0o644)) << 16
            out.writestr(info, contents, compress_type=ZIP_DEFLATED, compresslevel=9)
    with ZipFile(dest) as archive:
        if archive.namelist() != names or archive.testzip() is not None:
            raise ValueError("ZIP manifest or CRC mismatch")
        if archive.getinfo("port/gradlew").external_attr >> 16 & 0o777 != 0o755:
            raise ValueError("Lost wrapper permissions")
        for name in names:
            if archive.read(name) != (ROOT / name).read_bytes():
                raise ValueError(f"ZIP byte mismatch in {name}")
    return dict(filename=dest.name, files=len(names), roots=counts, bytes=dest.stat().st_size,
                sha256=sha256(dest.read_bytes()).hexdigest(), manifest_sha256=data_hash.hexdigest(),
                binary_jars=["port/gradle/wrapper/gradle-wrapper.jar"], crc="OK", source_bytes_equal=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip", type=Path, help="new archive, will not overwrite an existing file")
    parser.add_argument("--out", type=Path, help="optional machine-readable summary")
    args = parser.parse_args()
    report = json.dumps(write(args.zip), indent=2, sort_keys=True) + "\n"
    if args.out:
        args.out.write_text(report)
    print(report, end="")
