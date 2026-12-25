# فهرس محتوى اللعبة وتقرير التقدم

هذا الملف يوثق المحتوى المعرّف في الكود الحالي، مع فصل العالم العادي عن الندر. أسماء القوائم هي أسماء الأنواع البرمجية، وقد تختلف عن الاسم المعروض للاعب. حدّث الفهرس عند إضافة قيم إلى التعريفات المشار إليها في نهاية الملف.

## ملخص المحتوى

- البايومات: **49** في العالم العادي و**5** في الندر. الاسم البديل `SnowyTundra` لا يضيف بايومًا مستقلًا.
- عناصر الحقيبة: **203** عناصر CraftItem صالحة، إضافة إلى **37** نوع أداة و**29** نوع درع (من دون القيم الحارسة `None` و`Count`).
- تعداد بلوكات العالم العادي يحتوي **843 حالة** أساسية شاملة `Air`، إضافة إلى 128 حالة للمقارن و64 حالة لغبار الجدار. وتضيف **43 عائلة أشكال** **516 حالة** مولّدة. تعداد بلوكات الندر يحتوي **34 حالة** شاملة `Air`.

## بلوكات العالم العادي

القائمة التالية تسرد أسماء حالات `Block` المعرفة مباشرة. حالات الأبواب والأسرّة والأشكال التي يولدها الكود موضحة بعد القائمة.

