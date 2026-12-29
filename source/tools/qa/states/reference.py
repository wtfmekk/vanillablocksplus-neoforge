"""Launch only the reference observer. Reuse verified input downloads from the baseline step."""
import argparse
import os
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools/parity/fabric"))
from run import prepare, run, RELEASE, require, sha256  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jdk", type=Path, default=ROOT / ".work/jdk")
    parser.add_argument("--server", type=Path, default=ROOT / ".work/vanilla/server.jar")
    parser.add_argument("--cache", type=Path, default=ROOT / ".work/baseline/fabric")
    parser.add_argument("--work", type=Path, default=ROOT / ".work/states")
    parser.add_argument("--sample", choices=["states", "descriptors", "recipes"], default="states")
    args = parser.parse_args()
    observer = HERE.parent / args.sample
    work, server, jdk = (x.resolve() for x in (args.work, args.server, args.jdk))
    libraries, api = prepare(args.cache.resolve(), server, RELEASE, True)
    classes = work / "launcher"
    game = work / "run"
    mods = game / "mods"
    classes.mkdir(parents=True, exist_ok=True)
    mods.mkdir(parents=True, exist_ok=True)
    for path in (api, RELEASE):
        dest = mods / path.name
        if not dest.exists():
            shutil.copyfile(path, dest)
        require(sha256(dest.read_bytes()) == sha256(path.read_bytes()), f"Unexpected contents of {dest}")
    require(set(mods.iterdir()) == {mods / api.name, mods / RELEASE.name}, "Unexpected Fabric mod")
    cp = os.pathsep.join(map(str, [classes, *libraries, server]))
    run([jdk / "bin/javac", "--release", "21", "-proc:none", "-cp", cp, "-d", classes,
         ROOT / "tools/parity/fabric/Probe.java"], work)
    run([jdk / "bin/java", "-Xmx4g", "-XX:ActiveProcessorCount=4", "-Djava.awt.headless=true",
         "-cp", cp, "Probe", observer / "FabricSample.java"], game)


if __name__ == "__main__":
    main()
