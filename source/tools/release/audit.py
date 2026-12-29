"""Inspect native artifact structure and compare payload bytes to the checked-in port."""
import argparse
import collections
import hashlib
import json
from pathlib import Path, PurePosixPath
import tomllib
from zipfile import ZipFile

BASE = Path(__file__).resolve().parents[2] / "port"
PROJECT = "vanillablocksplus"
REV = "5e2ed75b9176745abc337834a3c69971212fcac9"
WRAPPER = "423cb469ccc0ecc31f0e4e1c309976198ccb734cdcbb7029d4bda0f18f57e8d9"
DIST = "72f44c9f8ebcb1af43838f45ee5c4aa9c5444898b3468ab3f4af7b6076c5bc3f"
CLIENT = "vanillablocksplus/client/VanillaBlocksPlusClient.class"
MAIN = "vanillablocksplus/VanillaBlocksPlus.class"
FORBIDDEN = (b"net/fabricmc", b"net.fabricmc.", b"fabric/api/", b"org/spongepowered/asm/mixin",
             b"org/sinytra", b"vbpqa", b"net/minecraft/gametest", b"net/neoforged/neoforge/gametest")
CLIENT_ONLY = (b"net/minecraft/client/", b"net/neoforged/neoforge/client/", b"com/mojang/blaze3d/",
               b"vanillablocksplus/client/", b"org/lwjgl/")


def signature(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def audit(archive, project=BASE):
    issues = []

    def check(condition, message):
        if not condition:
            issues.append(message)

    wrapper = project / "gradle/wrapper"
    check(signature(wrapper / "gradle-wrapper.jar") == WRAPPER, "Wrong Gradle wrapper")
    lines = (wrapper / "gradle-wrapper.properties").read_text().splitlines()
    check("distributionSha256Sum=" + DIST in lines, "Wrong distribution checksum")
    check(r"distributionUrl=https\://services.gradle.org/distributions/gradle-9.2.1-bin.zip" in lines,
          "Wrong distribution location")
    resources = project / "src/main/resources"
    expected = {p.relative_to(resources).as_posix(): p for p in resources.rglob("*") if p.is_file()}
    check(len(expected) == 27050, "Unexpected resource file count")
    for name in ("LICENSE", "NOTICE.md", "TEMPLATE_LICENSE.txt", "notices/UPSTREAM-README.md", "notices/Mo-Glass-LICENSE.txt"):
        expected[name] = project / name
    expected_classes = {n.relative_to(project / "src/main/java").with_suffix(".class").as_posix()
                        for n in (project / "src/main/java").rglob("*.java")}
    roots, versions, mods, clients = collections.Counter(), collections.Counter(), [], []
    with ZipFile(archive) as jar:
        check(jar.testzip() is None, "CRC mismatch")
        keys = jar.namelist()
        check(len(keys) == len(set(keys)), "Duplicate zip member")
        folded = set()
        file_names, classes = set(), set()
        for name in keys:
            path = PurePosixPath(name)
            check(not path.is_absolute() and ".." not in path.parts and "\\" not in name and str(path) == name.rstrip("/"),
                  "Unsafe path " + name)
            check(name.casefold() not in folded, "Case collision " + name)
            folded.add(name.casefold())
            if name.endswith("/"):
                continue
            file_names.add(name)
            roots[path.parts[0]] += 1
            data = jar.read(name)
            if name in expected:
                check(data == expected[name].read_bytes(), "Different source bytes for " + name)
            elif name.endswith(".class"):
                classes.add(name)
                check(name.split("$")[0].removesuffix(".class") + ".class" in expected_classes, "Unknown class " + name)
                check(data[:6] == b"\xca\xfe\xba\xbe\x00\x00", "Invalid or preview bytecode " + name)
                versions[int.from_bytes(data[6:8], "big")] += 1
                check(not any(needle in data for needle in FORBIDDEN), "Non-production class reference in " + name)
                if any(needle in data for needle in CLIENT_ONLY):
                    clients.append(name)
                if b"Lnet/neoforged/fml/common/Mod;" in data:
                    mods.append(name)
            elif name == "META-INF/MANIFEST.MF":
                check(data.decode().strip() == "Manifest-Version: 1.0", "Unexpected manifest entry")
            elif name != "META-INF/neoforge.mods.toml":
                issues.append("Unexpected member " + name)
        for name in sorted(set(expected) | expected_classes | {"META-INF/MANIFEST.MF", "META-INF/neoforge.mods.toml"}):
            check(name in file_names, "Missing member " + name)
        check(versions.keys() == {65}, "Expected Java 21 bytecode")
        check(clients == [CLIENT], "Client references outside the client entry point")
        check(sorted(mods) == sorted([MAIN, CLIENT]), "Unexpected FML entry point")
        meta = tomllib.loads(jar.read("META-INF/neoforge.mods.toml").decode())
        check(meta["modLoader"] == "javafml" and meta["loaderVersion"] == "[4,)", "Incorrect loader")
        check(meta["license"] == "CC-BY-NC-4.0", "Missing noncommercial notice")
        check(len(meta["mods"]) == 1, "Extra mods")
        mod = meta["mods"][0]
        check(mod["modId"] == PROJECT and mod["version"] == "2.1.0-fixed.1" and mod["authors"] == "Fellter", "Bad identity")
        check(mod["logoFile"] in file_names, "Missing logo")
        check(REV.encode() in jar.read("NOTICE.md"), "Missing pinned revision")
        deps = meta["dependencies"][PROJECT]
        required = {dep["modId"]:dep["versionRange"] for dep in deps if dep["type"] == "required" and dep["side"] == "BOTH"}
        check(set(meta["dependencies"]) == {PROJECT} and len(deps) == 2 and required == {
            "minecraft": "[1.21.1]", "neoforge": "[21.1.269,21.2)"}, "Unexpected dependencies")
        pack = json.loads(jar.read("pack.mcmeta"))["pack"]
        check(pack["pack_format"] == 34 and pack["supported_formats"] == [34, 48], "Unexpected pack metadata")
    return {"filename": archive.name, "bytes": archive.stat().st_size, "sha256": signature(archive),
            "entries": len(file_names), "root_counts": dict(roots), "class_versions": dict(versions),
            "client_references": clients, "entry_points": sorted(mods), "required": required, "pack": pack,
            "wrapper_sha256": WRAPPER, "distribution_sha256": DIST, "issues": issues, "matches": not issues}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("jar", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = audit(args.jar)
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, indent=2))
    raise SystemExit(not result["matches"])
