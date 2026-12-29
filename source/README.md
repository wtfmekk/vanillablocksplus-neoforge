# Vanilla+ Blocks 2.1.0-fixed.1 for NeoForge

This is a separate local build of Fellter’s [Vanilla+ Blocks 2.1.0](https://modrinth.com/mod/vanilla-plus-blocks/version/e7oYqb0e). It targets **Minecraft Java Edition 1.21.1**, **NeoForge 21.1.269** and **Java 21**. The mod ID remains `vanillablocksplus`. All 2,810 block IDs, 2,820 item IDs, state properties, client assets and creative ordering are preserved.

## Install or upgrade

1. Close the game, stop the server and back up the world and previous JAR. Use a separate 1.21.1 profile with [NeoForge 21.1.269](https://maven.neoforged.net/releases/net/neoforged/neoforge/21.1.269/) and a 64-bit Java 21 runtime.
2. Put **`vanillablocksplus-neoforge-1.21.1-2.1.0-fixed.1.jar`** in the profile’s `mods/` folder and the matching server’s `mods/` folder. Move any other Vanilla+ Blocks JAR out of those folders. Both versions have the same mod ID. Leave the source archive, QA mod and reports outside `mods/`.
3. First try a disposable world or a backup copy. Search for **Oak Log Stairs** or open **Vanilla+ Blocks** on the second creative page in an otherwise empty profile. NeoForge logs a version-change warning on the tested 2.1.0 upgrade. Check that it lists only the expected mod and versions. The operator is responsible for their own EULA decision.

Only Minecraft and NeoForge are required at runtime. The original 2.1.0 port remains a separate release. Revert using the backup with its matching original JAR. Downgrading a modified save and importing a Fabric save are untested.

## Recover already earned recipes

New discoveries work through inventory changes. In a world previously played on the original port, an advancement may already be complete even though the associated recipe is absent. Reacquiring an ingredient does not necessarily grant a completed advancement again.

With the affected player online, an operator can run the following command once for that player. Replace `PlayerName` with the actual player name. Omit the initial slash in the dedicated server console.

```mcfunction
/execute as PlayerName run function vanillablocksplus:recover_recipes
```

In a single-player world with commands enabled, the player can run `/function vanillablocksplus:recover_recipes`. The function checks only the 567 affected advancement IDs. It grants no items and skips unearned recipes. Running it twice leaves the same set. It can restore a previously earned recipe that an operator intentionally removed, so it never runs automatically. No command is needed on a new world.

## Crafting changes

The fixes build supplies all 193 missing block loot tables and repairs the cut copper door drop. It also fixes both links in each of the 567 recipe advancements. The recipe book includes all 3,381 original IDs and two new cobblestone recipes. See the accompanying **Recipes.html** for every changed pattern and **PARITY.md** for the full scope.

| Result | Ingredients and placement | Yield |
| --- | --- | ---: |
| Iron bits | Four ingots at top middle, middle left, middle right and bottom middle | 8 |
| Iron or stained glass walls | Fill the top and bottom rows with matching ingots or stained glass. Leave the middle row empty. | 6 |
| Snow slabs | Three snow blocks in one column | 6 |
| Cut sandstone stairs, normal or red | Three blocks across the top, two in the middle, one at the bottom. Align the steps on either side. | 4 |
| Raw iron, raw copper, raw gold or waxed copper buttons | Two matching blocks vertically | 2 |
| Stained glass button | One matching stained glass block | 1 |
| Terracotta shapes | Follow the corresponding colored terracotta patterns. The clay smelting routes still work. | By shape |
| Cobblestone button or pressure plate | One block for a button or two blocks side by side for a plate | 1 |

Verify the delivery with `sha256sum -c SHA256SUMS` from the delivery directory. The production JAR has SHA-256 `3051ce2423ac685a14af3ad240d50e84ae2dc13819466e8ee4adf5c796b786a7`. The delivery also includes `TESTS.md`, the structured `parity-differences.json` and a separate evidence archive.

## Build from the source ZIP

Extract the archive into an empty directory. It contains this file, the standalone Gradle project under `port/`, and optional verification and regeneration tools under `tools/`. Set `JAVA_HOME` and `PATH` to a JDK 21 installation. Initial dependency resolution needs network access. Use the supplied wrapper inside `port/`.

```sh
cd port
java -version
./gradlew --max-workers=4 --console=plain clean build
```

On Windows, use `gradlew.bat`. If an unzip utility lost executable permissions, run `sh gradlew` on Unix. The installable file is `port/build/libs/vanillablocksplus-neoforge-1.21.1-2.1.0-fixed.1.jar` relative to the extraction root. Normal builds use the checked-in converted resources and Java sources. Python, Fabric, the original repository and the original mod JAR are unnecessary for the build.

| Component | Pin |
| --- | --- |
| Minecraft and mappings | 1.21.1, Mojang names with Parchment 2024.11.17 |
| Loader | NeoForge 21.1.269 with FML 4.0.46 |
| Toolchain used | Eclipse Temurin 21.0.13.1+2, Java release 21 |
| Build | [ModDevGradle](https://github.com/neoforged/ModDevGradle) 2.0.152, Gradle 9.2.1 |
| Template | [MDK-1.21.1-ModDevGradle at 90b2b51](https://github.com/NeoForgeMDKs/MDK-1.21.1-ModDevGradle/tree/90b2b51b593c2dd1f03c6267000d2dd9c1f3cf66) |
| Upstream | [Branch 2.1.0 at 5e2ed75](https://github.com/Fellteros/vanillablocksplus/tree/5e2ed75b9176745abc337834a3c69971212fcac9), Yarn 1.21.1+build.3, release e7oYqb0e |

The wrapper pins the Gradle distribution digest. The JAR accepts Minecraft 1.21.1 exactly and declares NeoForge `[21.1.269,21.2)`. Verification used the pinned loader. See the 1.21.1 documentation for [setup](https://docs.neoforged.net/docs/1.21.1/gettingstarted/), [registration](https://docs.neoforged.net/docs/1.21.1/concepts/registries/), [data maps](https://docs.neoforged.net/docs/1.21.1/resources/server/datamaps/builtin/) and [GameTests](https://docs.neoforged.net/docs/1.21.1/misc/gametest/).

## Run the checks

Start in the extraction root. The first command compiles and runs the GameTests. Normal `build` compiles their source set. The second command uses Python 3.11+ to audit the production archive and compare live registries, all state measurements, interaction types and ordered recipe samples against the frozen references. Choose a new output directory for each run. Retain the actual Gradle exit status and logs as separate evidence.

```sh
(cd port && ./gradlew --max-workers=4 --console=plain clean build qaJar runGameTestServer)
python3 -B tools/release/verify.py --out build/checks
```

For development, `runClient` and `runServer` use separate game directories and the main mod. `runGameTestServer` includes the QA mod in its own directory. `qaJar` writes to `port/build/qa/`. Keep all test worlds disposable.

### Repeat the full comparison

1. Follow `tools/parity/README.md` to prepare the exact clean checkout, published mod, Modrinth metadata and Yarn mapping at their documented paths. Supply an authorized 1.21.1 client JAR at `.work/vanilla/client.jar`. Full pixel and screenshot checks use Pillow. Keep the same Java 21 tools on PATH.
2. Run `python3 -B tools/release/verify.py --references --out build/reference-checks` after the GameTests. This adds bytecode, generator, archive resource, pixel, loaded recipe, advancement, loot and tag checks. The old 567 entries remain frozen for comparison. The fixed build requires zero unresolved unlocks. Add `--original path/to/original-2.1.0.jar --neoforge path/to/neoforge-21.1.269-universal.jar` to compare every original entry and check recipes against the exact loaded standard packs. A changed resource, new issue or failed control fails verification.
3. To repeat the independent Fabric measurements, follow `tools/parity/README.md`, `tools/qa/README.md`, `tools/qa/states/README.md` and `tools/interaction/README.md` with an authorized server bundle and a separate working directory. The reference bootstrap does not start a playable server.
4. For installed-server reload and restart, see `tools/integration/README.md`. For the client, see `tools/client/README.md`. Collect the server manifests, fixture JSON, profiles, state table renamed to `states.tsv.gz` and seven named client reports into one directory. After restart verification, add `--packaged path/to/data` to the command in step 2. The production-only session is a separate check. See the test report for actions and evidence.

### Regenerate and package

The source-based tools compare by default. Their READMEs describe input digests, paths and explicit write modes. Run conversion into a separate directory and compare before replacing managed outputs. Keep the frozen expectations independent of the port.

| Paths under tools/ | Purpose |
| --- | --- |
| `parity/` | Freeze source contracts, inspect the Fabric bytecode and compare runtime exports |
| `generation/` | Translate typed constructors, descriptors, items and creative lists |
| `physics/`, `interaction/`, `materials/` | Reproduce shape classes, transformations and material data maps |
| `resources/` | Reconcile the five data providers, validate resource links, derive independent server data |
| `qa/`, `integration/`, `client/` | Measure behavior and run corruption controls, persistence and rendering checks |
| `fixes/` | Regenerate the data corrections, check collisions and limited crafting, and compare against the original port |
| `release/` | Inspect the JAR, drive comparisons and package the source tree |

Run `python3 -B tools/release/source.py rebuilt-sources.zip` from the extraction root to make a new source archive. It includes only the wrapper, project inputs, documentation, tools and frozen observations. It refuses to overwrite a ZIP.

## Compatibility notes and attribution

The port uses native deferred registries, client-only events and data maps. The conflict checks apply to Minecraft, NeoForge and this mod at the pinned versions. External packs or other mods can add competing recipes. The tests supplied inventory inputs. A linked recipe does not guarantee that all of its ingredients can be gathered in ordinary survival. The nine bedrock shapes remain unbreakable. One targeted safety fix keeps vertical faces visible where the Fabric glass door and double slab code throws. Hidden helper blocks have fallback visuals. Identical vanilla assets are referenced by Minecraft ID, so packs overriding the old duplicate texture paths may need adjustment.

Fellter is the original author. The upstream LICENSE and README specify CC BY-NC 4.0 while the original Fabric metadata says CC0-1.0. The original glass stairs credit Mo’ Glass, whose contemporary implementation carries a GPLv3 notice. See `port/NOTICE.md`, the original LICENSE and `port/notices/` in the source ZIP or the notices in the mod JAR. This unofficial adaptation is for local use. The licensing discrepancy remains unresolved. No Minecraft, loader or reference mod binaries are distributed here.
