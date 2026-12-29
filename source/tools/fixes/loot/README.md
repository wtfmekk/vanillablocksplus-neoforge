# Fixed block drops

The original local NeoForge 2.1.0 JAR has SHA-256 `2cd70d4281f5e638c9838edd954a12bb2e91e5c70c3a525eb922fd5702c649c8`. Its 2,617 block loot tables match the release hashes in `tools/parity/resources.sha256`. The independent registry and state schemas in `tools/parity/` identify 2,810 distinct block items.

| Loot behavior | Previously correct | Added | Repaired | Fixed total |
|---|---:|---:|---:|---:|
| Ordinary self drop | 2,057 | 156 | 0 | 2,213 |
| Door, lower half only | 297 | 19 | 1 | 317 |
| Slab, two items for double | 262 | 18 | 0 | 280 |
| Total | 2,616 | 193 | 1 | 2,810 |

The 193 additions cover 144 wool variants, 20 log and stem walls, nine bedrock variants, nine brown stained glass variants, seven waxed cut copper blocks, three registered helpers and the stone wall. The original `cut_copper_door` table tested and returned `waxed_cut_copper_door`. Both blocks now test their own lower half and return their own item.

All ordinary and door tables retain the explosion survival condition. Slabs set the double count before applying per-item explosion decay. These changes supply loot for every registered block when its loot is evaluated. They leave block hardness, harvest requirements and creative behavior unchanged. In particular, the presence of a bedrock table does not grant survival players the ability to break bedrock.

## Check or regenerate

Run from the extracted fixed source project with Python 3.10 or later. The first command works without a reference JAR. The final two commands use a separately supplied copy of the original local port. Run the write command only on a working copy of the fixed project.

```sh
python3 -B tools/fixes/loot/loot.py --negative-tests --report build/loot.json
python3 -B tools/fixes/loot/loot.py --target "$FIXED_JAR" --original "$ORIGINAL_JAR"
python3 -B tools/fixes/loot/loot.py --original "$ORIGINAL_JAR" --write --negative-tests
```

The generator verifies the original JAR and independently pinned manifest, then substitutes block IDs into three working oak wood templates from that JAR. It checks each result against a separately constructed JSON specification based on the frozen property sets. It accepts a starting inventory containing all original files and any already applied repairs. It refuses to replace unidentified changes. A repeat generation writes zero files. The checker compares every path and byte, including explosion conditions, counts and predicates. Its report lists the added IDs, changed ID and any unexpected differences. Fifteen individual in-memory mutations test missing or extra IDs, invalid item and state targets, duplicate drops, slab count and explosion errors, and unrelated changes.

The manifest hash over the fixed tables is `161f9810ce2d9349c607470d097b7769f74935337fa665aeadaf7545a54eed1f`. Each sorted row contains the file SHA-256, two spaces, the JAR path and LF. Python integration can import `fixed_tables()` from `fixes.loot.loot` with `tools` on the module path.

## GameTest coverage

The separate QA mod's `vbpqa.integration.DropTests` resolves actual registered loot keys, checks block-item associations and evaluates the loaded tables. It covers 2,810 defaults, 280 top slabs, 280 double slabs and 317 upper doors. It repeats the 3,687 ordinary scenarios with controlled survival and destruction rolls at explosion radius two. A further 280 mixed-roll double slab cases require exactly one surviving item. This totals 11,341 drop evaluations. The test exercises explosion loot contexts directly, so no terrain or block resistance is involved.
