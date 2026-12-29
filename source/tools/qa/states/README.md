# Comparing state geometry and behavior

Run the standalone GameTests first. From the directory containing `port/` and `tools/`, use Python 3.11 or later.

```sh
python3 -B tools/qa/states/test_compare.py
python3 -B tools/qa/states/compare.py port/run/gametest/vbpqa-states.tsv.gz --out state-diff.json
```

The same comparator accepts the table written to the dedicated server's working directory by the separate QA mod with `-Dvbpqa.states=true`. The production JAR has no instrumentation. Exit 1 means a difference or incomplete coverage. Malformed or duplicate rows also fail.

## Reference

`fabric-states.tsv.gz` comes from the verified, published Fabric build. Follow [the baseline instructions](../../parity/README.md) first to populate the verified bootstrap cache. Then, with a matching authorized server bundle, repeat the observation and compare it to the frozen input.

```sh
python3 -B tools/qa/states/reference.py --jdk "$JAVA_HOME" --server .work/vanilla/server.jar --work .work/states-validation
python3 -B tools/qa/states/compare.py .work/states-validation/run/fabric-states.tsv.gz --out repeated-fabric.json
```

The observer finishes registry initialization and the same block cache rebuild that Minecraft performs on tag refresh. Taking measurements earlier leaves waterlogged mod blocks reporting empty fluid and incorrectly reports no ticking. Two independent initializations produced identical files. The SHA-256 of the decompressed UTF-8 table with LF endings is `714e246aba3cb0efb866d0b02953de7abcabebe73239a5c6f3475eed71b6cab3`.

## Measurements

The key is the fully qualified block ID and sorted serialized property assignments. Rows are sorted by key. Each of the 196,171 states has 39 additional fields. Each box is encoded as one tuple of six coordinates. Comparisons sort the resulting list of boxes. The order within a box is minimum x, y, z followed by maximum x, y, z.

- Six voxel shapes cover outline, collision, occlusion, support, interaction and camera.
- Nine fields cover fluid ID and amount, light emission, light blocked, skylight, shade, redstone conduction, solid rendering, random ticks and signal source.
- Each of the six faces has signal, direct signal, sturdy status and culling against an identical state.

Both implementations use an empty world at the origin, with no collision entity. These measurements include 78,392 source-water states and 11,290 randomly ticking states. Neighbor and player behavior require separate in-world tests. See the interaction suite for the larger glass adjacency matrix.