```text
`Air`, `Grass`, `Dirt`, `Stone`, `Sand`, `Wood`, `Leaves`
`Deepslate`, `CraftingTable`, `JungleLog`, `JungleLeaves`, `AcaciaLog`, `AcaciaLeaves`, `Cobblestone`
`CoalOre`, `IronOre`, `DeepslateCoalOre`, `DeepslateIronOre`, `Gravel`, `Bedrock`, `DiamondOre`
`DeepslateDiamondOre`, `Furnace`, `LitFurnace`, `Glass`, `Chest`, `DirtPath`, `Cactus`
`ShortGrass`, `TallGrass`, `TallGrassTop`, `Dandelion`, `Poppy`, `Fern`, `DeadBush`
`AzureBluet`, `OxeyeDaisy`, `Cornflower`, `RedTulip`, `Allium`, `Snow`, `SnowyGrass`
`Podzol`, `CoarseDirt`, `SpruceLog`, `SpruceLeaves`, `BirchLog`, `BirchLeaves`, `CherryLog`
`CherryLeaves`, `Sandstone`, `RedSand`, `Terracotta`, `OrangeTerracotta`, `YellowTerracotta`, `WhiteTerracotta`
`RedTerracotta`, `BrownTerracotta`, `LightGrayTerracotta`, `MossyCobblestone`, `LargeFern`, `LargeFernTop`, `LilyOfTheValley`
`PinkTulip`, `OrangeTulip`, `WhiteTulip`, `Lilac`, `LilacTop`, `Peony`, `PeonyTop`
`RoseBush`, `RoseBushTop`, `Sunflower`, `SunflowerTop`, `SnowLayer`, `Water`, `Seagrass`
`TallSeagrass`, `TallSeagrassTop`, `BedFootNorth`, `BedFootEast`, `BedFootSouth`, `BedFootWest`, `BedHeadNorth`
`BedHeadEast`, `BedHeadSouth`, `BedHeadWest`, `Fire`, `CopperOre`, `DeepslateCopperOre`, `GoldOre`
`DeepslateGoldOre`, `WaterFlow1`, `WaterFlow2`, `WaterFlow3`, `WaterFlow4`, `WaterFlow5`, `WaterFlow6`
`WaterFlow7`, `WaterFall`, `Farmland`, `MoistFarmland`, `WheatStage0`, `WheatStage1`, `WheatStage2`
`WheatStage3`, `WheatStage4`, `WheatStage5`, `WheatStage6`, `WheatStage7`, `CarrotStage0`, `CarrotStage1`
`CarrotStage2`, `CarrotStage3`, `CarrotStage4`, `CarrotStage5`, `CarrotStage6`, `CarrotStage7`, `PotatoStage0`
`PotatoStage1`, `PotatoStage2`, `PotatoStage3`, `PotatoStage4`, `PotatoStage5`, `PotatoStage6`, `PotatoStage7`
`DripstoneBlock`, `PointedDripstoneUpTip`, `PointedDripstoneUpFrustum`, `PointedDripstoneDownTip`, `PointedDripstoneDownFrustum`, `AmethystBlock`, `BuddingAmethyst`
`Calcite`, `SmoothBasalt`, `SmallAmethystBud`, `MediumAmethystBud`, `LargeAmethystBud`, `AmethystCluster`, `Clay`
`TubeCoralBlock`, `BrainCoralBlock`, `BubbleCoralBlock`, `FireCoralBlock`, `HornCoralBlock`, `Kelp`, `KelpPlant`
`SeaPickle`, `TubeCoral`, `BrainCoral`, `BubbleCoral`, `FireCoral`, `HornCoral`, `TubeCoralFan`
`BrainCoralFan`, `BubbleCoralFan`, `FireCoralFan`, `HornCoralFan`, `PointedDripstoneUpTipMerge`, `PointedDripstoneUpMiddle`, `PointedDripstoneUpBase`
`PointedDripstoneDownTipMerge`, `PointedDripstoneDownMiddle`, `PointedDripstoneDownBase`, `LilyPad`, `Vine`, `Ice`, `BirchPlanks`
`LeafLitter`, `Bush`, `BeeNest`, `CactusFlower`, `FireflyBush`, `SugarCane`, `SweetBerryBush0`
`SweetBerryBush1`, `SweetBerryBush2`, `SweetBerryBush3`, `Wildflowers`, `RedMushroom`, `BrownMushroom`, `DarkOakLog`
`DarkOakLeaves`, `DarkOakPlanks`, `BrownMushroomBlock`, `RedMushroomBlock`, `MushroomStem`, `MushroomBlockInside`, `DriedKelpBlock`
`MudBlock`, `BrickBlock`, `FlowerPot`, `OakDoorBottomNorthClosed`, `OakDoorBottomEastClosed`, `OakDoorBottomSouthClosed`, `OakDoorBottomWestClosed`
`OakDoorBottomNorthOpen`, `OakDoorBottomEastOpen`, `OakDoorBottomSouthOpen`, `OakDoorBottomWestOpen`, `OakDoorTopNorthClosed`, `OakDoorTopEastClosed`, `OakDoorTopSouthClosed`
`OakDoorTopWestClosed`, `OakDoorTopNorthOpen`, `OakDoorTopEastOpen`, `OakDoorTopSouthOpen`, `OakDoorTopWestOpen`, `OakTrapdoorNorthClosed`, `OakTrapdoorEastClosed`
`OakTrapdoorSouthClosed`, `OakTrapdoorWestClosed`, `OakTrapdoorNorthOpen`, `OakTrapdoorEastOpen`, `OakTrapdoorSouthOpen`, `OakTrapdoorWestOpen`, `CopperBlock`
`ExposedCopperBlock`, `WeatheredCopperBlock`, `OxidizedCopperBlock`, `CutCopperBlock`, `ExposedCutCopperBlock`, `WeatheredCutCopperBlock`, `OxidizedCutCopperBlock`
`ChiseledCopperBlock`, `ExposedChiseledCopperBlock`, `WeatheredChiseledCopperBlock`, `OxidizedChiseledCopperBlock`, `StrippedJungleLog`, `StrippedAcaciaLog`, `StrippedSpruceLog`
`StrippedBirchLog`, `StrippedCherryLog`, `StrippedDarkOakLog`, `DiamondBlock`, `CoalBlock`, `IronBlock`, `RawIronBlock`
`IronBars`, `IronChain`, `WhiteConcrete`, `OrangeConcrete`, `MagentaConcrete`, `LightBlueConcrete`, `YellowConcrete`
`LimeConcrete`, `PinkConcrete`, `GrayConcrete`, `LightGrayConcrete`, `CyanConcrete`, `PurpleConcrete`, `BlueConcrete`
`BrownConcrete`, `GreenConcrete`, `RedConcrete`, `BlackConcrete`, `WhiteConcretePowder`, `OrangeConcretePowder`, `MagentaConcretePowder`
`LightBlueConcretePowder`, `YellowConcretePowder`, `LimeConcretePowder`, `PinkConcretePowder`, `GrayConcretePowder`, `LightGrayConcretePowder`, `CyanConcretePowder`
`PurpleConcretePowder`, `BlueConcretePowder`, `BrownConcretePowder`, `GreenConcretePowder`, `RedConcretePowder`, `BlackConcretePowder`, `SprucePlanks`
`MangrovePlanks`, `CherryPlanks`, `PaleOakPlanks`, `BambooPlanks`, `CrimsonPlanks`, `WarpedPlanks`, `PoplarPlanks`
`Mycelium`, `BrewingStand`, `Diorite`, `Andesite`, `Tuff`, `LapisOre`, `DeepslateLapisOre`
`RedstoneOre`, `DeepslateRedstoneOre`, `Melon`, `SlimeBlock`, `OchreFroglight`, `PearlescentFroglight`, `VerdantFroglight`
`OakFence`, `SpruceFence`, `BirchFence`, `JungleFence`, `AcaciaFence`, `DarkOakFence`, `MangroveFence`
`CherryFence`, `PaleOakFence`, `BambooFence`, `CrimsonFence`, `WarpedFence`, `PoplarFence`, `OakFenceGateNorthClosed`
`OakFenceGateEastClosed`, `OakFenceGateSouthClosed`, `OakFenceGateWestClosed`, `OakFenceGateNorthOpen`, `OakFenceGateEastOpen`, `OakFenceGateSouthOpen`, `OakFenceGateWestOpen`
`SpruceFenceGateNorthClosed`, `SpruceFenceGateEastClosed`, `SpruceFenceGateSouthClosed`, `SpruceFenceGateWestClosed`, `SpruceFenceGateNorthOpen`, `SpruceFenceGateEastOpen`, `SpruceFenceGateSouthOpen`
`SpruceFenceGateWestOpen`, `BirchFenceGateNorthClosed`, `BirchFenceGateEastClosed`, `BirchFenceGateSouthClosed`, `BirchFenceGateWestClosed`, `BirchFenceGateNorthOpen`, `BirchFenceGateEastOpen`
`BirchFenceGateSouthOpen`, `BirchFenceGateWestOpen`, `JungleFenceGateNorthClosed`, `JungleFenceGateEastClosed`, `JungleFenceGateSouthClosed`, `JungleFenceGateWestClosed`, `JungleFenceGateNorthOpen`
`JungleFenceGateEastOpen`, `JungleFenceGateSouthOpen`, `JungleFenceGateWestOpen`, `AcaciaFenceGateNorthClosed`, `AcaciaFenceGateEastClosed`, `AcaciaFenceGateSouthClosed`, `AcaciaFenceGateWestClosed`
`AcaciaFenceGateNorthOpen`, `AcaciaFenceGateEastOpen`, `AcaciaFenceGateSouthOpen`, `AcaciaFenceGateWestOpen`, `DarkOakFenceGateNorthClosed`, `DarkOakFenceGateEastClosed`, `DarkOakFenceGateSouthClosed`
`DarkOakFenceGateWestClosed`, `DarkOakFenceGateNorthOpen`, `DarkOakFenceGateEastOpen`, `DarkOakFenceGateSouthOpen`, `DarkOakFenceGateWestOpen`, `MangroveFenceGateNorthClosed`, `MangroveFenceGateEastClosed`
`MangroveFenceGateSouthClosed`, `MangroveFenceGateWestClosed`, `MangroveFenceGateNorthOpen`, `MangroveFenceGateEastOpen`, `MangroveFenceGateSouthOpen`, `MangroveFenceGateWestOpen`, `CherryFenceGateNorthClosed`
`CherryFenceGateEastClosed`, `CherryFenceGateSouthClosed`, `CherryFenceGateWestClosed`, `CherryFenceGateNorthOpen`, `CherryFenceGateEastOpen`, `CherryFenceGateSouthOpen`, `CherryFenceGateWestOpen`
`PaleOakFenceGateNorthClosed`, `PaleOakFenceGateEastClosed`, `PaleOakFenceGateSouthClosed`, `PaleOakFenceGateWestClosed`, `PaleOakFenceGateNorthOpen`, `PaleOakFenceGateEastOpen`, `PaleOakFenceGateSouthOpen`
`PaleOakFenceGateWestOpen`, `BambooFenceGateNorthClosed`, `BambooFenceGateEastClosed`, `BambooFenceGateSouthClosed`, `BambooFenceGateWestClosed`, `BambooFenceGateNorthOpen`, `BambooFenceGateEastOpen`
`BambooFenceGateSouthOpen`, `BambooFenceGateWestOpen`, `CrimsonFenceGateNorthClosed`, `CrimsonFenceGateEastClosed`, `CrimsonFenceGateSouthClosed`, `CrimsonFenceGateWestClosed`, `CrimsonFenceGateNorthOpen`
`CrimsonFenceGateEastOpen`, `CrimsonFenceGateSouthOpen`, `CrimsonFenceGateWestOpen`, `WarpedFenceGateNorthClosed`, `WarpedFenceGateEastClosed`, `WarpedFenceGateSouthClosed`, `WarpedFenceGateWestClosed`
`WarpedFenceGateNorthOpen`, `WarpedFenceGateEastOpen`, `WarpedFenceGateSouthOpen`, `WarpedFenceGateWestOpen`, `PoplarFenceGateNorthClosed`, `PoplarFenceGateEastClosed`, `PoplarFenceGateSouthClosed`
`PoplarFenceGateWestClosed`, `PoplarFenceGateNorthOpen`, `PoplarFenceGateEastOpen`, `PoplarFenceGateSouthOpen`, `PoplarFenceGateWestOpen`, `Stonecutter`, `MangroveLog`
`StrippedMangroveLog`, `MangroveLeaves`, `MangroveRoots`, `MuddyMangroveRoots`, `MangrovePropagule`, `HayBlock`, `StoneBricks`
`ChiseledStoneBricks`, `CopperGrate`, `ExposedCopperGrate`, `WeatheredCopperGrate`, `OxidizedCopperGrate`, `ChiseledSandstone`, `CutSandstone`
`SmoothSandstone`, `RedSandstone`, `ChiseledRedSandstone`, `CutRedSandstone`, `CobbledDeepslate`, `ChiseledDeepslate`, `PolishedDeepslate`
`DeepslateBricks`, `CrackedDeepslateBricks`, `DeepslateTiles`, `CrackedDeepslateTiles`, `PolishedGranite`, `PolishedAndesite`, `PolishedDiorite`
`ChiseledTuff`, `PolishedTuff`, `TuffBricks`, `ChiseledTuffBricks`, `BlueIce`, `PackedIce`, `PowderSnow`
`RawCopperBlock`, `Torch`, `RedstoneBlock`, `LapisBlock`, `MagentaTerracotta`, `LightBlueTerracotta`, `LimeTerracotta`
`PinkTerracotta`, `GrayTerracotta`, `CyanTerracotta`, `PurpleTerracotta`, `BlueTerracotta`, `GreenTerracotta`, `BlackTerracotta`
`WhiteGlazedTerracotta`, `OrangeGlazedTerracotta`, `MagentaGlazedTerracotta`, `LightBlueGlazedTerracotta`, `YellowGlazedTerracotta`, `LimeGlazedTerracotta`, `PinkGlazedTerracotta`
`GrayGlazedTerracotta`, `LightGrayGlazedTerracotta`, `CyanGlazedTerracotta`, `PurpleGlazedTerracotta`, `BlueGlazedTerracotta`, `BrownGlazedTerracotta`, `GreenGlazedTerracotta`
`RedGlazedTerracotta`, `BlackGlazedTerracotta`, `PaleOakLog`, `StrippedPaleOakLog`, `PaleOakLeaves`, `PaleMossBlock`, `PaleMossCarpet`
`PaleHangingMoss`, `PaleHangingMossTip`, `ClosedEyeblossom`, `OpenEyeblossom`, `CreakingHeart`, `CreakingHeartDormant`, `CreakingHeartAwake`
`OakSign0`, `OakSign1`, `OakSign2`, `OakSign3`, `OakSign4`, `OakSign5`, `OakSign6`
`OakSign7`, `OakSign8`, `OakSign9`, `OakSign10`, `OakSign11`, `OakSign12`, `OakSign13`
`OakSign14`, `OakSign15`, `SpruceSign0`, `SpruceSign1`, `SpruceSign2`, `SpruceSign3`, `SpruceSign4`
`SpruceSign5`, `SpruceSign6`, `SpruceSign7`, `SpruceSign8`, `SpruceSign9`, `SpruceSign10`, `SpruceSign11`
`SpruceSign12`, `SpruceSign13`, `SpruceSign14`, `SpruceSign15`, `BirchSign0`, `BirchSign1`, `BirchSign2`
`BirchSign3`, `BirchSign4`, `BirchSign5`, `BirchSign6`, `BirchSign7`, `BirchSign8`, `BirchSign9`
`BirchSign10`, `BirchSign11`, `BirchSign12`, `BirchSign13`, `BirchSign14`, `BirchSign15`, `JungleSign0`
`JungleSign1`, `JungleSign2`, `JungleSign3`, `JungleSign4`, `JungleSign5`, `JungleSign6`, `JungleSign7`
`JungleSign8`, `JungleSign9`, `JungleSign10`, `JungleSign11`, `JungleSign12`, `JungleSign13`, `JungleSign14`
`JungleSign15`, `AcaciaSign0`, `AcaciaSign1`, `AcaciaSign2`, `AcaciaSign3`, `AcaciaSign4`, `AcaciaSign5`
`AcaciaSign6`, `AcaciaSign7`, `AcaciaSign8`, `AcaciaSign9`, `AcaciaSign10`, `AcaciaSign11`, `AcaciaSign12`
`AcaciaSign13`, `AcaciaSign14`, `AcaciaSign15`, `DarkOakSign0`, `DarkOakSign1`, `DarkOakSign2`, `DarkOakSign3`
`DarkOakSign4`, `DarkOakSign5`, `DarkOakSign6`, `DarkOakSign7`, `DarkOakSign8`, `DarkOakSign9`, `DarkOakSign10`
`DarkOakSign11`, `DarkOakSign12`, `DarkOakSign13`, `DarkOakSign14`, `DarkOakSign15`, `MangroveSign0`, `MangroveSign1`
`MangroveSign2`, `MangroveSign3`, `MangroveSign4`, `MangroveSign5`, `MangroveSign6`, `MangroveSign7`, `MangroveSign8`
`MangroveSign9`, `MangroveSign10`, `MangroveSign11`, `MangroveSign12`, `MangroveSign13`, `MangroveSign14`, `MangroveSign15`
`CherrySign0`, `CherrySign1`, `CherrySign2`, `CherrySign3`, `CherrySign4`, `CherrySign5`, `CherrySign6`
`CherrySign7`, `CherrySign8`, `CherrySign9`, `CherrySign10`, `CherrySign11`, `CherrySign12`, `CherrySign13`
`CherrySign14`, `CherrySign15`, `PaleOakSign0`, `PaleOakSign1`, `PaleOakSign2`, `PaleOakSign3`, `PaleOakSign4`
`PaleOakSign5`, `PaleOakSign6`, `PaleOakSign7`, `PaleOakSign8`, `PaleOakSign9`, `PaleOakSign10`, `PaleOakSign11`
`PaleOakSign12`, `PaleOakSign13`, `PaleOakSign14`, `PaleOakSign15`, `BambooSign0`, `BambooSign1`, `BambooSign2`
`BambooSign3`, `BambooSign4`, `BambooSign5`, `BambooSign6`, `BambooSign7`, `BambooSign8`, `BambooSign9`
`BambooSign10`, `BambooSign11`, `BambooSign12`, `BambooSign13`, `BambooSign14`, `BambooSign15`, `CrimsonSign0`
`CrimsonSign1`, `CrimsonSign2`, `CrimsonSign3`, `CrimsonSign4`, `CrimsonSign5`, `CrimsonSign6`, `CrimsonSign7`
`CrimsonSign8`, `CrimsonSign9`, `CrimsonSign10`, `CrimsonSign11`, `CrimsonSign12`, `CrimsonSign13`, `CrimsonSign14`
`CrimsonSign15`, `WarpedSign0`, `WarpedSign1`, `WarpedSign2`, `WarpedSign3`, `WarpedSign4`, `WarpedSign5`
`WarpedSign6`, `WarpedSign7`, `WarpedSign8`, `WarpedSign9`, `WarpedSign10`, `WarpedSign11`, `WarpedSign12`
`WarpedSign13`, `WarpedSign14`, `WarpedSign15`, `PoplarSign0`, `PoplarSign1`, `PoplarSign2`, `PoplarSign3`
`PoplarSign4`, `PoplarSign5`, `PoplarSign6`, `PoplarSign7`, `PoplarSign8`, `PoplarSign9`, `PoplarSign10`
`PoplarSign11`, `PoplarSign12`, `PoplarSign13`, `PoplarSign14`, `PoplarSign15`, `OakWallSignSouth`, `OakWallSignEast`
`OakWallSignNorth`, `OakWallSignWest`, `SpruceWallSignSouth`, `SpruceWallSignEast`, `SpruceWallSignNorth`, `SpruceWallSignWest`, `BirchWallSignSouth`
`BirchWallSignEast`, `BirchWallSignNorth`, `BirchWallSignWest`, `JungleWallSignSouth`, `JungleWallSignEast`, `JungleWallSignNorth`, `JungleWallSignWest`
`AcaciaWallSignSouth`, `AcaciaWallSignEast`, `AcaciaWallSignNorth`, `AcaciaWallSignWest`, `DarkOakWallSignSouth`, `DarkOakWallSignEast`, `DarkOakWallSignNorth`
`DarkOakWallSignWest`, `MangroveWallSignSouth`, `MangroveWallSignEast`, `MangroveWallSignNorth`, `MangroveWallSignWest`, `CherryWallSignSouth`, `CherryWallSignEast`
`CherryWallSignNorth`, `CherryWallSignWest`, `PaleOakWallSignSouth`, `PaleOakWallSignEast`, `PaleOakWallSignNorth`, `PaleOakWallSignWest`, `BambooWallSignSouth`
`BambooWallSignEast`, `BambooWallSignNorth`, `BambooWallSignWest`, `CrimsonWallSignSouth`, `CrimsonWallSignEast`, `CrimsonWallSignNorth`, `CrimsonWallSignWest`
`WarpedWallSignSouth`, `WarpedWallSignEast`, `WarpedWallSignNorth`, `WarpedWallSignWest`, `PoplarWallSignSouth`, `PoplarWallSignEast`, `PoplarWallSignNorth`
`PoplarWallSignWest`, `TurtleEgg1`, `TurtleEgg1Cracked`, `TurtleEgg1VeryCracked`, `TurtleEgg2`, `TurtleEgg2Cracked`, `TurtleEgg2VeryCracked`
`TurtleEgg3`, `TurtleEgg3Cracked`, `TurtleEgg3VeryCracked`, `TurtleEgg4`, `TurtleEgg4Cracked`, `TurtleEgg4VeryCracked`, `MossBlock`
`MossCarpet`, `RootedDirt`, `HangingRoots`, `Azalea`, `FloweringAzalea`, `AzaleaLeaves`, `FloweringAzaleaLeaves`
`CaveVines`, `CaveVinesLit`, `CaveVinesPlant`, `CaveVinesPlantLit`, `SporeBlossom`, `BigDripleaf`, `BigDripleafStem`
`SmallDripleaf`, `SmallDripleafTop`, `Obsidian`, `NetherPortalX`, `NetherPortalZ`, `Netherrack`, `PaleOakWood`
`StrippedPaleOakWood`, `Lava`, `LavaFlow1`, `LavaFlow2`, `LavaFlow3`, `LavaFall`, `CartographyTable`
`Composter`, `ComposterLevel1`, `ComposterLevel2`, `ComposterLevel3`, `ComposterLevel4`, `ComposterLevel5`, `ComposterLevel6`
`ComposterReady`, `Barrel`, `BarrelOpen`, `BlastFurnace`, `Smoker`, `FletchingTable`, `Grindstone`
`Loom`, `Lectern`, `Cauldron`, `Lantern`, `Bookshelf`, `JackOLantern`, `Pumpkin`
`CarvedPumpkin`, `BeetrootStage0`, `BeetrootStage1`, `BeetrootStage2`, `BeetrootStage3`, `SmoothStone`, `SmoothStoneSlab`
`WhiteWool`, `OrangeWool`, `MagentaWool`, `LightBlueWool`, `YellowWool`, `LimeWool`, `PinkWool`
`GrayWool`, `LightGrayWool`, `CyanWool`, `PurpleWool`, `BlueWool`, `BrownWool`, `GreenWool`
`RedWool`, `BlackWool`, `OakSapling`, `SpruceSapling`, `BirchSapling`, `DarkOakSapling`, `CherrySapling`
`PaleOakSapling`, `LitBlastFurnace`, `LitSmoker`
```

