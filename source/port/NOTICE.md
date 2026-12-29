# Vanilla+ Blocks 2.1.0

Fellter created Vanilla+ Blocks. The original source is [Fellteros/vanillablocksplus, branch 2.1.0](https://github.com/Fellteros/vanillablocksplus/tree/5e2ed75b9176745abc337834a3c69971212fcac9). The comparison release is [Modrinth e7oYqb0e](https://modrinth.com/mod/vanilla-plus-blocks/version/e7oYqb0e).

This unofficial local adaptation targets Minecraft 1.21.1 and NeoForge. It replaces Fabric entry points, mappings, registration, mixins, client integration and data providers with Java 21 code, native registries, events, data maps and converted resources. It includes test and generation tools in the source distribution. This port does not imply an endorsement by the original author.

The upstream LICENSE and README identify [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). The original fabric.mod.json instead lists CC0-1.0 and links to https://github.com/Fellteros/vanillablocksplus-1.20.1.git. The discrepancy remains unresolved. This local port retains the original LICENSE and README, uses CC-BY-NC-4.0 in its metadata and makes no claim of CC0 permission.

The official NeoForged MDK template is covered by TEMPLATE_LICENSE.txt. Minecraft and NeoForge are separate prerequisites.

The original [glass stair implementation, line 195](https://github.com/Fellteros/vanillablocksplus/blob/5e2ed75b9176745abc337834a3c69971212fcac9/src/main/java/net/fellter/vanillablocksplus/custom_blocks/glass/GlassStairsBlock.java#L195) credits [Mo' Glass](https://github.com/Wurst-Imperium/Mo-Glass/blob/master/src/main/java/net/wurstclient/glass/GlassStairsBlock.java). Its [contemporary source](https://github.com/Wurst-Imperium/Mo-Glass/blob/dee6c6c10385f805bb5038f717de242057b36023/src/main/java/net/wurstclient/glass/GlassStairsBlock.java) carries © 2019–2024 Wurst-Imperium and contributors, GNU GPL version 3. See notices/Mo-Glass-LICENSE.txt. The glass face-culling behavior was adapted to Mojang names. The original credit is retained. This local package does not resolve the licensing of any combined work.

## Local fixes build 2.1.0-fixed.1

This build repairs 567 recipe discovery links, separates conflicting crafting patterns and restores direct crafting alongside dyeing and smelting. It adds recipes for two cobblestone inputs, supplies 193 missing loot tables and corrects the unwaxed cut copper door. The optional player function restores previously earned recipe rewards on request. The nine bedrock shapes now use their own loot keys and keep their unbreakable properties. The registry namespace and block and item identifiers are unchanged from the local NeoForge port. See the accompanying changes and test reports for details.
