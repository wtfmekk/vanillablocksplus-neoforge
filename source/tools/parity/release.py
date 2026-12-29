#!/usr/bin/env python3
"""Compare pinned source resources and registration code with Fabric release e7oYqb0e.

This is a static JAR inspection. No Minecraft, loader or mod code is executed.
"""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
from zipfile import ZipFile

from common import (HERE, JAVA_ROOT, NAMESPACE, RELEASE, ROOT, UPSTREAM, id_bytes,
                    json_bytes, read_json, require, save_or_check, sha256)
from freeze import extract, split_arguments

VERSION_ID = "e7oYqb0e"
PROJECT_ID = "hL3gOKSc"
SHA512 = ("1bb4754fb74713579b660cd0d8960d546cf85960e56cf7c36690091ab82a4e8b"
          "8d1710da1bf366bb02cb94f144a71fb5788260d8878f61d3b8c0a8a8137257c8")
YARN_SHA256 = "4ec570889585cb958b7d3c9dd94ce4064b16ab797dffec152bc8486c59a4010b"
YARN_URL = "https://maven.fabricmc.net/net/fabricmc/yarn/1.21.1+build.3/yarn-1.21.1+build.3-v2.jar"
CLASSES = [
    "block.ModBlocks", "block.ModBlocks2", "item.ModItems", "item.ModItemGroups",
    "registry.FuelRegistry", "registry.StrippableBlocksRegistry", "registry.FlammableBlocksRegistry",
    "registry.OxidizableBlockRegistry", "registry.FoliageBlocksRegistry", "registry.TransparentBlocksRegistry",
]


def verify_modrinth(jar, metadata):
    version = read_json(metadata)
    require((version["id"], version["project_id"], version["version_number"],
             version["game_versions"], version["loaders"]) ==
            (VERSION_ID, PROJECT_ID, "2.1.0", ["1.21.1"], ["fabric"]), "Wrong Modrinth version or mod")
    [record] = [record for record in version["files"] if record["primary"]]
    require(record["filename"] == RELEASE.name and record["hashes"]["sha512"] == SHA512,
            "Release coordinates or published SHA-512 changed")
    raw = jar.read_bytes()
    require(len(raw) == record["size"], "Unexpected JAR size")
    for algorithm, digest in record["hashes"].items():
        require(hashlib.new(algorithm, raw).hexdigest() == digest, f"{algorithm} mismatch")
    return {"modrinth_version": VERSION_ID, "project": PROJECT_ID, "url": record["url"],
            "published_hashes": record["hashes"], "sha256": sha256(raw), "bytes": len(raw)}