### الحالات المولّدة

- **الأسِرّة الملوّنة:** لكل لون من `White، Orange، Magenta، LightBlue، Yellow، Lime، Pink، Gray، LightGray، Cyan، Purple، Blue، Brown، Green، Red، Black` ثماني حالات: `BedFoot` و`BedHead`، وكل منهما باتجاه `North/East/South/West`.

- **الأبواب الخشبية:** لكل نوع من `Spruce، Birch، Jungle، Acacia، DarkOak، Mangrove، Cherry، PaleOak، Bamboo، Crimson، Warped، Poplar` حالات الباب السفلي والعلوي، بأربعة اتجاهات وحالتي `Closed/Open`.

- **الأبواب المعدنية:** `Iron`, `Copper`, `ExposedCopper`, `WeatheredCopper`, `OxidizedCopper` لها حالات الباب السفلي والعلوي بالاتجاهات الأربعة وحالتي الفتح والإغلاق.

- **الأبواب الخشبية والفخاخ:** لكل نوع خشب مذكور أعلاه 8 حالات Trapdoor (أربعة اتجاهات × مفتوح/مغلق)، كما أن `Oak` له الحالات نفسها معرفة مباشرة.

- **الأشكال المولّدة:** `ShapedBlocks.hpp` يولّد 12 حالة لكل عائلة: slab سفلي/علوي/مزدوج، 8 حالات درج (4 اتجاهات × نصفين)، وحالة wall عند دعمها. العائلات: Stone، Cobblestone، Mossy Cobblestone، Stone Brick، Sandstone، Cut Sandstone، Smooth Sandstone، Red Sandstone، Cut Red Sandstone، Granite، Polished Granite، Diorite، Polished Diorite، Andesite، Polished Andesite، Cobbled Deepslate، Polished Deepslate، Deepslate Brick، Deepslate Tile، Tuff، Polished Tuff، Tuff Brick، Brick، Cut Copper، Exposed Cut Copper، Weathered Cut Copper، Oxidized Cut Copper، Oak، Spruce، Birch، Jungle، Acacia، Dark Oak، Mangrove، Cherry، Pale Oak، Bamboo، Crimson، Warped، Poplar.

