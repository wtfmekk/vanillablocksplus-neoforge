# Interactions on NeoForge 21.1

Run `python3 -B tools/materials/generate.py` from the workspace root to verify the four committed data maps against the pinned Fabric checkout. Add `--write` to regenerate them from the upstream Java registration calls. This tool uses Python 3.10+ and Git. The packaged mod needs none of these tools.

| Upstream calls | Native route | Entries |
| --- | --- | ---: |
| Stripping | `data/neoforge/data_maps/block/strippables.json` | 189 |
| Oxidation | `data/neoforge/data_maps/block/oxidizables.json` | 96 |
| Waxing | `data/neoforge/data_maps/block/waxables.json` | 128 |
| Fuel | `data/neoforge/data_maps/item/furnace_fuels.json` | 9 |
| Flammability | `Materials.commonSetup` queues `FireBlock.setFlammable` | 176 |

The map files only add exact `vanillablocksplus` keys. No registry replacement or global axe overwrite is installed. On 21.1.269, the native `AXE_STRIP` path in `IBlockExtension.getToolModifiedState` invokes `AxeItem.getAxeStrippingState`. The data map branch copies all common property values with `withPropertiesOf` before the old axis-only fallback. Minecraft's item handler performs sound, block replacement, game event, advancement and durability handling. Copper's inverse maps and random tick cache are rebuilt by NeoForge's `DataMapHooks` after reload and client sync.

The two fire table values are both 5. The source deliberately names unstripped and stripped forms for each of eleven materials and eight shapes, including Nether hyphae. Walls, logs and stems receive no explicit fire entries. The source sets 200 fuel ticks for each of the nine coal shapes. The compiler-independent regeneration check expands the fire families against all 176 original calls. Test-only classes under `port/src/qa/java/vbpqa/material` check the actual values, tool actions and packet codecs when a GameTest run is executed. A packet codec check does not establish a multiplayer connection.
