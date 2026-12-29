# Physics implementation

The standalone project contains 43 generated Java subclasses and four shared implementations. Run the following from the directory containing `tools/` and `port/` with Python 3.10 or newer and a separate [upstream checkout at 5e2ed75](https://github.com/Fellteros/vanillablocksplus/tree/5e2ed75b9176745abc337834a3c69971212fcac9).

```sh
python3 -B tools/physics/generate.py --source reference/upstream --check
python3 -B tools/physics/generate.py --source reference/upstream --write --output build/physics-reproduction
(cd port && ./gradlew --max-workers=4 runGameTestServer)
```

The generator checks the combined paths and normalized content of all 43 sources, derives each parent and constructor, checks state transfer lists, reads each sponge destination and extracts each slime coefficient. Running `--write` without `--output` replaces only the managed classes with generated headers. The four helpers `Gravity`, `Hardening`, `SpongePhysics` and `SlimeResponse` in `port/src/main/java/vanillablocksplus/block/physics` are maintained manually.

## Source behavior

The nine shapes are stairs, slabs, walls, fences, gates, doors, trapdoors, buttons and pressure plates. The two sponge families exclude doors. Both sponge door registrations use the ordinary door class.

| Family | Shapes | Behavior preserved from 2.1.0 |
| --- | ---: | --- |
| Falling | 9 | Sand, gravel and red sand use a two-tick gravity check. Falling fences and walls reconnect on landing. Buttons and pressure plates override the scheduled tick, so a supported powered state can remain powered. |
| Concrete powder | 9 | Each of the 16 colors uses its matching concrete target. Dry powder ignores water directly below during a neighbor check. Slab type and trapdoor half revert to their target defaults. On landing a door resets to its complete default and a wall resets its post flag. |
| Dry sponge | 8 | A breadth-first search can drain up to 64 water positions within six steps, including plants and waterlogged neighbors. Conversion to the matching wet shape drops the original waterlogged flag. |
| Wet sponge | 8 | Wet shapes drip in the ordinary world and dry on placement in an ultra-warm dimension. The wet fence copies the west connection into both west and south on drying. |
| Slime | 9 | Per-shape bounce coefficients distinguish living and other entities. The pressure plate skips its superclass step callback when the slow movement branch applies. |

Shared code omits redundant writes of identical states and uses vanilla wall shape updates to derive landing connections. Shaped powder extends its falling counterpart and hardens on placement, neighbor contact or landing. The vanilla check for a full concrete powder block in mid-flight does not apply to these shaped blocks.

The 12 tests under `port/src/qa/java/vbpqa/physics` include actual falling entities for all nine shapes in three environments, placement queries for all 144 powder IDs, the two ordinary sponge doors, Nether drying and per-shape entity physics. The falling door test isolates a lower-half entity. The slime tests invoke the impact and movement callbacks on a pig and an item. The Nether test requires an empty cell above the roof in the disposable GameTest world and restores it in a finally block. The server suite measures state and entity effects. It does not measure the pixel location of client dust or drip particles. State geometry and default settings have separate comparisons.