- تُخزّن بعض الأشكال واتجاهات الأبواب والإشارات كحالات رقمية متتابعة، لا كأسماء منفردة في `enum`؛ لذلك ترد هنا كمجموعات توليد بدل تكرار كل حالة.
- للمقارن 128 حالة (4 اتجاهات × وضعين × 16 مستوى خرج)، ولغبار الردستون الجداري 64 حالة (4 أوجه تثبيت × 16 مستوى إشارة).


## بلوكات الندر

```text
`Air`, `Netherrack`, `NetherQuartzOre`, `SoulSand`, `Bedrock`, `SoulSoil`, `Glowstone`
`NetherGoldOre`, `Lava`, `Gravel`, `Basalt`, `Blackstone`, `WarpedNylium`, `WarpedStem`
`WarpedWartBlock`, `Shroomlight`, `WarpedFungus`, `WarpedRoots`, `NetherSprouts`, `TwistingVines`, `TwistingVinesPlant`
`CrimsonNylium`, `CrimsonStem`, `NetherWartBlock`, `CrimsonFungus`, `CrimsonRoots`, `AncientDebris`, `MagmaBlock`
`NetherBricks`, `BoneBlock`, `BoneBlockX`, `BoneBlockZ`, `SoulFire`, `BlazeSpawner`
```


