# Required constructors for custom shapes

Each constructor is public. Names and argument order come from the pinned source. Types use Mojang names for Minecraft 1.21.1. Classes with no upstream registrations are omitted. Both redstone ore walls are plain `WallBlock` instances.

## `vanillablocksplus.block.physics`

```java
FallingButtonBlock(BlockSetType blockSetType, int pressTicks, BlockBehaviour.Properties settings)
FallingDoorBlock(BlockSetType blockSetType, BlockBehaviour.Properties settings)
FallingFenceBlock(BlockBehaviour.Properties settings)
FallingFenceGateBlock(WoodType type, BlockBehaviour.Properties settings)
FallingPressurePlateBlock(BlockSetType type, BlockBehaviour.Properties settings)
FallingSlabBlock(BlockBehaviour.Properties settings)
FallingStairsBlock(BlockState baseBlockState, BlockBehaviour.Properties settings)
FallingTrapdoorBlock(BlockSetType type, BlockBehaviour.Properties settings)
FallingWallBlock(BlockBehaviour.Properties settings)

ConcretePowderButtonBlock(BlockSetType blockSetType, int pressTicks, BlockBehaviour.Properties settings, Block hardened)
ConcretePowderDoorBlock(BlockSetType type, BlockBehaviour.Properties settings, Block hardened)
ConcretePowderFenceBlock(BlockBehaviour.Properties settings, Block hardened)
ConcretePowderFenceGateBlock(WoodType type, BlockBehaviour.Properties settings, Block hardened)
ConcretePowderPressurePlateBlock(BlockSetType type, BlockBehaviour.Properties settings, Block hardened)
ConcretePowderSlabBlock(BlockBehaviour.Properties settings, Block hardened)
ConcretePowderStairsBlock(BlockState baseBlockState, BlockBehaviour.Properties settings, Block hardened)
ConcretePowderTrapdoorBlock(BlockSetType type, BlockBehaviour.Properties settings, Block hardened)
ConcretePowderWallBlock(BlockBehaviour.Properties settings, Block hardened)

SpongeButtonBlock(BlockSetType blockSetType, int pressTicks, BlockBehaviour.Properties settings)
SpongeFenceBlock(BlockBehaviour.Properties settings)
SpongeFenceGateBlock(WoodType type, BlockBehaviour.Properties settings)
SpongePressurePlateBlock(BlockSetType type, BlockBehaviour.Properties settings)
SpongeSlabBlock(BlockBehaviour.Properties settings)
SpongeStairsBlock(BlockState baseBlockState, BlockBehaviour.Properties settings)
SpongeTrapdoorBlock(BlockSetType type, BlockBehaviour.Properties settings)
SpongeWallBlock(BlockBehaviour.Properties settings)

WetSpongeButtonBlock(BlockSetType blockSetType, int pressTicks, BlockBehaviour.Properties settings)
WetSpongeFenceBlock(BlockBehaviour.Properties settings)
WetSpongeFenceGateBlock(WoodType type, BlockBehaviour.Properties settings)
WetSpongePressurePlateBlock(BlockSetType type, BlockBehaviour.Properties settings)
WetSpongeSlabBlock(BlockBehaviour.Properties settings)
WetSpongeStairsBlock(BlockState baseBlockState, BlockBehaviour.Properties settings)
WetSpongeTrapdoorBlock(BlockSetType type, BlockBehaviour.Properties settings)
WetSpongeWallBlock(BlockBehaviour.Properties settings)

SlimeButtonBlock(BlockSetType blockSetType, int pressTicks, BlockBehaviour.Properties settings)
SlimeDoorBlock(BlockSetType blockSetType, BlockBehaviour.Properties settings)
SlimeFenceBlock(BlockBehaviour.Properties settings)
SlimeFenceGateBlock(WoodType type, BlockBehaviour.Properties settings)
SlimePressurePlateBlock(BlockSetType type, BlockBehaviour.Properties settings)
SlimeSlabBlock(BlockBehaviour.Properties settings)
SlimeStairsBlock(BlockState baseBlockState, BlockBehaviour.Properties settings)
SlimeTrapdoorBlock(BlockSetType type, BlockBehaviour.Properties settings)
SlimeWallBlock(BlockBehaviour.Properties settings)
```

## `vanillablocksplus.block.interaction`

```java
OxidizableButtonBlock(WeatheringCopper.WeatherState oxidationLevel, BlockSetType blockSetType, int pressTicks, BlockBehaviour.Properties settings)
OxidizableFenceBlock(WeatheringCopper.WeatherState oxidationLevel, BlockBehaviour.Properties settings)
OxidizableFenceGateBlock(WeatheringCopper.WeatherState oxidationLevel, WoodType type, BlockBehaviour.Properties settings)
OxidizablePressurePlateBlock(WeatheringCopper.WeatherState oxidationLevel, BlockSetType type, BlockBehaviour.Properties settings)
OxidizableWallBlock(WeatheringCopper.WeatherState oxidationLevel, BlockBehaviour.Properties settings)

GlassButtonBlock(BlockSetType blockSetType, int pressTicks, BlockBehaviour.Properties settings)
GlassDoorBlock(BlockSetType blockSetType, BlockBehaviour.Properties settings)
GlassFenceBlock(BlockBehaviour.Properties settings)
GlassFenceGateBlock(WoodType type, BlockBehaviour.Properties settings)
GlassPressurePlateBlock(BlockSetType type, BlockBehaviour.Properties settings)
GlassSlabBlock(BlockBehaviour.Properties settings)
GlassStairsBlock(BlockState baseBlockState, BlockBehaviour.Properties settings)
GlassTrapdoorBlock(BlockSetType type, BlockBehaviour.Properties settings)
GlassWallBlock(BlockBehaviour.Properties settings)

RedstoneButtonBlock(BlockSetType blockSetType, int pressTicks, BlockBehaviour.Properties settings)
RedstoneDoorBlock(BlockSetType blockSetType, BlockBehaviour.Properties settings)
RedstoneFenceBlock(BlockBehaviour.Properties settings)
RedstoneFenceGateBlock(WoodType type, BlockBehaviour.Properties settings)
RedstonePressurePlateBlock(BlockSetType type, BlockBehaviour.Properties settings)
RedstoneSlabBlock(BlockBehaviour.Properties settings)
RedstoneStairsBlock(BlockState baseBlockState, BlockBehaviour.Properties settings)
RedstoneTrapdoorBlock(BlockSetType blockSetType, BlockBehaviour.Properties settings)
RedstoneWallBlock(BlockBehaviour.Properties settings)

RedstoneOreButtonBlock(BlockSetType blockSetType, int pressTicks, BlockBehaviour.Properties settings)
RedstoneOreDoorBlock(BlockSetType blockSetType, BlockBehaviour.Properties settings)
RedstoneOreFenceBlock(BlockBehaviour.Properties settings)
RedstoneOreFenceGateBlock(WoodType type, BlockBehaviour.Properties settings)
RedstoneOrePressurePlateBlock(BlockSetType type, BlockBehaviour.Properties settings)
RedstoneOreSlabBlock(BlockBehaviour.Properties settings)
RedstoneOreStairsBlock(BlockState baseBlockState, BlockBehaviour.Properties settings)
RedstoneOreTrapdoorBlock(BlockSetType blockSetType, BlockBehaviour.Properties settings)
```