def read_resources(upstream, jar):
    main = upstream / "src/main"
    resources = {}
    for folder in ("resources", "generated"):
        for group in ("assets", "data"):
            for path in (main / folder / group).rglob("*"):
                if path.is_file():
                    key = path.relative_to(main / folder).as_posix()
                    require(key not in resources, f"Duplicate resource {key}")
                    resources[key] = path
    with ZipFile(jar) as archive:
        entries = [entry.filename for entry in archive.infolist() if not entry.is_dir()]
        require(len(entries) == len(set(entries)), "Duplicate archive member")
        actual = {k for k in entries if k.startswith(("assets/", "data/"))}
        require(resources.keys() == actual,
                f"Source vs JAR resource paths differ: {sorted(resources.keys() ^ actual)}")
        manifest, line_endings, changed = [], [], []
        for key, path in sorted(resources.items()):
            source = path.read_bytes()
            binary = archive.read(key)
            manifest.append(f"{sha256(binary)}  {key}\n")
            if source != binary:
                if source.replace(b"\r\n", b"\n") == binary.replace(b"\r\n", b"\n"):
                    line_endings.append(key)
                else:
                    changed.append(key)
        require(not changed, f"Non-line-ending content differences: {changed}")
        sources = {path.relative_to(main / "java").with_suffix(".class").as_posix()
                   for path in (main / "java").rglob("*.java")}
        compiled = {key for key in entries if key.endswith(".class")}
        require(sources == {key for key in compiled if "$" not in key},
                f"Top-level class inventory differs: {sources ^ compiled}")
        source_meta = (main / "resources/fabric.mod.json").read_text().replace("${version}", "2.1.0")
        require(json.loads(source_meta) == json.loads(archive.read("fabric.mod.json")), "Metadata mismatch")
        mixins = read_json(main / "resources/vanillablocksplus.mixins.json")
        mixins["refmap"] = "vanillablocksplus-refmap.json"
        require(mixins == json.loads(archive.read("vanillablocksplus.mixins.json")), "Mixin metadata mismatch")
        require((upstream / "LICENSE").read_text() == archive.read("LICENSE_vanillablocksplus").decode().replace("\r\n", "\n"),
                "License text mismatch")
        report = {
            "asset_files": sum(k.startswith("assets/") for k in actual),
            "data_files": sum(k.startswith("data/") for k in actual),
            "identical_bytes": len(actual) - len(line_endings) - len(changed),
            "only_line_endings": line_endings, "changed": changed,
            "top_level_classes": len(sources), "inner_classes": sorted(compiled - sources),
            "metadata": "fabric.mod.json version expanded, mixin refmap added, LICENSE equal after newline normalization",
        }
        return report, "".join(manifest).encode("utf-8")


class Yarn:
    def __init__(self, jar):
        require(sha256(jar.read_bytes()) == YARN_SHA256, f"Expected {YARN_URL}")
        self.classes, self.members = {}, {}
        with ZipFile(jar) as archive:
            for line in archive.read("mappings/mappings.tiny").decode().splitlines():
                if line.startswith("c\t"):
                    _, owner, named = line.split("\t")
                    self.classes[owner] = named
                elif line.startswith(("\tf\t", "\tm\t")):
                    _, kind, desc, obf, symbol = line.split("\t")
                    self.members[(owner, obf)] = symbol

    def simple(self, owner):
        return self.classes.get(owner, owner).rsplit("/", 1)[-1].replace("$", ".")

    def field(self, value, local):
        if "." not in value:
            return local + "." + value
        owner, member = value.rsplit(".", 1)
        return self.simple(owner) + "." + self.members.get((owner, member), member)

    def method(self, value):
        owner, member = value.rsplit(".", 1)
        return self.members[(owner, member)]


def expected_argument(arg, local):
    """Turn the simple upstream constructor expressions into stack-order tokens."""
    if arg.startswith(("Settings.", "AbstractBlock.Settings.")):
        result = []
        remainder = arg.split("Settings.", 1)[1].replace(" ", "")
        while remainder:
            match = re.match(r"(\w+)\(([^()]*)\)(?:\.|$)", remainder)
            require(match, f"Unrecognized settings chain in {arg}")
            method, args = match.groups()
            if args:
                for nested in split_arguments(args):
                    result.extend(expected_argument(nested, local))
            result.append(method + "()")
            remainder = remainder[match.end():]
        return result
    if arg.endswith(".getDefaultState()"):
        return [arg.removesuffix(".getDefaultState()"), "getDefaultState()"]
    if arg.startswith("Blocks::"):
        # Invokedynamic has two functional interface types here. Verify the
        # call sites and count. Callback methods are a separate source audit.
        return ["<predicate>"]
    if re.fullmatch(r"\d+\.\d+[fF]", arg):
        return [arg.lower()]
    if re.fullmatch(r"[A-Z][A-Z_0-9]*", arg):
        return [local + "." + arg]
    return [arg]