## بايومات العالم العادي

```text
`Plains`, `Forest`, `Desert`, `Mountains`, `Jungle`, `Savanna`, `SnowyPlains`, `Taiga`
`BirchForest`, `Badlands`, `CherryGrove`, `SnowyTaiga`, `FlowerForest`, `Meadow`, `OldGrowthTaiga`, `IceSpikes`
`Grove`, `SnowySlopes`, `FrozenPeaks`, `JaggedPeaks`, `FrozenRiver`, `FrozenOcean`, `DeepFrozenOcean`, `OldGrowthPineTaiga`
`DarkForest`, `Beach`, `SnowyBeach`, `StonyShore`, `River`, `Ocean`, `ColdOcean`, `LukewarmOcean`
`WarmOcean`, `DeepOcean`, `DeepColdOcean`, `DeepLukewarmOcean`, `Swamp`, `SparseJungle`, `MushroomFields`, `WindsweptHills`
`OldGrowthBirchForest`, `MangroveSwamp`, `SunflowerPlains`, `PaleGarden`, `ErodedBadlands`, `BambooJungle`
`WindsweptSavanna`, `SavannaPlateau`, `StonyPeaks`
```


`SnowyTundra` اسم بديل لـ`SnowyPlains` في الكود، وليس بايومًا منفصلًا.


