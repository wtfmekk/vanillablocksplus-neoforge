# Vanilla+ Blocks 2.1.0 parity evidence

These Python 3.10+ tools use the standard library. The production mod and normal Gradle builds do not load them. The three reference layers have distinct purposes.

| Evidence | What was measured |
| --- | --- |
| `expected.json`, `summary.json`, `blocks.txt`, `items.txt` | Pinned upstream Java declarations, complete constructor arguments including settings and block set or wood type references, block item creation, interactions, creative callbacks and rendering references. The extractor derives state schemas from the actual superclass chain, the known 1.21.1 serialized properties of each vanilla shape and explicit custom overrides. |
| `release.json`, `resources.sha256` | The published Fabric JAR, checked against Modrinth's SHA-512 and SHA-1. The static inspection compares ordered registration bytecode, vanilla references via Yarn, metadata and all asset and data bytes. The inventory uses release bytes. |
| `fabric/observed.json` | Default state values and 23 additional settings per block observed after initializing the actual Fabric release. The observer first compares all runtime IDs, class names, block item links, property domains, mappings and tab entries with the source oracle. |

The source revision is [5e2ed75b9176745abc337834a3c69971212fcac9](https://github.com/Fellteros/vanillablocksplus/tree/5e2ed75b9176745abc337834a3c69971212fcac9). The Fabric release is [Modrinth e7oYqb0e](https://modrinth.com/mod/vanilla-plus-blocks/version/e7oYqb0e). The reference files contain extracted facts from Fellter's mod. Keep the attribution and license notices in the source distribution. The upstream LICENSE and README indicate CC BY-NC 4.0, while Fabric metadata declares CC0-1.0. This local analysis does not resolve that discrepancy.

## Compare an independent NeoForge runtime export

From the workspace root, substitute the path to the actual [runtime export](contract.md).

```sh
python3 -B tools/parity/compare.py path/to/runtime.json --settings --out differences.json
python3 -B tools/parity/test_compare.py
```

A difference returns exit 1. The report separates missing, extra, duplicate and field-level differences. A rename requires an independent stable Java symbol on the new entry. Otherwise the checker reports the exact missing and extra keys without guessing. `--settings` adds defaults and sound, light, tool and other comparisons against the actual Fabric observation. Omitting that flag produces a limited check, recorded as zero settings comparisons. The 12 regression tests include a temporary CLI fixture missing only `vanillablocksplus:leaves_def`, plus corrupt mappings, links, properties, sounds, tab ordering and other cases. Their synthetic positive fixture is solely a test of the checker.

## Reproduce the references

Use Java 21, Git, curl and an isolated working directory. Place an untouched checkout under `reference/upstream` and the original JAR and Modrinth JSON under `reference/release`. To acquire these in an empty workspace, run the following from the directory containing `tools/`.

```sh
mkdir -p reference/release .work/generation
git clone --depth 1 --single-branch --branch 2.1.0 https://github.com/Fellteros/vanillablocksplus.git reference/upstream
git -C reference/upstream rev-parse HEAD
curl -fsSL https://api.modrinth.com/v2/version/e7oYqb0e -o reference/release/version.json
curl -fsSL https://cdn.modrinth.com/data/hL3gOKSc/versions/e7oYqb0e/vanillablocksplus-2.1.0.jar -o reference/release/vanillablocksplus-2.1.0.jar
curl -fsSL 'https://maven.fabricmc.net/net/fabricmc/yarn/1.21.1+build.3/yarn-1.21.1+build.3-v2.jar' -o .work/generation/yarn.jar
python3 -B tools/parity/freeze.py
python3 -B tools/parity/release.py --javap "$JAVA_HOME/bin/javap"
```

`freeze.py` requires the exact pinned revision and clean source files. It validates both canonical ID hashes, using sorted unique ASCII IDs with one LF after each. `release.py` refuses a different published digest or Yarn build. It checks registration bytecode for constructor families, literals, settings method sequences, field references, creative order and mapping pairs. The checks do not prove equality of arbitrary gameplay code or predicate bodies. The predicates in `leaves_def` are compared as invokedynamic call sites and preserved as source expressions. Add `--write` to these commands only to intentionally recreate their frozen files from the reference inputs.

The optional runtime observer takes an authorized, official Minecraft 1.21.1 bundled server JAR at a supplied path. It verifies the pinned SHA-256, obtains the exact Fabric loader, intermediary mappings, API and loader libraries in a disposable directory, and uses Java 21. The launcher prepares Fabric's server classloader and invokes Minecraft registry bootstrap and Fabric mod initialization. It never invokes the Minecraft server main, opens a game world or accepts an EULA.

```sh
python3 -B tools/parity/fabric/run.py --jdk "$JAVA_HOME" --server /path/to/1.21.1/server.jar
python3 -B tools/parity/compare.py .work/baseline/fabric/run/fabric-raw.json --settings --out fabric-diff.json
```

Use `--work` to select a new empty directory, `--offline` after dependencies have been cached, and `--write` only to recreate the observed settings after the runtime passes the source oracle. The observer uses live registries and the actual Fabric API values for fuel and flammability before any world data is loaded. It mirrors the server-side Fabric registry-sync 5.1.2 initialization after mod loading. The sequence is `Registries.bootstrap()`, `BlockInitTracker.postFreeze()` and `ItemGroups.collect()`. It then calls the same `Blocks.refreshShapeCache()` used at the end of the vanilla tag update. Without this last step, modded states retain unset fluid, solid and tick caches. A live sanity check traverses all states, verifies source water with level 8 for every waterlogged state and requires populated ticking and fluid observations. This procedure does not load datapacks or tags. It rebuilds only the three affected creative groups with default feature flags and built-in registry lookup. This avoids unrelated groups that require loaded dynamic tags such as goat horns. These measurements cover registry initialization. Gameplay, datapack reloads, rendering, persistence and multiplayer require their own evidence.

## Findings

* Source and release contain 2,810 block IDs, 2,820 item IDs, 18 distinct schemas and 196,171 possible state combinations. The combination count is the sum of products of allowed property domain sizes. The runtime observer also enumerates all 196,171 states, including 78,392 waterlogged and 11,290 ticking states after cache refresh. There are 159 randomly ticking default states. These counts measure initialization, not gameplay coverage.
* All 189 stripping, 96 oxidation, 128 waxing, 176 flammability and 9 fuel calls have distinct inputs per table. All paired tables also have unique targets. Flammable entries each use 5 and 5. All nine explicit fuel entries use 200 ticks.
* The custom tab contains 2,796 ordered entries. Building Blocks adds 11 wall entries after their corresponding vanilla slabs. Ingredients adds 9 standalone items after vanilla anchors. Only `leaves_def`, `log_def`, `nether_def` and the tab icon `vbp_title` are absent from all three.
* Both redstone ore walls use an ordinary wall class and emit no default light. All 16 registered custom redstone ore shapes have a default `lit=true` and light level 9. The two sponge families have no door class. `grass_door` uses world tint and lacks an item colour provider.
* The release contains 17,866 asset and 9,404 data files. Of 27,270 total, 27,251 are byte-identical in this checkout. Exactly 19 tracked JSON files differ only by line endings. There are 101 top-level Java classes and 3 compiler-generated inner classes. Fabric metadata expands the version placeholder and adds the mixin refmap. License text matches after newline normalization.
