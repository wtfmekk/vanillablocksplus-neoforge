# Cross-loader behavior checks

The auxiliary mod in `port/src/qa` is used only by GameTests and by a dedicated development or test instance explicitly given the QA JAR. All observations below use a read-only reference generated from the [original Fabric release](https://modrinth.com/mod/vanilla-plus-blocks/version/e7oYqb0e). Python 3.11 or newer suffices. Run these commands from the directory with `port` and `tools`.

## GameTests and packaged instances

```sh
(cd port && ./gradlew --max-workers=4 --console=plain build qaJar runGameTestServer)
game=port/run/gametest
python3 -B tools/qa/states/compare.py "$game/vbpqa-states.tsv.gz" --out states.json
python3 -B tools/qa/profiles.py --descriptors "$game/vbpqa-descriptors.json" \
  --selection "$game/vbpqa-selection.json" \
  --server-data "$game/vbpqa/server_data-gametest.json" --out interactions.json
python3 -B tools/qa/test_profiles.py
```

The in-game checks require full coverage. These external commands additionally compare every field and every ordered match. On a disposable dedicated server with both JARs, `-Dvbpqa.states=true -Dvbpqa.profiles=true -Dvbpqa.export=true` writes the three `vbpqa-*` files into the server's working directory at startup. Use `vbpqa/server_data-startup.json` for the optional recipe dependency analysis. Collect all files after startup completes. For server data, reload, restart, creative UI and logging instructions see [integration](../integration/README.md) and [client checks](../client/README.md).

## Fixed build

The runtime observer now samples all 3,383 recipes in this separate build. It requires a unique winner for each of 7,559 inputs. `profiles.py` defaults to the fixed comparison and retains the Fabric contract for its regression tests. The comparison derives the 47 changed definitions and two additions separately from the resource generator. See [selection checks](../fixes/selection/README.md) for sample counts and exclusions.

## Unmodified Fabric observations

- See [states](states/README.md) for the 39-field comparison of every possible block state.
- Descriptors cover 324 buttons, 322 pressure plates, 317 doors, 317 trapdoors and 326 gates. They include type names, sound events and groups, sensitivity, button duration and interaction flags. Gates additionally have wood types. The sample covers 57 distinct block set names and 56 wood names, including vanilla references.
- Recipe probes inspect the live manager after pack loading. They compare all matches in manager order, first checking that the uncached game lookup really selects the first match and that the current recipe is among the candidates. The Fabric comparison loads actual packs in memory without starting a playable world. Its calls use a null level because the sampled crafting and cooking predicates only use the input. NeoForge passes a server level.
- For each of the 3,381 recipe IDs, the observer cycles through each slot's alternatives in parallel. The 7,797 inputs cover every per-slot choice. They do not exhaust the Cartesian product of all mixed alternatives. The probes use trimmed shaped patterns, two-slot shapeless inputs, furnace inputs and blast furnace inputs. Each row is keyed by the recipe ID and the zero-based variant index after a hash sign.
- There are 549 samples with more than one match. In 275 samples the probed recipe is second. The ordered pairs include 22 pairs of mod IDs with identical outputs and 25 competitions against vanilla. Vanilla wins 13 of these. The report records all pairs and the 35 mod recipe IDs never first in this sample.
- The optional graph calculation assumes every vanilla ingredient and unlimited quantities. It iterates until no further product can be reached through the ingredient slots. It excludes loot, world interactions, trades and other mods. Even granting every recipe there are 22 unreachable mod items, including the six with no recipe and all 16 stained glass buttons that require other colored buttons. Restricting the graph to recipes that won at least one sample gives a conditional list of 36 items. This is a dependency model. Recipe-book selection, cached lookups, other production paths or extra packs can change what players obtain.

## Repeat the reference observations

First populate the verified Fabric cache using [the baseline procedure](../parity/README.md). Choose new output directories. The observer uses the published JAR without modifying it.

```sh
for sample in descriptors recipes; do
  python3 -B tools/qa/states/reference.py --jdk "$JAVA_HOME" --sample "$sample" \
    --server .work/vanilla/server.jar --work ".work/recheck-$sample"
done
python3 -B tools/qa/profiles.py --descriptors .work/recheck-descriptors/run/descriptors.json \
  --selection .work/recheck-recipes/run/selection.json --out repeated-profiles.json
```

For each reference, `fabric.json.gz` holds compact ASCII JSON with keys sorted recursively, array order preserved, and a final LF. The validator checks the SHA-256 of that plaintext against the constants in `profiles.py`. No build or comparison updates the expected profiles.

## Other fixtures

`structure.py` reproduces the stone floor and empty space of the GameTest arena. Only run it to regenerate the checked-in QA structure. `fixture.py` prints commands for a new disposable superflat world. It replaces blocks and changes world settings when those commands are executed. Never use it on an existing save. Run its `place` output from the server console, wait for scheduled ticks, and use the `initial` output to verify 30 positions. Use an axe on the first oak log stair and check `stripped`. Place bottom copper stairs facing north at (-4, -60, 0), open the blue door and check `acted`. For `reload` and `restart`, first perform the operation and wait until the server is ready. Check that each command's own scoreboard marker appears in server output. Use a fresh case for each run.
