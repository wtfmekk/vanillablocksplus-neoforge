# Client checks

The production client entry point is `port/src/main/java/vanillablocksplus/client/VanillaBlocksPlusClient.java`. Its mod annotation restricts class loading to the physical client. It installs native colour handlers and enqueues layers during client setup. The 1.21.1 NeoForge model fallback uses `ItemBlockRenderTypes.setRenderLayer` for every block of a family. This one deprecated setter is isolated so the original model files, including shared vanilla parents, double slabs and multipart models, can keep their original behaviour. A supplied resource pack can still override the layer through a model's `render_type`.

The source names 171 cutout blocks, 189 translucent blocks, 9 grass and 63 foliage colour providers. All 71 item colour providers and the block fallback use `FoliageColor.getDefaultColor()`. The grass door receives a grass colour handler in the world and has no item colour provider. Source helper IDs such as `leaves_def` retain the default layer.

## Collect evidence

1. Use a disposable, authorized client with the production mod and a separate QA JAR. Pass the JVM property `-Dvbpqa.client=true`. The QA JAR is only for testing. The production JAR contains no instrumentation.
2. Enter the test world. An inspection starts after the player has existed for at least 30 ticks and chunks have arrived. The render thread walks models over multiple ticks. Copy `vbpqa-client.json` out of the game directory after the log records that the inspection finished.
3. Open the creative UI, select the mod tab or search, then run `touch vbpqa-client.request` in the game directory. The client takes another sample on a new marker modification time. Copy the new file after its `sequence` increases. Before the first creative screen opens, Minecraft may not have built search trees.
4. Use F3+T. The QA collector reacts automatically to model baking. Verify a new `modelGeneration` and `sequence`. For additional snapshots update the marker again. The probe never clicks controls, changes levels or writes blocks.
5. Recheck the release in a separate client without the QA JAR. Retain the production JAR's hash and screenshots from the same test arena. The model walk, UI observation and actual screenshots are complementary checks.

The following commands run from the workspace root with Python 3.10+. Replace the sample filenames and capture directory with the recorded observations.

```sh
python3 -B tools/client/registrations.py
python3 -B tools/client/check.py creative.json --creative --multiplayer --out client-check.json
python3 -B tools/client/check.py reloaded.json --before creative.json --multiplayer --out reload-check.json
python3 -B tools/client/controls.py creative.json
python3 -B tools/client/sequence.py capture-directory/data --out client-sequence.json
python3 -B tools/client/frames.py capture-directory --out screenshot-check.json
```

`registrations.py` expands the Java family arrays against the frozen Fabric data. This is a static comparison. `check.py` compares the live client observations independently. It checks each ID, state and render layer, mapped interactions, tint handlers and both the creative tab and search index once populated. `--creative` requires populated search results, `--multiplayer` requires a separate server and `--loaded-biomes 2` requires two distinct biomes in loaded chunks. `--before` verifies that the later sample actually came from a new model bake, then compares models, sprites, tint defaults, adjacency and data maps. It assumes unchanged packs. `controls.py` mutates copies of a real observation in memory and requires the checker to reject each one.

`sequence.py` evaluates seven client reports in the same run, from `client-initial.json` through `client-synced.json`. It checks every in-range mod cell in `tools/qa/fixture.py` against the observed client state. It compares each specified property and permits the engine to derive unspecified connections. It also verifies the first 45 slots of the open VBP tab, the five placed grass and leaf shapes as the live biome changes from desert to jungle, and stability of the model and map observations through resource and server data reloads.

The client walks all 196,171 states, including 78,392 waterlogged states and 20,416 door-half states. It inspects every baked model, each render layer, six faces and the unculled quads with seed 42, plus item passes and particle sprites. A zero-geometry wall with no post and no side connections selects no part by design. It is counted separately for both waterlogged settings on each of 313 walls. A missing model, particle, quad sprite, unexpected empty model or untranslated item fails the checker. The probe separately labels colours from nearby loaded chunks and four real biome registry values in controlled views, and separately records the actual blocks around the player. The adjacency fixture records both directed faces of eight glass neighbour cases without modifying the world.

`frames.py` uses Pillow and the fixed 1280 × 800 arena views. It checks every PNG in the directory for exact and shaded magenta, verifies the changing face of a stripped stair and an opened door, measures foliage and grass tint differences, and compares the same static foreground across resource reload. Reload tolerance allows up to 2% of sampled pixels to change by at least 16 channel units and a mean absolute error of at most 2 units per channel. It also checks the copper stair colour, visible sky and ground through glass, hotbar colour diversity, and the transition between the creative tab and search. These are targeted checks for the supplied camera positions. Inspect the screenshots and client logs as well.
