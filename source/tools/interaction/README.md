# Block interactions

The native Java 21 implementation lives in `port/src/main/java/vanillablocksplus/block/interaction/`. Its QA sources live separately under `port/src/qa/java/vbpqa/interaction/`. The normal Gradle build uses the checked-in sources and requires no reference game, Fabric API or Python.

## Reproduce and test

Run these commands from the extracted source project. The optional external inputs are the Fellteros checkout at `5e2ed75b9176745abc337834a3c69971212fcac9`, the [Fabric 2.1.0 release](https://modrinth.com/mod/vanilla-plus-blocks/version/e7oYqb0e) with its Modrinth `version.json`, and an authorized Minecraft 1.21.1 server bundle. The tools default to the paths shown below.

```sh
python3 tools/interaction/generate.py --source reference/upstream
python3 tools/interaction/generate.py --source reference/upstream --target build/interaction-audit --write
python3 tools/interaction/observe.py --jdk "$JAVA_HOME" --jar reference/release/vanillablocksplus-2.1.0.jar --server .work/vanilla/server.jar
(cd port && ./gradlew --max-workers=4 runGameTestServer)
```

`generate.py` checks a normalized digest of 32 upstream Java files, including the unregistered ore wall. It reproduces 31 classes and checks each Java body. The optional `--write` creates absent files only. The hand-written `OreEffects.java` holds shared particle placement and action results.

`observe.py` uses the verified loader and bootstrap from `tools/parity/fabric/` to inspect the production Fabric release in isolation. It checks the registry after cache initialization and never starts a game or opens a world. Its temporary files live in `.work/interaction/fabric`. Use `--offline` when the pinned inputs are already cached. The default compares `observed.json` and the generated QA fixture `FabricExpectations.java` to a fresh observation. Only `--write` refreshes them.

## Scope

- The glass tests inspect all 10,048 states of 16 colors and nine shapes for skylight, shade and camera collision shape. The culling test compares one SHA-256 per shape against the Fabric release. Each decision contributes one byte, 1 for hidden or 0 for visible. Source states cover white glass. Neighbors include every white and red glass state and the defaults for air, stone, oak stairs, glass, blue stained glass, ice and tinted glass. States sort by serialized property name and value, directions by serialized name. The fixed shape order appears in both test implementations.
- The 4,758,984 comparisons cover 4,756,936 normal Fabric results and 2,048 reproducible exceptions. In `GlassDoorBlock.isInvisibleToSlab` (upstream line 60) and `GlassSlabBlock.isInvisibleToDoor` (line 113), horizontal rotations of up or down throw an IllegalStateException. The native implementation leaves the vertical face visible for the 512 door-to-double-slab and 1,536 slab-to-door failures. The observer checks the exact target, direction and exception message. Other exceptions fail the check. See the retained Mo’ Glass credit in `GlassStairsBlock` and the project notices.
- The power test checks all 3,768 state and direction combinations for source status and both strengths at 15. A real block item places each shape next to an unlit lamp. After removal the test waits for the lamp to switch off.
- The ore test covers all 1,864 states of redstone ore and its deepslate counterpart. The eight lit shapes start at light 9, go dark after a controlled tick and relight on attacks and ordinary steps. The tests exercise careful steps, paired door halves, item interaction and block placement results. The button and fence gate inherit ordinary item use. The door passes placement through to its default interaction. Both ore walls use an ordinary ticking wall with no lit property and light 0. Client particle positions follow the source, including the distinct button offsets. These server tests do not measure rendered particles.
- All nine chiseled copper shapes progress through four oxidation stages using controlled random values. Checks cover the age, cached random tick flag, a failed roll, suppression by nearby younger copper, upper door behavior, preserved state and the terminal stage. Five custom shapes implement WeatheringCopper directly. Stairs, slabs, doors and trapdoors use the vanilla weathering classes. The material tests cover all data-map pairs and tool actions separately.
