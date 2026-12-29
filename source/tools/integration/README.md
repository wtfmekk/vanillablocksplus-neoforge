# Runtime parity and gameplay checks

These tools use Python 3.10+ and its standard library. The instrumentation is isolated in `port/src/qa/java/vbpqa/integration` and the separate `vbpqa` archive. Production builds use only the main source set. Run the examples from the extracted source directory containing `tools/` and `port/`.

## Build, run and check a fresh extraction

Use Java 21. For comparison, supply local copies of the [Fabric 2.1.0 release](https://modrinth.com/mod/vanilla-plus-blocks/version/e7oYqb0e) and an authorized Minecraft 1.21.1 client JAR. The source ZIP excludes those binaries. The first command regenerates the independent server data inventory, including tag expansion, without reading the port's data pack. The generation step checks the pinned release SHA-512 and vanilla SHA-1. The registry and default-state reference files live under `tools/parity/`.

```sh
fabric=reference/release/vanillablocksplus-2.1.0.jar
client=.work/vanilla/client.jar
mkdir -p build/audit
python3 -B tools/resources/server_data.py --release "$fabric" --vanilla "$client" \
  --report build/audit/server_data.json --stale-rewards build/audit/stale-rewards.json
cmp tools/resources/stale-rewards.json build/audit/stale-rewards.json
(cd port && ./gradlew --max-workers=4 --console=plain build qaJar runGameTestServer)
python3 -B tools/integration/check.py port/run/gametest/vbpqa gametest gametest-reload \
  --server-data build/audit/server_data.json --release "$fabric" --out build/audit/gametest.json
python3 -B tools/integration/test_checks.py port/run/gametest/vbpqa gametest \
  --server-data build/audit/server_data.json --release "$fabric"
```

The checker defaults to `evidence/resources/server_data.json` in a development workspace. Specify `--server-data` for the regenerated file in a fresh extraction. The negative controls alter temporary or in-memory samples. They detect missing IDs, changed ingredients, cooking time and experience, missing tags, extra transitive members, missing loot and advancements, as well as diagnostic and process failures.

## What is measured

* `RuntimeManifest` measures every matching block and item, the reverse block-item links, default properties and settings, fire spread, flammability, fuel duration, stripping, oxidation and waxing. It builds the creative tab contents and measures both parent and search entries, preserving the actual order and each mod entry's nearest predecessor in the full vanilla tab.
* `ServerData` inspects each loaded mod recipe, ordered ingredient slots with all their alternatives, dimensions, output, time and XP. It also reads registered loot keys, advancement rewards and active block and item tag sets. The checker independently trims the original shaped patterns and compares the resulting slots. The fixed inventory must have 3,383 linked recipe rewards. The original release still has 567 broken links in its separate reference inventory. It accounts for the two NeoForge 21.1.269 tags `c:fences` and `c:fences/wooden` by requiring the exact 317 inherited mod members of `minecraft:wooden_fences`.
* `RuntimeProbe` writes sorted ASCII IDs each terminated by LF, full runtime and server-data JSON, and a completion manifest containing SHA-256 digests. Its GameTest reloads the active data packs, verifies that the recipe manager changed and compares both observations. The external checker checks the hashes, independent registries, settings and release inventory for every phase and requires byte-identical exports across phases.
* `GameplayTests` exercises `matches` and `assemble` on all 3,383 mod recipes. It tries each ingredient alternative in turn, 7,559 sample inputs in total. It also checks representative first-match selection through the live recipe manager, invalid same-color dyeing, actual furnace and blast furnace processing, and coal shape fuel.
* `DropTests` evaluates all 2,810 default states, 280 top slabs, 280 double slabs and 317 upper doors. It repeats the 3,687 contexts with two explosion rolls, then checks a mixed roll for each double slab. The 11,341 assertions count the actual received items. See the [loot specification](../fixes/loot/README.md).
* `RepairTests` verifies the 25 vanilla grids, the fixed crafting grids and the properties of the nine unbreakable variants. The tests in `vbpqa.recipecheck` compare the loaded ingredients, ordinary and mirrored inputs, manager selections and unlock predicates independently of the resource generator. The [recipe checks](../fixes/selection/README.md) also test ingredient alternatives symbolically.

## Packaged server and persistence

Use a new local disposable dedicated server with the production JAR and the separate `port/build/qa/vbpqa-*.jar`. Use only an already authorized installation. Set `-Dvbpqa.export=true` before launching the JVM. Server startup and a global data-pack reload emit `vbpqa/{blocks,items}-<phase>.txt`, `vbpqa/{runtime,server_data}-<phase>.json` and finally `vbpqa/complete-<phase>.json` under the server working directory. A joining player does not count as a reload.

The optional console fixture exercises 17 mod block states, including the helper blocks, mixed wall heights, a waterlogged wall, powered falling controls, lit ore, stripped stairs and doors. Twenty support, containment or storage cells bring the total to 37. The barrel holds all ten standalone items and four varied block items in distinct slots. The commands require an empty target area at negative X and Z inside chunk (-1, -1), height 239 through 241. In the disposable world use the following console sequence. Wait for each command to finish and for `complete-reload-1.json` after `reload`.

```text
forceload add -16 -16 -1 -1
gamerule randomTickSpeed 0
vbpqa_fixture place initial
reload
vbpqa_fixture verify reload
save-all flush
stop
```

Restart the same disposable world with `-Dvbpqa.export=true -Dvbpqa.run=restart` and run `vbpqa_fixture verify restart`. Each successful command emits `VBPQA_FIXTURE_OK` and `vbpqa/fixture-<label>.json`. The marker `VBPQA_FIXTURE_FAIL` reports a failure. Optional `vbpqa_fixture clear cleanup` checks all states and every inventory slot before clearing only the fixture. Stop the server cleanly.

```sh
python3 -B tools/integration/check.py /path/to/server/vbpqa startup reload-1 restart-startup --fixture \
  --server-data build/audit/server_data.json --release "$fabric" --out build/audit/packaged.json
```

The fixture's powered, lit and disconnected states deliberately exercise serialization beyond ordinary placement. The tools check state identity and inventory counts across actual save, reload and restart. Multiplayer actions, render checks and clean production-only sessions require separate observations.

## Diagnostics

`check_logs.py` accepts raw Gradle GameTest transcripts and packaged `server-latest.log`, `restart-latest.log`, `client-latest.log` and `returned-latest.log` files. Preserve each process's exit status in a neighboring file such as `server.exit` or `gametest.exit`. The checker reports all warnings, errors and selected diagnostic lines with their original line numbers. It fails on an unclassified diagnostic, missing completion markers or missing/nonzero exit code. It distinguishes offline authentication requests, loopback network messages, vanilla sound and shader warnings, loader URL warnings, local player movement corrections and tick delays. Inspect these recorded classes alongside the original logs. The successful presence of a connection marker alone cannot prove gameplay.

```sh
python3 -B tools/integration/check_logs.py build/audit/gametest.log build/audit/*-latest.log \
  --out build/audit/diagnostics.json
```

The upgrade log checker classifies the loader's version-change warning only for a recorded 2.1.0 to 2.1.0-fixed.1 transition on both sides with the original digest. Other versions, additional mods in the message, missing evidence and mismatched installations fail the control. See `test_upgrade_log.py`. Keep the original log, including that warning.
