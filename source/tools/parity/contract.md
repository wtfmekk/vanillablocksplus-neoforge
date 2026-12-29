# Runtime manifest contract

The data source must be the live registries after mod registration. Write UTF-8 JSON. Use lowercase, fully qualified IDs. Filter registry keys to exactly `vanillablocksplus`. All values inside property arrays and default state maps are Minecraft's serialized **strings**, including `"true"` and `"false"`. Order property values arbitrarily. Keep the actual order of the mod creative tab. Probe all namespace blocks and items for interactions, including ones whose result is absent. Do not read expected data from this directory during export.

The following example illustrates the shape of the required fields. It omits all but one registry entry and gives independent example mappings.

```json
{
  "blocks": {
    "vanillablocksplus:oak_wall": {
      "family": "WallBlock",
      "item": "vanillablocksplus:oak_wall",
      "properties": {
        "east": ["none", "low", "tall"],
        "north": ["none", "low", "tall"],
        "south": ["none", "low", "tall"],
        "west": ["none", "low", "tall"],
        "up": ["false", "true"],
        "waterlogged": ["false", "true"]
      }
    }
  },
  "items": ["vanillablocksplus:oak_wall"],
  "mappings": {
    "stripping": {"vanillablocksplus:oak_log_slab": "vanillablocksplus:str_oak_log_slab"},
    "oxidation": {"vanillablocksplus:copper_wall": "vanillablocksplus:exposed_copper_wall"},
    "waxing": {"vanillablocksplus:copper_wall": "vanillablocksplus:waxed_copper_wall"},
    "flammability": {"vanillablocksplus:oak_wood_slab": [5, 5]},
    "fuel": {"vanillablocksplus:coal_slab": 200}
  },
  "creative": {
    "vbp": ["vanillablocksplus:oak_log_stairs"],
    "ingredients": {"vanillablocksplus:coal_bit": "minecraft:coal"},
    "building_blocks": {"vanillablocksplus:oak_wall": "minecraft:oak_slab"}
  }
}
```

* Use `block.getClass().getSimpleName()` for `family`. The checker translates vanilla Mojang names to Yarn names. Supply exact custom names. Resolve `item` from `block.asItem()`. Check the reverse link through `BlockItem.getBlock()` too.
* `mappings.flammability` uses integer pairs `[fireSpreadSpeed, flammability]` on default dry states. `fuel` uses integer burn ticks. For features provided by tags in vanilla, identify separate tag-derived results where applicable. These tables describe the mod's explicit registered values.
* `creative.vbp` contains the full tab order. Each vanilla tab object maps **the inserted mod entry** to **its immediate predecessor in the actual complete tab**. Do not filter the vanilla tab before computing predecessors.

## Extended per-block checks against the live Fabric release

Add `defaults` and `settings` on each entry of `blocks`. `defaults` maps every property name to its serialized default value. Populate the following keys in `settings` using the default state `s`, block `b` and sound type `t = s.getSoundType()`.

| JSON key | Mojang accessor |
|---|---|
| `hardness` | `b.defaultDestroyTime()` |
| `resistance` | `b.getExplosionResistance()` |
| `friction` | `b.getFriction()` |
| `speed` | `b.getSpeedFactor()` |
| `jump` | `b.getJumpFactor()` |
| `dynamic` | `b.hasDynamicShape()` |
| `light` | `s.getLightEmission()` |
| `randomTick` | `s.isRandomlyTicking()` |
| `occlude` | `s.canOcclude()` |
| `tool` | `s.requiresCorrectToolForDrops()` |
| `ignites` | `s.ignitedByLava()` |
| `replaceable` | `s.canBeReplaced()` |
| `solid` | `s.isSolid()` |
| `instrument` | `s.instrument().getSerializedName()` |
| `pushReaction` | `s.getPistonPushReaction().name()` |
| `mapColor` | `s.getMapColor(EmptyBlockGetter.INSTANCE, BlockPos.ZERO).id` |
| `sound.volume` | `t.getVolume()` |
| `sound.pitch` | `t.getPitch()` |
| `sound.break` | `t.getBreakSound().getLocation().toString()` |
| `sound.step` | `t.getStepSound().getLocation().toString()` |
| `sound.place` | `t.getPlaceSound().getLocation().toString()` |
| `sound.hit` | `t.getHitSound().getLocation().toString()` |
| `sound.fall` | `t.getFallSound().getLocation().toString()` |

Here `sound` is a nested JSON object. All settings are booleans, numbers or strings. IDs for sounds include `minecraft:`. Use plain JSON numbers for floats. Do not convert enum values through localized output.
