#pragma once

#include "Chunk.hpp"

#include <cstddef>
#include <cstdint>

enum class ToolType : std::uint8_t {
    None = 0,
    WoodenPickaxe = 1,
    WoodenAxe = 2,
    StonePickaxe = 3,
    StoneAxe = 4,
    IronPickaxe = 5,
    IronAxe = 6,
    IronSword = 7,
    DiamondPickaxe = 8,
    DiamondAxe = 9,
    DiamondSword = 10,
    Shears = 11,
    GoldPickaxe,
    GoldAxe,
    GoldShovel,
    GoldHoe,
    GoldSword,
    WoodenShovel,
    WoodenHoe,
    WoodenSword,
    StoneShovel,
    StoneHoe,
    StoneSword,
    IronShovel,
    IronHoe,
    DiamondShovel,
    DiamondHoe,
    CopperPickaxe,
    CopperAxe,
    CopperShovel,
    CopperHoe,
    CopperSword,
    NetheritePickaxe,
    NetheriteAxe,
    NetheriteShovel,
    NetheriteHoe,
    NetheriteSword,
    Brush,
    // SPEARS: appended to preserve the saved tool ids.
    WoodenSpear,
    StoneSpear,
    CopperSpear,
    IronSpear,
    GoldSpear,
    DiamondSpear
};

inline bool isSpearTool(ToolType tool) { // SPEARS
    return tool >= ToolType::WoodenSpear && tool <= ToolType::DiamondSpear;
}

enum class BlockCategory : std::uint8_t {
    Other = 0,
    Stone = 1,
    Wood = 2,
    Soil = 3,
    Leaves = 4,
    Weapon = 5
};

enum class MobType;

struct ToolDefinition {
    ToolType type;
    const char* displayName;
    int maximumDurability;
    float miningSpeedMultiplier;
    BlockCategory applicableCategory;
    int harvestLevel;
};

const ToolDefinition* toolDefinition(ToolType type);
const char* toolDisplayName(ToolType type);
BlockCategory blockCategory(Block block);
float blockHardness(Block block);
bool toolCanMine(ToolType tool, Block block);
bool toolCanHarvestBlock(ToolType tool, Block block);
int toolDurabilityLossOnHit(ToolType tool);

struct MiningModifiers {
    int efficiencyLevel{0};
    int hasteLevel{0};
    int miningFatigueLevel{0};
    bool underwater{false};
    bool aquaAffinity{false};
    bool onGround{true};
};

float blockMiningDuration(Block block, ToolType tool, const MiningModifiers& modifiers = {});
// Damage dealt to a mob by one hit with this tool (ToolType::None = bare hand).
float toolAttackDamage(ToolType tool);
float toolAttackDamage(ToolType tool, MobType mob);
float toolAttackCooldown(ToolType tool);
float toolKnockback(ToolType tool);

class MiningProgress {
  public:
    bool advance(float deltaTime, int blockX, int blockY, int blockZ, Block block,
                 std::size_t toolSlot, ToolType tool, const MiningModifiers& modifiers = {});
    void reset();
    float progress() const {
        return duration > 0.0f ? elapsed / duration : 0.0f;
    }

  private:
    bool active{false};
    int targetX{0};
    int targetY{0};
    int targetZ{0};
    Block targetBlock{Block::Air};
    std::size_t targetToolSlot{0};
    ToolType targetTool{ToolType::None};
    float elapsed{0.0f};
    float duration{0.0f};
    MiningModifiers targetModifiers{};
};
