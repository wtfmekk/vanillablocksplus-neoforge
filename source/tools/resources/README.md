# Resources for Vanilla+ Blocks 2.1.0-fixed.1

The Gradle build reads the checked-in resources directly. These Python 3.10+ tools reproduce and audit them separately. They use only the standard library, apart from the optional read-only pixel audit which needs Pillow.

## Reproduce

Run from the source root containing `tools/`. Provide a clean checkout of `Fellteros/vanillablocksplus` at `5e2ed75b9176745abc337834a3c69971212fcac9`, the [Fabric 2.1.0 release](https://modrinth.com/mod/vanilla-plus-blocks/version/e7oYqb0e) and an authorized Minecraft 1.21.1 client JAR. `packs.py` pins the release SHA-512 and client SHA-1. Set these paths to your local copies.

```sh
source_tree=reference/upstream
fabric=reference/release/vanillablocksplus-2.1.0.jar
client=.work/vanilla/client.jar
python3 tools/resources/convert.py --source "$source_tree" --release "$fabric" --vanilla "$client" --report conversion.json
python3 tools/resources/convert.py --source "$source_tree" --release "$fabric" --vanilla "$client" --target build/resource-audit --write
python3 tools/resources/validate.py --vanilla "$client" --negative-tests --report validation.json
python3 tools/resources/server_data.py --release "$fabric" --vanilla "$client" --report server_data.json --stale-rewards stale-rewards-audit.json
cmp tools/resources/stale-rewards.json stale-rewards-audit.json
python3 tools/resources/audit_pixels.py --release "$fabric" --vanilla "$client"
```

Both `convert.py` and `validate.py` accept `--target` with a resource directory or a mod JAR path. The default is `src/main/resources` inside the standalone project. The converter compares all paths and bytes by default. With `--write` it creates missing files and refuses to replace or remove existing content. Use an empty staging directory to inspect regeneration. NeoForge data maps have a separate generator and are outside this inventory.

The validator checks all 2,810 block and 2,820 item IDs from the frozen baseline. It expands the 196,171 possible state combinations including 638 multipart blocks. It follows parent and texture aliases, inspects sprite frames and PNG integrity, and links all active server data. It independently checks gameplay data against the release manifest. A pass requires every reward to resolve, the exact repaired manifest, all 2,810 drops and zero undeclared differences. The old `--strict-upstream` option is retained for compatibility. Seventeen in-memory controls exercise invalid assets, links and data. Check live data and rendering separately.

## Provenance and intentional changes

The checkout contains 1,420 static resources plus 25,850 generated files. The five Fabric provider cache manifests account for all generated outputs. There are 16,455 model definitions, 6,762 recipe and advancement files, 2,617 loot tables, 15 block tags and one item tag. The source and release differ only by line endings in 19 files. The historical cache hashes are stale for 22 recipes and one advancement, so the converter uses the verified release bytes.

The conversion report identifies each addition, omission, changed file and vanilla texture mapping. The ordinary output contains 27,045 files. Its manifest SHA-256 is `0a38cc29ed8b9ea53d133b06a6e4414412519f74f2e11bf42b987f5792578f5d`, calculated over sorted lines of file SHA-256, two spaces, relative path and LF.

- The port adds blockstates and inventory models for the three existing helper blocks. `leaves_def`, `log_def` and `nether_def` reference vanilla azalea leaves, oak log and crimson stem. The helpers and `vbp_title` receive English labels. The fixes build supplies three helper drops. Their recipes and creative entries remain absent.
- The empty `fabric:needs_tool_level_4` tag comes from `ModBlockTagProvider.java` line 5059. It has no members. Nine static files use obsolete plural data paths. Those six recipes, one advancement and two sample stripping tags remain inactive and are omitted. Moving them into singular directories would activate old vanilla overrides, including a zero-count recipe.
- The converter inherits 339 vanilla JSON files, including two which become byte-identical after texture substitution. It preserves 23 different vanilla blockstate overrides, both mushroom and the slime block models, and the distinct dirt-path-side sprite.
- `vanilla-textures.json` lists 77 identical decoded sprites. Full dimensions, RGBA values and animation metadata agree, including magma interpolation. A further two unreferenced static hyphae textures duplicate the first frame of the corresponding animated stems. The retained models use the Minecraft sprite IDs directly. Third-party packs targeting the old copied filenames may need to replace the mapped Minecraft sprites or supply custom models. Eight unused mod copper door icons and two extra stone-bricks translation keys remain as shipped.
- The fixed pack has 3,383 recipes, 3,383 advancements, 2,810 block loot tables and one player recovery function. The 15 populated tags retain the release bytes. Tag counts include 4,598 raw and 4,582 distinct direct memberships. `ModBlockTagProvider.java` repeats eight cherry wood and eight crimson hyphae entries in the axe tag and adds `minecraft:nether_brick_fence` to wooden fences. Transitive tags affect many more blocks. `server_data.py` expands the vanilla references before comparing mod membership.

## Repaired upstream defects

`stale-rewards.json` is the frozen input identifying exactly 567 bad advancement links from the original Fabric release. Both the recipe-unlocked condition and the reward used a nonexistent Minecraft recipe ID. See `ModRecipeProvider.java`, including lines 3904–3929. Every repaired pair now names the corresponding mod recipe. The original observations stay unchanged so reintroducing any broken link fails validation.

The upstream pack lacked 193 tables and specified a waxed door in the unwaxed cut copper door table. The separate build supplies the missing drops, repairs the door table and gives each of the nine bedrock shapes a working loot key. It also separates overlapping recipes and supplies the two missing cobblestone inputs. [The repair tools](../fixes/README.md) define the exact approved changes. The frozen release and approved difference manifests are checked independently.
