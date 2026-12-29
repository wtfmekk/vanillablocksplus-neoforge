# Data corrections for Vanilla+ Blocks 2.1.0-fixed.1

Run from the extracted source root with Python 3.11+ after building. The checks read the original source inventory and frozen measurements. Only regeneration uses a write flag.

```sh
fixed=port/build/libs/vanillablocksplus-neoforge-1.21.1-2.1.0-fixed.1.jar
game=port/run/gametest/vbpqa/server_data-gametest.json
python3 -B tools/fixes/check_delta.py --jar "$fixed" --out build/links.json
python3 -B tools/fixes/loot/loot.py --target "$fixed" --negative-tests --report build/loot.json
python3 -B tools/fixes/limited.py --jar "$fixed" --server-data "$game" --out build/routes.json
python3 -B tools/fixes/test_limited.py -v
python3 -B tools/fixes/selection/test_selection.py -v
```

The [selection checks](selection/README.md) test overlaps, ordered live selections, and exact alternative ingredients. The [loot checks](loot/README.md) reconstruct drops and check mutations. The full `tools/release/verify.py` driver also runs these checks.

## Reproduce the difference from the original port

Supply the original local NeoForge 2.1.0 archive separately. Its required SHA-256 is `2cd70d4281f5e638c9838edd954a12bb2e91e5c70c3a525eb922fd5702c649c8`. The following commands are read-only on both archives.

```sh
python3 -B tools/fixes/check_delta.py --jar "$fixed" --original "$ORIGINAL_JAR" --out build/delta.json
python3 -B tools/fixes/recipes.py --original "$ORIGINAL_JAR" --report build/recipes.json
python3 -B tools/fixes/loot/loot.py --original "$ORIGINAL_JAR" --target "$fixed" --negative-tests
```

The original inventory has 3,381 recipes. The new data has 3,334 unchanged recipes, 47 replacements with the same IDs and two additions. All 3,381 original advancement IDs, criterion keys and requirements remain available for existing saves. Only the terracotta stairs trigger uses an old clay-stairs criterion name for a new ingredient, so legacy progress still resolves. The separate smelting entry retains its own clay input. Each of the 567 broken advancements changes exactly two namespaced references. Reverting those two strings in memory must reproduce the original digest.

The only extra function is `vanillablocksplus:recover_recipes`. It contains one guarded command for each original bad reward, targets only the executing player and has no load or tick hook. See the root README for operator usage. The two generators accept `--write` to materialize only known corrections in a disposable working copy of the fixes project. They fail on unrecognized existing bytes. The original port and external references remain separate. To regenerate the entire ordinary resource tree, see [resource conversion](../resources/README.md).

`fixed-data.sha256` contains all 814 deliberate server data additions and edits, with a separate pin in `overlay.py`. The original resource manifest is unmodified. The three metadata changes and the generated class containing the nine bedrock registrations are audited separately. The full original comparison rejects undeclared JAR changes.

## Reproduce progression

The limited-crafting model reads criteria from the built JAR and actual slots from the loaded recipe manager. Initially supply all required Minecraft materials except bedrock, farmland and dirt path. Add a recipe output to the available types only after the player could discover that recipe from existing inventory and fill all occupied slots. Unlimited input quantities are assumed. The report lists witnesses, the items to offer and every expected recipe ID at each step. It checks that all 567 corrected rewards have feasible paths before the withheld types are introduced.

For an installed check, use a fresh, isolated flat world and a new survival player. Record the previous world configuration before experimentation and keep all tests off real saves. Set `doLimitedCrafting` to true on the disposable server. For each stage in `build/routes.json` in order, offer each listed item via an ordinary inventory change. The local test used `item replace entity LocalVbpQA hotbar.1 with <id>` with regular scoreboard barriers. The game evaluates the actual inventory criteria. No recipe or advancement grant commands are part of this progression test.

1. Confirm the initial mod recipe set is empty. Compare the player's saved recipe book with each `stages[].expected` list. The successive counts must be 2,624, 3,262 and 3,356, including 309, 473 and 567 repaired unlocks.
2. Follow `supplemental` in order. The three previously withheld block items take the total to 3,377. Their three mod slabs supply the remaining pressure plate and trapdoor triggers, bringing it to 3,383.
3. Run `save-all flush` before reading the saved player. Confirm that the number returned by `data get entity LocalVbpQA recipeBook.recipes` via `execute store result score` matches the full list length. Chat formatting truncates long lists. `book_nbt.recipe_book(Path(playerdata_directory))` reads the complete list for a single-player test directory without changing it. Compare the mod IDs and the saved advancement records. Repeat after a reload, clean restart and reconnect.
4. In a separate disposable 2.1.0 world, give the player all 277 trigger item types for the broken rewards except yellow dye. Clear the inventory before upgrading both ends. Check the known IDs and all saved advancement criteria. Recover once and repeat. The 549 earned missing rewards should appear once. The remaining 18 unlock only after the yellow dye inventory event.

This procedure checks discovery with supplied items. The separate crafting, furnace, blasting and harvest tests check actual production and pickup. It does not prove that every Minecraft material is obtainable in a fresh survival playthrough.

## Offline crafting guide

Run `python3 -B tools/fixes/guide.py --jar "$fixed" --out Recipes.html` in an empty output location for all 49 changed and new grids. This command uses the JAR for ingredient positions, input types, localized names and counts. To include the same eight examples as the delivered page, add `--screens path/to/craft1` with the test captures from the evidence archive. The output is a single local page with no network requests.
