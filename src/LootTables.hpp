#pragma once

#include "Chest.hpp"
#include "Inventory.hpp"

#include <cstdint>
#include <filesystem>
#include <set>
#include <string>
#include <tuple>
#include <vector>

class World;

// Reads Minecraft's loot table format (pools, rolls, weights, set_count, enchant_randomly).
// Items this game does not have are rolled as nothing, so the odds of the others stay right.
std::vector<ItemStack> rollLootTable(const std::filesystem::path& file, std::uint64_t seed,
                                     std::set<std::string>* unknown = nullptr);

// Fills a generated chest the first time it is opened or broken, and remembers which
// chests were already done (<world>/looted.txt).
class StructureLoot {
  public:
    void load(const std::filesystem::path& worldDirectory);
    void fill(const World& world, ChestManager& chests, int x, int y, int z);

  private:
    std::filesystem::path file;
    std::set<std::tuple<int, int, int>> done;
};
