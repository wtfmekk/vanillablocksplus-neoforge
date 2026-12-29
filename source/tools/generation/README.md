# Registry regeneration

The standalone project includes the generated Java sources. Compilation needs neither Python nor the Fabric repository. To reproduce or check the translation, use Python 3.10 or newer with the standard library. Obtain [Fellteros' source at revision 5e2ed75](https://github.com/Fellteros/vanillablocksplus/tree/5e2ed75b9176745abc337834a3c69971212fcac9) in a separate directory. The commands below assume that directory is `reference/upstream` and run from the directory containing `tools/`.

```sh
python3 -B tools/generation/generate.py --source reference/upstream --check
python3 -B tools/generation/test_generation.py --source reference/upstream
```

Use `--write` instead of `--check` to regenerate. Use `--output <directory>` to select a separate registry directory, for example when comparing with hand edits. The checked files begin with `Generated`. The hand-written `ModContent.java` contains the NeoForge event and holder plumbing. The test suite uses `tools/parity/expected.json` as an independent oracle and accepts `--oracle <file>`. The converter never reads the oracle.

## Translation rules

* `source.py` pins all six source files by SHA-256 after normalizing newlines. It parses the two declaration lists, standalone items, both type factories and all three creative lists. It checks registration counts, uniqueness, tab callbacks and all constructor arguments.
* `translate.py` maps the specific 1.21.1 Yarn build 3 expressions to Mojang names. The name changes were checked by joining [Yarn](https://maven.fabricmc.net/net/fabricmc/yarn/1.21.1+build.3/), [Intermediary](https://maven.fabricmc.net/net/fabricmc/intermediary/1.21.1/) and the Minecraft 1.21.1 client mappings. No mappings are required for regeneration. Unknown shapes, unsupported expressions and forward block references are errors.
* `generate.py` emits one class per consecutive material section. Each supplier constructs exactly its source shape using the source's block state and properties. Only previously registered blocks are resolved inside suppliers. The block and item holders use the [NeoForge 1.21.1 deferred registration APIs](https://docs.neoforged.net/docs/1.21.1/blocks/).
* The creative list preserves its own order. Both parent and search insertions follow the last matching vanilla anchor or append if a mod removed it. The icon and the three helper blocks have registered items and no creative entry.
* As in the source, custom block set and wood descriptors are local records. Keeping them out of vanilla's global descriptor tables preserves the native `copper` entry. Source quirks include `MOSS_BLOCK` wood type named `moss`, leaves stairs using the air default state, and two redstone ore walls using ordinary wall constructors.

The tests exercise rejected inputs and modified output in temporary directories. Static verification covers registry generation only. Runtime tests and the packaged artifact are documented by the integration report.

## Bedrock shapes in the separate build

A copy of the vanilla bedrock settings also inherits its empty loot table. For the nine mod shapes the translator emits the same 1.21.1 map color, instrument, strength, resistance and spawn restriction with a block-specific loot key. The generator checks this exact set. `RepairTests` checks the loaded properties and `DropTests` exercises their loot. The shapes remain unbreakable in ordinary survival.