def registrations(body, owner, yarn):
    result = {}
    method = body.split("static {};", 1)[1]
    current, tokens = None, []
    for line in method.splitlines():
        match = re.match(r"\s*\d+: (\w+)\s*(.*?)\s*$", line)
        if not match:
            continue
        op, arg = match.groups()
        value = arg.split("// ", 1)[-1]
        if op in {"ldc", "ldc_w"} and value.startswith("String "):
            require(current is None, "Unexpected constant in registration")
            current, tokens = NAMESPACE + value[7:], []
        elif op == "new":
            tokens.append("new " + yarn.simple(value.split(" ", 1)[1]))
        elif op == "getstatic":
            tokens.append(yarn.field(value.split(" ", 1)[1].split(":")[0], owner))
        elif op == "invokedynamic":
            tokens.append("<predicate>")
        elif op in {"invokestatic", "invokevirtual"}:
            name = value.split(" ", 1)[1].split(":", 1)[0]
            tokens.append((yarn.method(name) if "." in name else name) + "()")
        elif op in {"ldc", "ldc_w"} and value.startswith("float "):
            tokens.append(value.split(" ", 1)[1])
        elif op.startswith("fconst_"):
            tokens.append(op[-1] + ".0f")
        elif op in {"bipush", "sipush"}:
            tokens.append(value)
        elif op == "putstatic":
            field = value.split(" ", 1)[1].split(":")[0]
            require(current is not None and current not in result, f"Duplicate or anonymous JAR registration {current}")
            result[current] = (owner + "." + field, tokens)
            current = None
        elif op not in {"dup", "invokespecial", "return"}:
            raise ValueError(f"Unsupported release registration opcode {line}")
    require(current is None, "Incomplete registration")
    return result


def field_groups(text, yarn, numeric=False):
    values = []
    for line in text.splitlines():
        field = re.search(r"getstatic\s+#\d+\s+// Field (\S+):", line)
        if field:
            mapped = yarn.field(field.group(1), "")
            if mapped.startswith(("ModBlocks.", "ModBlocks2.", "ModItems.", "Blocks.", "Items.")):
                values.append(mapped)
        elif numeric:
            number = re.search(r"(?:iconst_|[bs]ipush\s+)(\d+)", line)
            if number:
                values.append(int(number.group(1)))
    return values


