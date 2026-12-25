#include "biomes/Biome.hpp"

#include <iostream>

namespace {

bool expect(bool condition, const char* message) {
    if (!condition) std::cerr << "FAIL: " << message << '\n';
    return condition;
}

}

int main() {
    bool passed = true;
    passed &= expect(selectBiomeTree(BiomeType::Plains, Block::Grass, 0.005f)
                         == TreeKind::Oak
                     && selectBiomeTree(BiomeType::Plains, Block::Grass, 0.02f)
                         == TreeKind::None,
                     "plains keep sparse oak trees");
    passed &= expect(selectBiomeTree(BiomeType::Forest, Block::Grass, 0.03f)
                         == TreeKind::Oak
                     && biomeProfile(BiomeType::Forest).primaryTreeChance
                         > biomeProfile(BiomeType::Plains).primaryTreeChance,
                     "forests have denser oak growth than plains");
    passed &= expect(selectBiomeTree(BiomeType::Desert, Block::Sand, 0.001f)
                         == TreeKind::Dead
                     && selectBiomeTree(BiomeType::Desert, Block::Grass, 0.001f)
                         == TreeKind::None,
                     "deserts only generate rare dead trees on sand");
    passed &= expect(selectBiomeTree(BiomeType::Mountains, Block::Grass, 0.0f)
                         == TreeKind::None,
                     "mountains remain above the tree line");
    passed &= expect(selectBiomeTree(BiomeType::Jungle, Block::Grass, 0.01f)
                         == TreeKind::Giant
                     && selectBiomeTree(BiomeType::Jungle, Block::Grass, 0.03f)
                         == TreeKind::Oak
                     && biomeProfile(BiomeType::Jungle).logBlock == Block::JungleLog
                     && biomeProfile(BiomeType::Jungle).leavesBlock == Block::JungleLeaves,
                     "jungle uses giant and oak forms with jungle-specific blocks");
    passed &= expect(selectBiomeTree(BiomeType::Savanna, Block::Dirt, 0.007f)
                         == TreeKind::Acacia
                     && biomeProfile(BiomeType::Savanna).logBlock == Block::AcaciaLog
                     && biomeProfile(BiomeType::Savanna).leavesBlock == Block::AcaciaLeaves,
                     "savannas use sparse acacia trees and their matching blocks");
    passed &= expect(selectBiomeTree(BiomeType::Taiga, Block::Podzol, 0.02f)
                         == TreeKind::Spruce
                     && selectBiomeTree(BiomeType::Taiga, Block::Grass, 0.02f)
                         == TreeKind::Spruce
                     && biomeProfile(BiomeType::Taiga).logBlock == Block::SpruceLog
                     && biomeProfile(BiomeType::Taiga).leavesBlock == Block::SpruceLeaves,
                     "taiga grows spruce on grass and podzol");
    passed &= expect(selectBiomeTree(BiomeType::SnowyTundra, Block::SnowyGrass, 0.001f)
                         == TreeKind::Spruce
                     && selectBiomeTree(BiomeType::SnowyTundra, Block::Snow, 0.001f)
                         == TreeKind::None
                     && selectBiomeTree(BiomeType::SnowyTundra, Block::SnowyGrass, 0.01f)
                         == TreeKind::None,
                     "tundra has very rare spruce, only on snowy grass");
    passed &= expect(selectBiomeTree(BiomeType::BirchForest, Block::Grass, 0.03f)
                         == TreeKind::Birch
                     && biomeProfile(BiomeType::BirchForest).logBlock == Block::BirchLog
                     && biomeProfile(BiomeType::BirchForest).leavesBlock
                         == Block::BirchLeaves,
                     "birch forest uses birch trees and blocks");
    passed &= expect(selectBiomeTree(BiomeType::CherryGrove, Block::Grass, 0.02f)
                         == TreeKind::Cherry
                     && biomeProfile(BiomeType::CherryGrove).logBlock == Block::CherryLog
                     && biomeProfile(BiomeType::CherryGrove).leavesBlock
                         == Block::CherryLeaves,
                     "cherry grove uses cherry trees and blocks");
    passed &= expect(selectBiomeTree(BiomeType::Badlands, Block::RedSand, 0.0f)
                         == TreeKind::None
                     && selectBiomeTree(BiomeType::Badlands, Block::Grass, 0.0f)
                         == TreeKind::None,
                     "badlands never grow trees");
    // BIOME_EXPANSION_V9
    passed &= expect(selectBiomeTree(BiomeType::SnowyTaiga, Block::SnowyGrass, 0.02f)
                         == TreeKind::Spruce
                     && selectBiomeTree(BiomeType::SnowyTaiga, Block::Snow, 0.02f)
                         == TreeKind::None
                     && biomeProfile(BiomeType::SnowyTaiga).primaryTreeChance
                         > biomeProfile(BiomeType::SnowyTundra).primaryTreeChance,
                     "snowy taiga is a dense spruce forest on snowy grass");
    passed &= expect(selectBiomeTree(BiomeType::FlowerForest, Block::Grass, 0.005f)
                         == TreeKind::Oak
                     && selectBiomeTree(BiomeType::FlowerForest, Block::Grass, 0.02f)
                         == TreeKind::Birch
                     && selectBiomeTree(BiomeType::FlowerForest, Block::Grass, 0.05f)
                         == TreeKind::None,
                     "flower forest mixes oak and birch and stays fairly open");
    passed &= expect(selectBiomeTree(BiomeType::Meadow, Block::Grass, 0.0f)
                         == TreeKind::None
                     && selectBiomeTree(BiomeType::Meadow, Block::Grass, 0.5f)
                         == TreeKind::None,
                     "meadows have no trees");
    passed &= expect(selectBiomeTree(BiomeType::OldGrowthTaiga, Block::Podzol, 0.005f)
                         == TreeKind::GiantSpruce
                     && selectBiomeTree(BiomeType::OldGrowthTaiga, Block::Podzol, 0.03f)
                         == TreeKind::Spruce
                     && selectBiomeTree(BiomeType::OldGrowthTaiga, Block::Podzol, 0.08f)
                         == TreeKind::None
                     && selectBiomeTree(BiomeType::OldGrowthTaiga, Block::Snow, 0.005f)
                         == TreeKind::None
                     && biomeProfile(BiomeType::OldGrowthTaiga).logBlock == Block::SpruceLog,
                     "old growth taiga grows giant and normal spruce on podzol");
    passed &= expect(isPlantBlock(Block::LargeFernTop) && isPlantBlock(Block::SunflowerTop)
                     && isPlantBlock(Block::Allium) && !isPlantBlock(Block::Snow)
                     && !isPlantBlock(Block::MossyCobblestone),
                     "plant ranges cover the new flowers but not mossy cobblestone");
    // MUSHROOM_FIELDS
    passed &= expect(selectBiomeTree(BiomeType::MushroomFields, Block::Mycelium, 0.0f)
                         == TreeKind::None
                     && selectBiomeTree(BiomeType::MushroomFields, Block::Grass, 0.0f)
                         == TreeKind::None
                     && biomeProfile(BiomeType::MushroomFields).primaryTreeChance == 0.0f,
                     "mushroom fields never grow trees");
    // SUNFLOWER_PLAINS: the same sparse oaks as Plains
    passed &= expect(selectBiomeTree(BiomeType::SunflowerPlains, Block::Grass, 0.005f)
                         == selectBiomeTree(BiomeType::Plains, Block::Grass, 0.005f)
                     && selectBiomeTree(BiomeType::SunflowerPlains, Block::Grass, 0.02f)
                         == selectBiomeTree(BiomeType::Plains, Block::Grass, 0.02f)
                     && biomeProfile(BiomeType::SunflowerPlains).primaryTreeChance
                         == biomeProfile(BiomeType::Plains).primaryTreeChance,
                     "sunflower plains grows the same sparse oaks as plains");
    // ERODED_BADLANDS: no trees either
    passed &= expect(selectBiomeTree(BiomeType::ErodedBadlands, Block::RedSand, 0.0f) == TreeKind::None
                     && selectBiomeTree(BiomeType::ErodedBadlands, Block::Grass, 0.0f) == TreeKind::None
                     && biomeProfile(BiomeType::ErodedBadlands).primaryTreeChance == 0.0f,
                     "eroded badlands never grow trees");
    return passed ? 0 : 1;
}
