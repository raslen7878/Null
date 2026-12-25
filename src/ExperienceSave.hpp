#pragma once

// Experience persistence and rewards. Header only.
// Saved to <world>/player_experience.dat as "level points" (plain text), so the
// existing survival / inventory saves are not touched.

#include "Chunk.hpp"
#include "Inventory.hpp"
#include "SurvivalStats.hpp"

#include <filesystem>
#include <fstream>
#include <random>
#include <string>
#include <system_error>

inline bool loadExperience(const std::filesystem::path& worldDirectory, SurvivalStats& survival) {
    std::ifstream file(worldDirectory / "player_experience.dat");
    int level = 0;
    int points = 0;
    if (!(file >> level >> points))
        return false;
    return survival.restoreExperience(level, points);
}

inline bool saveExperience(const std::filesystem::path& worldDirectory,
                           const SurvivalStats& survival, std::string& error) {
    std::error_code ignored;
    std::filesystem::create_directories(worldDirectory, ignored);
    const std::filesystem::path finalPath = worldDirectory / "player_experience.dat";
    const std::filesystem::path tempPath = worldDirectory / "player_experience.dat.tmp";
    {
        std::ofstream file(tempPath, std::ios::trunc);
        if (!file) {
            error = "cannot open " + tempPath.string();
            return false;
        }
        file << survival.experienceLevel() << ' ' << survival.experiencePoints() << '\n';
        if (!file) {
            error = "cannot write " + tempPath.string();
            return false;
        }
    }
    std::error_code renameError;
    std::filesystem::rename(tempPath, finalPath, renameError);
    if (renameError) {
        error = renameError.message();
        return false;
    }
    return true;
}

// Experience for breaking a block: only ores mined with a suitable pickaxe.
inline int experienceForBlock(Block block, ToolType tool, std::mt19937& random) {
    const ToolDefinition* definition = toolDefinition(tool);
    if (definition == nullptr || definition->applicableCategory != BlockCategory::Stone)
        return 0;
    switch (block) {
    case Block::CoalOre:
    case Block::DeepslateCoalOre:
        return static_cast<int>(random() % 3U); // 0..2
    case Block::DiamondOre:
    case Block::DeepslateDiamondOre:
        if (tool != ToolType::IronPickaxe && tool != ToolType::DiamondPickaxe)
            return 0;
        return 3 + static_cast<int>(random() % 5U); // 3..7
    case Block::LapisOre:
    case Block::DeepslateLapisOre:
        if (definition->harvestLevel < 1)
            return 0;
        return 2 + static_cast<int>(random() % 4U); // 2..5
    case Block::RedstoneOre:
    case Block::DeepslateRedstoneOre:
        if (definition->harvestLevel < 2)
            return 0;
        return 1 + static_cast<int>(random() % 4U); // 1..4
    default:
        return 0;
    }
}
