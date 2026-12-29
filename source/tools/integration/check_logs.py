#!/usr/bin/env python3
"""Classify packaged latest logs or Gradle GameTest logs with matching .exit files. Keep raw diagnostics separately."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

LEVEL = re.compile(r"/(WARN|ERROR|FATAL)\]|^(WARN|ERROR|FATAL)\s")
ERROR = re.compile(
    r"VBPQA_FIXTURE_FAIL|Unknown or incomplete command|BUILD FAILED|[0-9]+ required tests? failed|"
    r"Exception in thread|(?:^|Caused by: )\w+(?:\.\w+)+(?:Exception|Error):|"
    r"missing (?:model|texture|sprite)|unable to load model|failed to load (?:loot|recipe|model)|"
    r"parsing error loading|failed to synchronize registry|unbound values in registry|"
    r"(?:crash report|encountered an unexpected exception|fatal error)", re.I)

# Only these observed platform messages are classified. Ambiguous diagnostics remain in the failure list by line.
WARNINGS = {
    "headless_terminal": r"WARN StatusConsoleListener Advanced terminal features are not available in this environment",
    "vanilla_teleport_syntax": r"Ambiguity between arguments \[teleport, [^]]+\] and \[teleport, [^]]+\] with inputs: .+",
    "loader_union_url": r"Assets URL 'union:.*\.jar%[0-9]+!/(?:assets|data)/\.mcassetsroot' uses unexpected schema",
    "loopback_no_hardware_address": r"Failed to find a usable hardware address from the network interfaces; using random bytes: [a-f0-9:]+",
    "offline_mode": r"(?:\*{4} SERVER IS RUNNING IN OFFLINE/INSECURE MODE!|"
                    r"The server will make no attempt to authenticate usernames\. Beware\.|"
                    r"While this makes the game possible to play without internet access, it also opens up the ability for hackers to connect with any username they choose\.|"
                    r'To change this, set "online-mode" to "true" in the server\.properties file\.)',
    "local_chat_key": r"Ignoring chat session from LocalVbpQA due to missing Services public key",
    "vanilla_goat_sound": r"Missing sound for event: minecraft:(?:item\.goat_horn\.play|entity\.goat\.screaming\.horn_break)",
    "vanilla_shader_sampler": r"Shader rendertype_entity_translucent_emissive could not find sampler named Sampler2 in the specified shader program\.",
    "local_player_position_correction": r"LocalVbpQA moved too quickly! [-.0-9Ee+,]+",
    "server_tick_delay": r"Can't keep up! Is the server overloaded\? Running [0-9]+ms or [0-9]+ ticks behind",
}
NETWORK = re.compile(
    r"Failed to request yggdrasil public key|Couldn't look up profile properties for [0-9a-f-]{36}|"
    r"com\.mojang\.authlib\.exceptions\.MinecraftClientException: Failed to read from "
    r"https://(?:api\.minecraftservices\.com/publickeys|sessionserver\.mojang\.com/session/minecraft/profile/[a-f0-9]+\?unsigned=false)"
    r" due to Network is unreachable|Caused by: java\.net\.SocketException: Network is unreachable")
MARKERS = {
    "client_start": r"Reloading ResourceManager: .*mod/vanillablocksplus",
    "client_connect": r"Connecting to 127\.0\.0\.1,",
    "server_login": r"LocalVbpQA\[/127\.0\.0\.1:\d+\] logged in with entity id",
    "server_join": r"LocalVbpQA joined the game",
    "server_ready": r'Done \([0-9.]+s\)! For help, type "help"',
    "server_saved": r"ThreadedAnvilChunkStorage: All dimensions are saved",
    "server_stop": r"Stopping server$",
    "client_stop": r"Stopping!$",
    "test_pass": r"All [0-9]+ required tests passed",
    "test_stop": r"Game test server shutting down",
    "data_load": r"Loaded [0-9]+ recipes",
    "fixture_ok": r"VBPQA_FIXTURE_OK",
}


def verified_upgrade(path: Path, lines: list[str], number: int) -> bool:
    """The loader reports every unhandled version change. Accept just the tested upgrade."""
    if path.name != "restart-latest.log":
        return False
    if not lines[number - 1].endswith(
            "[net.neoforged.neoforge.common.CommonHooks/WP]: The following mods have version differences that were not resolved:"):
        return False
    if lines[number:number + 2] != [
            "vanillablocksplus (version 2.1.0 -> 2.1.0-fixed.1)", "Things may not work well."]:
        return False
    ledger = path.with_name("upgrade-hashes.json")
    if not ledger.is_file():
        return False
    data = json.loads(ledger.read_bytes())
    old = "2cd70d4281f5e638c9838edd954a12bb2e91e5c70c3a525eb922fd5702c649c8"
    return (set(data) == {"client", "server"} and data["client"] == data["server"]
            and data["server"]["before"] == old and data["server"]["after"] != old
            and bool(re.fullmatch("[0-9a-f]{64}", data["server"]["after"])))


def audit(path: Path):
    raw = path.read_bytes()
    text = raw.decode("utf-8")
    lines = text.splitlines()
    records = []
    unknown = []
    for number, line in enumerate(lines, 1):
        level = LEVEL.search(line)
        if level is None and not ERROR.search(line):
            continue
        severity = (level.group(1) or level.group(2)) if level else "DIAGNOSTIC"
        msg = line.split("]: ", 1)[-1]
        match = None
        if severity == "WARN":
            match = next((label for label, pattern in WARNINGS.items() if re.fullmatch(pattern, msg)), None)
            if match is None and verified_upgrade(path, lines, number):
                match = "neoforge_version_change_2.1.0_to_fixed.1"
        if NETWORK.fullmatch(msg) and severity != "FATAL" and "Network is unreachable" in text:
            match = "isolated_auth_network"
        if match is None:
            unknown.append(number)
        records.append({"line": number, "level": severity, "classification": match or "unclassified"})

    counts = {key: len(re.findall(value, text, re.MULTILINE)) for key, value in MARKERS.items()}
    stem = path.stem.removesuffix("-latest")
    exit_file = path.with_name(stem + ".exit")
    status = int(exit_file.read_text().strip()) if exit_file.exists() else None
    if stem in ("client", "returned"):
        role = "client"
        complete = counts["client_start"] > 0 and counts["client_stop"] > 0
    elif stem in ("server", "restart"):
        role = "server"
        complete = all(counts[key] for key in ("server_ready", "server_saved", "server_stop"))
    else:
        role = "gametest"
        complete = counts["test_pass"] == 1 and counts["test_stop"] == 1 and "BUILD SUCCESSFUL" in text
    return {
        "source": path.parent.name + "/" + path.name, "sha256": hashlib.sha256(raw).hexdigest(),
        "role": role, "exit": status, "completed": complete,
        "matches": not unknown and complete and status == 0,
        "events": counts, "severity": dict(Counter(record["level"] for record in records)),
        "classification": dict(Counter(record["classification"] for record in records)),
        "unclassified_lines": unknown, "diagnostics": records,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("logs", nargs="+", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    results = [audit(path) for path in args.logs]
    for row in results:
        print(f"{row['source']} completed={row['completed']} exit={row['exit']} severity={row['severity']} "
              f"unclassified={row['unclassified_lines'][:30]}")
    ok = all(result["matches"] for result in results)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps({"matches": ok, "logs": results}, indent=2, sort_keys=True) + "\n")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
