#!/usr/bin/env python3
"""Bootstrap the verified Fabric JAR and record shape-specific interaction expectations."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PORT = ROOT / "port" if (ROOT / "port").is_dir() else ROOT
PARITY = HERE.parent / "parity"
sys.path.insert(0, str(PARITY))
from common import RELEASE, json_bytes, read_json, require, save_or_check, sha256
from fabric.run import prepare, run


def fixtures(observed):
    rows = observed["culling"]
    entries = ",\n".join(f'            Map.entry("{shape}", "{rows[shape]["sha256"]}")'
                         for shape in sorted(rows))
    return (f"""package vbpqa.interaction;

import java.util.Map;

// Generated only from the Fabric 2.1.0 release by tools/interaction/observe.py.
final class FabricExpectations {{
    private FabricExpectations() {{}}

    static final int GLASS_STATES = {observed["glass_states"]};
    static final int ORE_STATES = {observed["ore_states_including_plain_walls"]};
    static final int SIGNALS = {observed["signals"]};
    static final Map<String, String> CULLING = Map.ofEntries(
{entries});
}}
""").encode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server", type=Path, default=ROOT / ".work/vanilla/server.jar")
    parser.add_argument("--jar", type=Path, default=RELEASE)
    parser.add_argument("--work", type=Path, default=ROOT / ".work/interaction/fabric")
    parser.add_argument("--cached", type=Path, default=ROOT / ".work/baseline/fabric")
    parser.add_argument("--jdk", type=Path, default=ROOT / ".work/jdk")
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    work, server, jar, jdk = (p.resolve() for p in (args.work, args.server, args.jar, args.jdk))
    work.mkdir(exist_ok=True, parents=True)
    for name in ("*.jar", "server-profile.json"):
        for src in args.cached.glob(name):
            target = work / src.name
            if not target.exists():
                shutil.copyfile(src, target)
    libraries, api = prepare(work, server, jar, args.offline)
    launcher = work / "launcher"
    launcher.mkdir(exist_ok=True)
    mods = work / "run/mods"
    mods.mkdir(exist_ok=True, parents=True)
    for src in (api, jar):
        target = mods / src.name
        if not target.exists():
            shutil.copyfile(src, target)
        require(sha256(src.read_bytes()) == sha256(target.read_bytes()), f"Unexpected mod bytes {target}")
    require(set(mods.iterdir()) == {mods / api.name, mods / jar.name}, "Unexpected mod")
    cp = os.pathsep.join(map(str, (launcher, *libraries, server)))
    run([jdk / "bin/javac", "--release", "21", "-proc:none", "-cp", cp, "-d", launcher,
         PARITY / "fabric/Probe.java"], work)
    run([jdk / "bin/java", "-Xmx2g", "-XX:ActiveProcessorCount=2", "-Djava.awt.headless=true",
         "-cp", cp, "Probe", HERE / "fabric/FabricSample.java"], mods.parent)
    actual = read_json(mods.parent / "interaction-raw.json")
    save_or_check(HERE / "observed.json", json_bytes(actual), args.write)
    rows = actual["culling"]
    require(len(rows) == 9, "Expected all nine glass shapes")
    require({s: r["vertical_exceptions"] for s, r in rows.items() if r["vertical_exceptions"]}
            == {"door": 512, "slab": 1536}, "Unexpected exception count")
    save_or_check(PORT / "src/qa/java/vbpqa/interaction/FabricExpectations.java", fixtures(actual), args.write)
    for shape in sorted(rows):
        row = rows[shape]
        print(shape, row["hidden"], "/", row["decisions"], row["sha256"])
    print("Fabric observations verified", sum(row["decisions"] for row in rows.values()), "culling decisions")


if __name__ == "__main__":
    main()
