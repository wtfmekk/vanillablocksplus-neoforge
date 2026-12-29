"""Run local checks on an already built project and its current GameTest observations.

No network or builds. Add --references for checks against external inputs described in
tools/parity/README.md, and --packaged for a directory of dedicated QA observations.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shlex
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
JAR = Path("port/build/libs/vanillablocksplus-neoforge-1.21.1-2.1.0-fixed.1.jar")
GAME = Path("port/run/gametest")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jar", default=JAR, type=Path)
    parser.add_argument("--out", type=Path, required=True, help="New output directory under the source root")
    parser.add_argument("--references", action="store_true")
    parser.add_argument("--original", type=Path, help="Verified unmodified NeoForge release for byte checks")
    parser.add_argument("--neoforge", type=Path, help="Pinned NeoForge universal JAR for symbolic comparisons")
    parser.add_argument("--packaged", type=Path, help="QA server and client exports in a single data directory")
    args = parser.parse_args()
    if Path.cwd() != ROOT:
        parser.error("Run from the directory containing port/ and tools/")
    if not args.jar.is_file() or not (GAME / "vbpqa/complete-gametest-reload.json").is_file():
        parser.error("First run clean build qaJar runGameTestServer in port/")
    if args.packaged:
        required = ["complete-startup.json", "complete-reload-1.json", "complete-restart-startup.json",
                    "runtime-restart-startup.json", "fixture-restart.json", "client-synced.json",
                    "states.tsv.gz", "vbpqa-descriptors.json", "vbpqa-selection.json"]
        missing = [f for f in required if not (args.packaged / f).is_file()]
        if missing:
            parser.error("Collect the complete QA session after restart. Missing " + ", ".join(missing))
    out = args.out
    out.mkdir(parents=True, exist_ok=False)
    rows = []

    def run(name, tool, *options, expected=0):
        cmd = [sys.executable, "-B", "tools/" + tool + ".py", *map(str, options)]
        (out / (name + ".command")).write_text(shlex.join(cmd) + "\n")
        with (out / (name + ".log")).open("wb") as log:
            result = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT)
        (out / (name + ".exit")).write_text(str(result.returncode) + "\n")
        ok = result.returncode == expected
        print(name, "exit", result.returncode, "expected", expected, "OK" if ok else "FAIL", flush=True)
        rows.append(dict(name=name, command=shlex.join(["python3", *cmd[1:]]), exit=result.returncode,
                         expected=expected, matched=ok))
        if not ok:
            print((out / (name + ".log")).read_text(errors="replace")[-1000:], flush=True)

    def runtime(name, directory, phase, table, profiles):
        run(name + "-ids", "parity/compare", directory / ("runtime-" + phase + ".json"),
            "--settings", "--out", out / (name + "-ids.json"))
        run(name + "-states", "qa/states/compare", table, "--out", out / (name + "-states.json"))
        run(name + "-profiles", "qa/profiles", "--descriptors", profiles / "vbpqa-descriptors.json",
            "--selection", profiles / "vbpqa-selection.json", "--server-data", directory / ("server_data-" + phase + ".json"),
            "--out", out / (name + "-profiles.json"))

        run(name + "-limited", "fixes/limited", "--jar", args.jar,
            "--server-data", directory / ("server_data-" + phase + ".json"), "--out", out / (name + "-limited.json"))
        flags = []
        if args.original:
            flags += ["--old-jar", args.original]
        if args.neoforge:
            flags += ["--minecraft", ".work/vanilla/client.jar", "--neoforge", args.neoforge]
        run(name + "-selection", "fixes/selection/check", "--selection", profiles / "vbpqa-selection.json",
            "--server-data", directory / ("server_data-" + phase + ".json"), "--jar", args.jar, *flags,
            "--proof", out / (name + "-witnesses.json.gz"), "--out", out / (name + "-selection.json"))

    run("jar", "release/audit", args.jar, "--out", out / "jar.json")
    original_flags = ["--original", args.original] if args.original else []
    run("data-delta", "fixes/check_delta", "--jar", args.jar, *original_flags, "--out", out / "data-delta.json")
    run("loot", "fixes/loot/loot", "--target", args.jar, *original_flags,
        "--negative-tests", "--report", out / "loot.json")
    run("selection-controls", "fixes/selection/test_selection", "-v")
    run("log-controls", "integration/test_upgrade_log", "-v")
    run("limited-controls", "fixes/test_limited", "-v")
    run("client-tables", "client/registrations")
    run("id-controls", "parity/test_compare")
    run("state-controls", "qa/states/test_compare")
    run("profile-controls", "qa/test_profiles")
    runtime("gametest", GAME / "vbpqa", "gametest", GAME / "vbpqa-states.tsv.gz", GAME)
    if args.references:
        run("source", "parity/freeze")
        run("fabric-release", "parity/release")
        run("registration", "generation/generate", "--check")
        run("registration-controls", "generation/test_generation")
        run("physics", "physics/generate", "--check")
        run("interaction", "interaction/generate")
        run("materials", "materials/generate")
        run("pixels", "resources/audit_pixels", "--report", out / "pixels.json")
        run("conversion", "resources/convert", "--target", args.jar, "--report", out / "conversion.json")
        run("validation", "resources/validate", "--target", args.jar, "--negative-tests", "--strict-upstream",
            "--report", out / "validation.json")
        run("data-reference", "resources/server_data", "--report", out / "server_data.json",
            "--stale-rewards", out / "stale-rewards.json")
        # Confirm the baseline still contains its exact 567 issues while the fixes build contains none.
        if ((out / "stale-rewards.json").read_bytes() != Path("tools/resources/stale-rewards.json").read_bytes()
            or json.loads((out / "validation.json").read_bytes())["data"]["unresolved_upstream_rewards"]):
            raise ValueError("Changed unresolved reward set")
        run("data-gametest", "integration/check", GAME / "vbpqa", "gametest", "gametest-reload",
            "--server-data", out / "server_data.json", "--out", out / "data-gametest.json")
        run("data-controls", "integration/test_checks", GAME / "vbpqa", "gametest", "--server-data", out / "server_data.json")
    if args.packaged:
        data = args.packaged
        runtime("packaged", data, "startup", data / "states.tsv.gz", data)
        if args.references:
            run("data-packaged", "integration/check", data, "startup", "reload-1", "restart-startup",
                "--fixture", "--server-data", out / "server_data.json", "--out", out / "data-packaged.json")
        run("client-sequence", "client/sequence", data, "--out", out / "client-sequence.json")
        run("client-reload", "client/check", data / "client-reloaded.json", "--before", data / "client-jungle.json",
            "--multiplayer", "--creative", "--loaded-biomes", 2, "--out", out / "client-reload.json")
        run("client-controls", "client/controls", data / "client-creative.json")

    ok = all(row["matched"] for row in rows)
    summary = dict(jar_sha256=hashlib.sha256(args.jar.read_bytes()).hexdigest(),
                   references=args.references, packaged=bool(args.packaged), checks=rows, matches=ok)
    (out / "checks.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(len(rows), "checks,", sum(not row["matched"] for row in rows), "unexpected results")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
