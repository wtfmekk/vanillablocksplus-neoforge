# YES AI WAS USED

## Vanilla+ Blocks 2.1.0-fixed.1

Neoforge port of https://github.com/Fellteros/vanillablocksplus

[Download the mod JAR](https://github.com/wtfmekk/vanillablocksplus-neoforge/releases/download/v2.1.0-fixed.1/vanillablocksplus-neoforge-1.21.1-2.1.0-fixed.1.jar) · [Release notes](https://github.com/wtfmekk/vanillablocksplus-neoforge/releases/tag/v2.1.0-fixed.1) · [Browse the source](source/port/) · [Source ZIP](https://raw.githubusercontent.com/wtfmekk/vanillablocksplus-neoforge/v2.1.0-fixed.1/VanillaBlocksPlus-NeoForge-1.21.1-2.1.0-fixed.1-sources.zip)

This unofficial port of Fellter’s Vanilla+ Blocks targets **Minecraft Java 1.21.1**, **NeoForge 21.1.269** and **Java 21**.

### Install

1. Back up your world and close the game or server.
2. Put the downloaded JAR in the profile’s `mods/` folder. For multiplayer, install the same JAR on both the client and server.
3. Remove any previous Vanilla+ Blocks JAR from those folders. Both builds use the same mod ID.

The release ZIP contains the source, build tools and test suite. Use the JAR from Releases to play.

### What changed

- Repaired 567 recipe unlocks and resolved 47 recipe conflicts with the standard game data.
- Added 193 missing loot tables and corrected the unwaxed cut copper door drop.
- Added two cobblestone recipes so players can make the inputs for stone button and pressure plate smelting.

**Upgrading an existing world**

If a player previously completed an advancement but missed the recipe, an operator can run the following command with that player online. Replace `PlayerName` with their username. New worlds need no recovery command.

```mcfunction
/execute as PlayerName run function vanillablocksplus:recover_recipes
```

### Build and test

Install JDK 21 and run these commands from the repository root. The Gradle wrapper downloads its dependencies on the first build.

```sh
cd source/port
./gradlew --max-workers=4 clean build
```

On Windows, use `.\gradlew.bat --max-workers=4 clean build`. The production JAR appears in `source/port/build/libs/`.

To run the GameTests, extract the release ZIP linked above and run `./gradlew --max-workers=4 qaJar runGameTestServer` from its `port/` directory. The main branch contains only the production project.

This version passed 39 GameTests, 37 release checks and seven installed client/server scenarios. Tests used the pinned versions, standard packs and supplied ingredients. Other mods and data packs may introduce new conflicts.

See the [release README](https://github.com/wtfmekk/vanillablocksplus-neoforge/blob/v2.1.0-fixed.1/source/README.md) for build details and the [verification guide](https://github.com/wtfmekk/vanillablocksplus-neoforge/blob/v2.1.0-fixed.1/source/tools/fixes/README.md) for recipe, progression and drop checks.

### SHA-256

```text
3051ce2423ac685a14af3ad240d50e84ae2dc13819466e8ee4adf5c796b786a7  vanillablocksplus-neoforge-1.21.1-2.1.0-fixed.1.jar
de23bb796ca30fd953b37a6b816564faa8f76dd56f98e81ace4d3c90fcd92cd9  VanillaBlocksPlus-NeoForge-1.21.1-2.1.0-fixed.1-sources.zip
```

### Credits and licenses

Fellter created [the original Fabric mod](https://github.com/Fellteros/vanillablocksplus/tree/5e2ed75b9176745abc337834a3c69971212fcac9). The upstream [license](source/port/LICENSE) and README specify CC BY-NC 4.0, while the Fabric metadata lists CC0. The port retains the CC BY-NC 4.0 notice. The glass stairs credit Mo’ Glass by Wurst-Imperium and contributors. See the [GPLv3 notice](source/port/notices/Mo-Glass-LICENSE.txt) and [attribution and modification notes](source/port/NOTICE.md) for details.