## بايومات الندر

```text
NetherWastes, SoulSandValley, BasaltDeltas, WarpedForest, CrimsonForest
```


## العناصر

### عناصر الحقيبة (CraftItem)

تشمل المواد والموارد والأطعمة والجرعات والحاويات والأدوات المساعدة، إضافة إلى الألواح والأبواب والأسِرّة والصوف الملوّن.

```text
`WoodenPlanks`, `Stick`, `CraftingTable`, `Chest`, `JunglePlanks`, `AcaciaPlanks`, `Coal`
`RawIron`, `Diamond`, `IronIngot`, `Furnace`, `Charcoal`, `RawBeef`, `RawMutton`
`CookedBeef`, `CookedMutton`, `RottenFlesh`, `WheatSeeds`, `Apple`, `Shield`, `Bed`
`Wool`, `Flint`, `FlintAndSteel`, `Gunpowder`, `Leather`, `RawPorkchop`, `CookedPorkchop`
`RawChicken`, `CookedChicken`, `RawRabbit`, `CookedRabbit`, `RawCopper`, `CopperIngot`, `RawGold`
`GoldIngot`, `Wheat`, `Carrot`, `Potato`, `RabbitFoot`, `Bucket`, `WaterBucket`
`Feather`, `Egg`, `BirchPlanks`, `SweetBerries`, `ArmadilloScute`, `Snowball`, `DriedKelp`
`Kelp`, `DarkOakPlanks`, `RawCod`, `RawSalmon`, `TropicalFish`, `CookedCod`, `CookedSalmon`
`InkSac`, `WhiteDye`, `OrangeDye`, `MagentaDye`, `LightBlueDye`, `YellowDye`, `LimeDye`
`PinkDye`, `GrayDye`, `LightGrayDye`, `CyanDye`, `PurpleDye`, `BlueDye`, `BrownDye`
`GreenDye`, `RedDye`, `BlackDye`, `ClayBall`, `Brick`, `FlowerPot`, `OakDoor`
`WhiteBed`, `OrangeBed`, `MagentaBed`, `LightBlueBed`, `YellowBed`, `LimeBed`, `PinkBed`
`GrayBed`, `LightGrayBed`, `CyanBed`, `PurpleBed`, `BlueBed`, `BrownBed`, `GreenBed`
`RedBed`, `BlackBed`, `WhiteWool`, `OrangeWool`, `MagentaWool`, `LightBlueWool`, `YellowWool`
`LimeWool`, `PinkWool`, `GrayWool`, `LightGrayWool`, `CyanWool`, `PurpleWool`, `BlueWool`
`BrownWool`, `GreenWool`, `RedWool`, `BlackWool`, `SprucePlanks`, `MangrovePlanks`, `CherryPlanks`
`PaleOakPlanks`, `BambooPlanks`, `CrimsonPlanks`, `WarpedPlanks`, `PoplarPlanks`, `SpruceDoor`, `BirchDoor`
`JungleDoor`, `AcaciaDoor`, `DarkOakDoor`, `MangroveDoor`, `CherryDoor`, `PaleOakDoor`, `BambooDoor`
`CrimsonDoor`, `WarpedDoor`, `PoplarDoor`, `BrewingStand`, `IronDoor`, `CopperDoor`, `ExposedCopperDoor`
`WeatheredCopperDoor`, `OxidizedCopperDoor`, `LapisLazuli`, `RedstoneDust`, `EmptyGlassBottle`, `NetherWart`, `WaterBottle`
`AwkwardPotion`, `Sugar`, `SugarCane`, `SpeedPotion`, `MelonSlice`, `GoldNugget`, `GlisteringMelonSlice`
`HealingPotion`, `MagmaCream`, `FireResistancePotion`, `NautilusShell`, `SlimeBall`, `GoldenCarrot`, `Pufferfish`
`Saddle`, `NightVisionPotion`, `RegenerationPotion`, `WaterBreathingPotion`, `JumpBoostPotion`, `MilkBucket`, `HorseArmorLeather`
`HorseArmorCopper`, `HorseArmorIron`, `HorseArmorGold`, `HorseArmorDiamond`, `HorseArmorNetherite`, `Bone`, `Arrow`
`String`, `SpiderEye`, `FermentedSpiderEye`, `SlownessPotion`, `HarmingPotion`, `WeaknessPotion`, `InvisibilityPotion`
`Bread`, `BakedPotato`, `PoisonousPotato`, `Bow`, `TurtleScute`, `GlowstoneDust`, `AxolotlBucket`
`CodBucket`, `SalmonBucket`, `PufferfishBucket`, `TropicalFishBucket`, `GlowBerries`, `TadpoleBucket`, `GoldenApple`
`Paper`, `BoneMeal`, `LavaBucket`, `CopperNugget`, `IronNugget`, `Book`, `Compass`, `EmptyMap`
`FilledMap`, `Hopper`, `PrismarineShard`, `PrismarineCrystals`, `Quartz`, `Comparator`
```


