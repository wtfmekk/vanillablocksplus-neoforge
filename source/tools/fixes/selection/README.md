# Recipe checks for the fixed build

Use Python 3.11 or newer from the directory containing `port` and `tools`. The static check and verifier tests need only the source archive and the Python standard library.

```sh
python3 -B tools/fixes/selection/check.py --static-only --out static-recipes.json
python3 -B tools/fixes/selection/test_selection.py -v
```

After the GameTest run, compare the actual manager selections, loaded ingredients and results. The optional proof contains one dependency chain per obtainable mod item.

```sh
game=port/run/gametest
python3 -B tools/fixes/selection/check.py \
  --selection "$game/vbpqa-selection.json" \
  --server-data "$game/vbpqa/server_data-gametest.json" \
  --proof witnesses.json.gz --out live-recipes.json
```

For a dedicated QA server use its `vbpqa-selection.json` and `vbpqa/server_data-startup.json`. A later server data file checks loaded definitions at that later point. A fresh selection measurement requires a fresh observer run. A successful report exits with code 0. A disagreement exits with code 1 and includes a diagnostic. Use a different output path for each run.

Optional checks take paths to existing local files.

- `--jar FILE` compares every packaged recipe byte against the fixed source.
- `--old-jar FILE` verifies the original NeoForge 2.1.0 distribution digest and all 3,381 original recipe files.
- `--minecraft CLIENT_JAR --neoforge UNIVERSAL_JAR` checks the pinned Minecraft 1.21.1 client and NeoForge 21.1.269 universal files, including item tags and the loader's recipe replacements. With `--server-data` it also compares the resolved ingredient tags against the running server. These game files stay external.

## What the audit covers

The unchanged 3,334 recipes must match the pinned release hashes byte for byte. For the other 47 originals, the verifier rebuilds their definitions from the old patterns and the surviving duplicate recipes. Their exact bytes must match the original hashes before the verifier uses them. The intended replacements and the two additions are specified separately from the generator. The checker reads the original Fabric manager observations from `tools/qa/recipes/fabric.json.gz` and checks the digest of the uncompressed data.

| Source of fixed samples | Required outcome | Samples |
| --- | --- | ---: |
| Unaffected inputs | Same full match list as Fabric | 7,248 |
| 16 retained dyeing and six retained smelting recipes | Same list after removing the replaced competitor | 262 |
| 47 replaced base recipes | Only the probed ID | 47 |
| Two new cobblestone recipes | Only the probed ID | 2 |

The observer tries every per-slot option in parallel. The independent static comparison additionally checks mixed choices. A common shaped input needs matching trimmed dimensions, a compatible choice in every slot and the same empty cells, allowing horizontal reflection. A shapeless comparison uses one-to-one pairing of compatible occupied slots. Cooking inputs compete only within their station. The default static comparison checks every mod recipe against other mod recipes. Supplying the two external files adds 981 ordinary crafting, smelting and blasting recipes. Special programmatic recipes are covered by the live samples only. Additional packs and mods can change selection.

The dependency calculation grants unlimited quantities of all Minecraft inputs. At each round it adds outputs only if every occupied ingredient slot can use a granted or earlier item. The proof records one such recipe and the repeated input items in occupied-slot order. It separately checks every recipe, including those producing Minecraft items, and all ingredient alternatives. The four intentional exceptions are `leaves_def`, `log_def`, `nether_def` and `vbp_title`. This describes recipe dependencies. It makes no survival-availability claim about vanilla inputs, loot, trades or other ways to obtain an item.