def compare_bytecode(jar, expected, yarn, javap):
    targets = [str(JAVA_ROOT).replace("/", ".") + "." + cls for cls in CLASSES]
    disassembly = subprocess.check_output([javap, "-c", "-p", "-classpath", str(jar), *targets], text=True)
    classes = {name: body for name, body in re.findall(
        r'^public class [\w.]+\.(\w+)[^\n]+\{\n(.*?)^\}', disassembly, re.M | re.S)}
    require(len(classes) == len(targets), f"Unexpected javap output: {sorted(classes)}")
    actual = {}
    for owner in ("ModBlocks", "ModBlocks2", "ModItems"):
        actual_rows = registrations(classes[owner], owner, yarn)
        require(not actual.keys() & actual_rows.keys(), "Duplicate block and standalone item IDs")
        actual.update(actual_rows)
    require(set(actual) == set(expected["items"]), f"JAR vs source IDs differ: {set(actual) ^ set(expected['items'])}")
    for key, block in expected["blocks"].items():
        want = ["new " + block["family"]]
        for expr in block["arguments"]:
            want.extend(expected_argument(expr, block["symbol"].split(".")[0]))
        want.append("registerBlock()")
        require(actual[key] == (block["symbol"], want), f"{key} constructor mismatch: {actual[key]} vs {want}")
    for key, field in expected["standalone"].items():
        require(actual[key] == (field, ["new Item", "new Item.Settings", "registerItem()"]), f"Item mismatch for {key}")
    symbols = {field: key for key, (field, _) in actual.items()}

    def resolve(field):
        if isinstance(field, int):
            return field
        if field.startswith(("Blocks.", "Items.")):
            return "minecraft:" + field.split(".")[1].lower()
        return symbols[field]

    def values(text, numeric=False):
        return [resolve(field) for field in field_groups(text, yarn, numeric)]

    def method(owner, name):
        return classes[owner].split(" " + name + "(", 1)[1].split("\n\n", 1)[0]

    def pairs(fields):
        require(len(fields) % 2 == 0, "Unpaired registry fields")
        return list(zip(fields[::2], fields[1::2]))

    group = "ModItemGroups"
    order = values(method(group, "lambda$static$1"))
    require(order == expected["creative"]["vbp"], "VBP tab content or order differs")
    for tab, function in (("building_blocks", "addWallsToBuildingBlocks"), ("ingredients", "addItemsToIngredientsTab")):
        inserts = pairs(values(method(group, function)))
        require([(value, key) for key, value in expected["creative"][tab].items()] == inserts, f"Unexpected {tab} entries")

    oxidation = method("OxidizableBlockRegistry", "registerOxidizables")
    mapping_fields = {
        "stripping": pairs(values(method("StrippableBlocksRegistry", "registerStrippables"))),
        "fuel": pairs(values(method("FuelRegistry", "registerFuel"), True)),
    }
    for key, match in (("oxidation", "registerOxidizableBlockPair"), ("waxing", "registerWaxableBlockPair")):
        calls = re.findall(r"([^\n]+\n[^\n]+\n[^\n]+\." + match + r":.*)", oxidation)
        mapping_fields[key] = pairs(values("\n".join(calls)))
    fire = values(method("FlammableBlocksRegistry", "registerFlammables"), True)
    mapping_fields["flammability"] = [(fire[n], fire[n+1:n+3]) for n in range(0, len(fire), 3)]
    for table, rows in mapping_fields.items():
        require(rows == list(expected["mappings"][table].items()), f"{table} registration calls differ")

    for owner, function, maps in (
        ("FoliageBlocksRegistry", "foliageBlocksMethod", ("grass", "foliage", "item")),
        ("TransparentBlocksRegistry", "translucentBlocksMethod", ("cutout", "translucent")),
    ):
        flat = [key for group in maps for key in expected["client"][group]]
        require(values(method(owner, function)) == flat, f"{owner} field references differ")

    return {
        "block_fields_and_constructor_sequences": len(expected["blocks"]),
        "standalone_item_fields_and_constructors": len(expected["standalone"]),
        "creative_fields": {k: len(v) for k, v in expected["creative"].items()},
        "mapping_calls": {k: len(v) for k, v in mapping_fields.items()},
        "client_references": {k: len(v) for k, v in expected["client"].items()},
        "sha256": {"blocks": sha256(id_bytes(k for k, (f, _) in actual.items() if f.startswith("ModBlocks"))),
                   "items": sha256(id_bytes(actual))},
        "limits": "Static order, calls, literals and field references. Excludes lambda bodies, predicate implementations and gameplay bytecode.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", type=Path, default=UPSTREAM)
    parser.add_argument("--jar", type=Path, default=RELEASE)
    parser.add_argument("--metadata", type=Path, help="Modrinth version.json, default next to --jar")
    parser.add_argument("--yarn", type=Path, default=ROOT / ".work/generation/yarn.jar")
    parser.add_argument("--javap", default="javap")
    parser.add_argument("--out", type=Path, default=HERE)
    parser.add_argument("--write", action="store_true", help="write freeze; default compares against existing freeze")
    args = parser.parse_args()
    report = verify_modrinth(args.jar, args.metadata or args.jar.with_name("version.json"))
    expected = extract(args.upstream)
    report["resources"], manifest = read_resources(args.upstream, args.jar)
    report["bytecode"] = compare_bytecode(args.jar, expected, Yarn(args.yarn), args.javap)
    report["resource_manifest_sha256"] = sha256(manifest)
    save_or_check(args.out / "resources.sha256", manifest, args.write)
    save_or_check(args.out / "release.json", json_bytes(report), args.write)
    print(json_bytes(report).decode(), end="")


if __name__ == "__main__":
    main()