### الأدوات والأسلحة

```text
`WoodenPickaxe`, `WoodenAxe`, `StonePickaxe`, `StoneAxe`, `IronPickaxe`, `IronAxe`, `IronSword`
`DiamondPickaxe`, `DiamondAxe`, `DiamondSword`, `Shears`, `GoldPickaxe`, `GoldAxe`, `GoldShovel`
`GoldHoe`, `GoldSword`, `WoodenShovel`, `WoodenHoe`, `WoodenSword`, `StoneShovel`, `StoneHoe`
`StoneSword`, `IronShovel`, `IronHoe`, `DiamondShovel`, `DiamondHoe`, `CopperPickaxe`, `CopperAxe`
`CopperShovel`, `CopperHoe`, `CopperSword`, `NetheritePickaxe`, `NetheriteAxe`, `NetheriteShovel`, `NetheriteHoe`
`NetheriteSword`, `Brush`
```


### الدروع

```text
`IronHelmet`, `IronChestplate`, `IronLeggings`, `IronBoots`, `DiamondHelmet`, `DiamondChestplate`, `DiamondLeggings`
`DiamondBoots`, `LeatherHelmet`, `LeatherChestplate`, `LeatherLeggings`, `LeatherBoots`, `GoldHelmet`, `GoldChestplate`
`GoldLeggings`, `GoldBoots`, `ChainmailHelmet`, `ChainmailChestplate`, `ChainmailLeggings`, `ChainmailBoots`, `NetheriteHelmet`
`NetheriteChestplate`, `NetheriteLeggings`, `NetheriteBoots`, `TurtleShell`, `CopperHelmet`, `CopperChestplate`, `CopperLeggings`
`CopperBoots`
```


