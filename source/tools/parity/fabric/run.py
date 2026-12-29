#!/usr/bin/env python3
"""Observe the Fabric release in an isolated registry bootstrap using Java 21.

The server provider supplies mappings and libraries only. This does not call a
game main, launch a world, agree to a license, or use a Minecraft installation.
"""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common import EXPECTED, RELEASE, ROOT, json_bytes, read_json, require, save_or_check, sha256
from compare import compare, OBSERVED
from release import verify_modrinth

PROFILE = "https://meta.fabricmc.net/v2/versions/loader/1.21.1/0.15.11/server/json"
PROFILE_SHA256 = "b2cbeda379f3af78af6a680874a80c6542edfff8ed008569a08f515a217e4922"
MAVEN = "https://maven.fabricmc.net/"
API_URL = MAVEN + "net/fabricmc/fabric-api/fabric-api/0.102.0+1.21.1/fabric-api-0.102.0+1.21.1.jar"
API_SHA256 = "fd021e3ea8d043805207f39d43ac4b358629b30f0d9280ffc5a886a433291bd1"
PINNED = {
    "net.fabricmc:intermediary:1.21.1": "6059157dfb4a536ec151697004f74f6004b7d346b289c2f89849e0e585aa36fa",
    "net.fabricmc:fabric-loader:0.15.11": "f58fca271b5b48dd4f8faad792b09002439e8444d50af670b8493de3b2d85f08",
}
SERVER_SHA256 = "e3bc55693e93cda0188f2e60aea28113fc647c5e85a15fa3d1b347349231b4bb"


def fetch(url, path, digest, offline=False):
    if not path.is_file():
        require(not offline, f"Offline, missing {path}")
        print("GET", url, flush=True)
        data = subprocess.check_output(["curl", "-fsSL", "--proto", "=https", "--retry", "3", url])
        require(sha256(data) == digest, f"Wrong digest for {url}")
        path.write_bytes(data)
    require(sha256(path.read_bytes()) == digest, f"Wrong digest for {path}")
    return path


def run(command, cwd):
    import shlex
    print(shlex.join(map(str, command)), flush=True)
    return subprocess.run(command, cwd=cwd, check=True)


def prepare(work, server, jar, offline):
    require(sha256(server.read_bytes()) == SERVER_SHA256, "Expected official Minecraft 1.21.1 server.jar")
    verify_modrinth(jar, jar.with_name("version.json"))
    work.mkdir(exist_ok=True, parents=True)
    profile_file = fetch(PROFILE, work / "server-profile.json", PROFILE_SHA256, offline)
    profile = json.loads(profile_file.read_text())
    api = fetch(API_URL, work / "fabric-api.jar", API_SHA256, offline)
    libraries = []
    for library in profile["libraries"]:
        group, artifact, version = library["name"].split(":")
        url = MAVEN + f"{group.replace('.', '/')}/{artifact}/{version}/{artifact}-{version}.jar"
        digest = library.get("sha256") or PINNED[library["name"]]
        libraries.append(fetch(url, work / (artifact + ".jar"), digest, offline))
    return libraries, api


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server", type=Path, default=ROOT / ".work/vanilla/server.jar")
    parser.add_argument("--jar", type=Path, default=RELEASE)
    parser.add_argument("--work", type=Path, default=ROOT / ".work/baseline/fabric")
    parser.add_argument("--jdk", type=Path, default=ROOT / ".work/jdk")
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--prepare", action="store_true")
    parser.add_argument("--write", action="store_true", help="freeze settings after comparing the actual Fabric JAR with source")
    args = parser.parse_args()
    work, server, jar, jdk = (p.resolve() for p in (args.work, args.server, args.jar, args.jdk))
    libraries, api = prepare(work, server, jar, args.offline)
    if args.prepare:
        return
    classes = work / "launcher"
    run_dir = work / "run"
    classes.mkdir(exist_ok=True)
    mods = run_dir / "mods"
    mods.mkdir(parents=True, exist_ok=True)
    for path in (api, jar):
        dest = mods / path.name
        if not dest.exists():
            shutil.copyfile(path, dest)
        require(sha256(dest.read_bytes()) == sha256(path.read_bytes()), f"Changed mod: {dest}")
    require(set(mods.iterdir()) == {mods / api.name, mods / jar.name}, "Unexpected mod in test directory")
    classpath = os.pathsep.join(map(str, [classes, *libraries, server]))
    run([jdk / "bin/javac", "--release", "21", "-proc:none", "-cp", classpath, "-d", classes,
         HERE / "Probe.java"], work)
    run([jdk / "bin/java", "-Xmx3g", "-XX:ActiveProcessorCount=3", "-Djava.awt.headless=true",
         "-cp", classpath, "Probe", HERE / "FabricSample.java"], run_dir)
    data = read_json(run_dir / "fabric-raw.json")
    comparison = compare(data, read_json(EXPECTED))
    (work / "source-diff.json").write_bytes(json_bytes(comparison))
    require(comparison["matches"], f"Source vs release disagreement, see {work / 'source-diff.json'}")
    settings = {key: {name: block[name] for name in ("defaults", "settings")} for key, block in data["blocks"].items()}
    snapshot = json_bytes(settings, compact=True)
    save_or_check(OBSERVED, snapshot, args.write)
    print(f"Fabric source parity and {len(settings)} observed settings records verified, SHA-256 {sha256(snapshot)}")


if __name__ == "__main__":
    main()