البلوكات القابلة للحمل تأتي أيضًا من أنواع `Block` في [قائمة بلوكات العالم العادي](#بلوكات-العالم-العادي). ليست كل بلوكات الندر لها تمثيل مستقل في حقيبة العالم العادي حتى الآن.


## تقرير التقدم

المشروع نموذج لعب واسع ومتقدم، لكنه لم يصل بعد إلى تطابق كامل مع Minecraft. العالم العادي والندر منفصلان في التوليد والتنفيذ، وبعض أنظمة العناصر والتخزين والتفاعل بينهما ما زالت جزئية.

### الأنظمة والمحتوى الموجود

- العالم العادي يضم تضاريس وبيومات متعددة، كهوفًا، خامات، نباتات وزراعة، ومخلوقات وأنظمة بقاء وقتال.
- يوجد **49 بايومًا** للعالم العادي و**5** للندر. أضيفت مؤخرًا بايومات `WindsweptSavanna` و`SavannaPlateau` و`StonyPeaks`؛ والاسم البديل `SnowyTundra` يشير إلى `SnowyPlains` ولا يمثل بايومًا إضافيًا.
- بوابة الأبسيديان تفتح وتنقل اللاعب إلى الندر. الحقيبة والعناصر وحالة اللاعب مشتركة بين البعدين، والعودة الحالية تتم بإنهاء تشغيل الندر (`Escape`)؛ لا توجد بوابة رجوع مقابلة داخل الندر.
- يمكن تعدين بعض بلوكات الندر والتقاط عناصرها. أدوات اللاعب وأسلحته تؤثر على وحوش الندر، وضررها يصل إلى صحة اللاعب مع الدفع، كما يتفاعل البيجلن مع ارتداء الذهب.
- لدى العالم العادي أنظمة صناعة ووصفات كثيرة، ومنها وصفات الـ nuggets والكتاب والـ Bookshelf والـ Lantern. كسر الـ Bookshelf يسقط 3 كتب.
- يشمل الردستون الغبار والمكررات والمقارنات والمشاعل والرافعات والأزرار ومصابيح الردستون وألواح الضغط، مع Observer وDaylight Sensor وTarget Block. كما يدعم غبار الردستون المعلّق على الجدار وإمرار الإشارة عبر الجدار.
- الـ TNT يشتعل بفتيل، ينفجر ويؤثر في البلوكات والكائنات، ويمكن للانفجار إشعال TNT قريب كسلسلة.
- الفرن والمدخن يعملان بواجهة مخصصة؛ المدخن أسرع للأطعمة والفرن العالي أسرع لصهر الخامات. توجد كذلك زراعة محاصيل ونمو تدريجي للـ saplings، مع اشتراط مجموعة 2×2 للـ Dark Oak وPale Oak.

### ما يزال ناقصًا أو جزئيًا

- نماذج العناصر الساقطة في الندر غير مرئية رغم أن التقاطها يعمل؛ المشكلة مسجلة في [missing.md](missing.md).
- تمثيل عناصر الندر داخل الحقيبة المشتركة غير مكتمل، وكذلك إسقاطات كثير من بلوكات الندر.
- تغييرات بلوكات الندر لا تستمر بعد الخروج وإعادة الدخول، ولا يوجد ربط عودة عبر بوابة مقابلة.
- بايومات العالم العادي التي ما زالت بلا نوع مستقل تشمل `DeepDark` و`DripstoneCaves` و`LushCaves`، وكذلك `WindsweptForest` و`WindsweptGravellyHills` و`WoodedBadlands`. توجد بعض ميزات الكهوف مثل تكوين الصواعد والكهوف الخصبة، لكن ذلك لا يعني أن هذه البايومات مسجلة أو موزعة كأنواع مستقلة.
- بعض البلوكات المضافة ما زالت مجرد بلوكات عادية بلا واجهات أو وظائف خاصة؛ وهذا مقصود حاليًا لـ Grindstone وLoom، بينما وظائف أخرى تحتاج استكمالًا.
- الزراعة لا تشمل بعد كل مراحل ومحاصيل Minecraft؛ مثل بذور الشمندر وسيقان ونمو القرع.
- Smooth Red Sandstone مؤجل حتى تتوفر خامته.

### التقييم

**التقدم متقدم في العالم العادي، ومتوسط في تكامل الندر.** توجد حلقة لعب كبيرة وأنظمة مترابطة كثيرة، لكن استمرار عالم الندر وتمثيل موارده بصريًا وعناصره داخل الحقيبة والعودة عبر بوابة ما زالت نقاطًا أساسية قبل اكتمال الربط.

## مصدر الفهرس

`src/Chunk.hpp`, `src/ShapedBlocks.hpp`, `src/biomes/Biome.hpp`, `src/Inventory.hpp`, `src/Tools.hpp`, `nether/NetherChunk.hpp`, `nether/NetherWorld.hpp`, `nether/NetherGame.cpp`, `src/BlockInteraction.cpp`, `src/Crafting.cpp`, `src/RecipeBook.cpp`, `src/DroppedItems.cpp`, `src/main.cpp`, و`missing.md`. أسماء التعدادات مولدة من تعريفاتها الحالية؛ عائلات الأشكال المولدة موضحة منفصلة.
