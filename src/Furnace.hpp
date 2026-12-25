#pragma once

#include "Inventory.hpp"

#include <cstddef>
#include <filesystem>
#include <map>
#include <string>

class World;

// Seconds needed to smelt one item.
constexpr float FurnaceCookSeconds = 10.0f;

struct FurnaceState {
    ItemStack input; // item being smelted
    ItemStack fuel;
    ItemStack output;
    float burnRemaining{0.0f}; // seconds of fire left from the current fuel item
    float burnTotal{0.0f};     // seconds that fuel item lasts in total
    float cookProgress{0.0f};  // seconds spent on the current input item

    bool lit() const {
        return burnRemaining > 0.0f;
    }
};

enum class FurnaceSlot : int { Input = 0, Fuel = 1, Output = 2 };

struct FurnaceKey {
    int x{0};
    int y{0};
    int z{0};
    bool operator<(const FurnaceKey& other) const {
        if (x != other.x)
            return x < other.x;
        if (y != other.y)
            return y < other.y;
        return z < other.z;
    }
};

// Seconds of burning one item gives (0 = not a fuel).
// NAUTILUS_SCREEN: while the nautilus screen is open (it reuses the furnace screen) the
// first slot accepts only a Saddle and the second slot accepts nothing.
extern bool furnaceNautilusMode;
float furnaceFuelSeconds(const ItemStack& stack);
bool furnaceCanSmelt(const ItemStack& stack);
bool furnaceCanSmelt(const ItemStack& stack, Block furnaceBlock);
float furnaceSmeltingSeconds(Block furnaceBlock);
// What one smelted `input` item turns into.
bool furnaceSmeltResult(const ItemStack& input, ItemStack& result);

class FurnaceManager {
  public:
    // Finds the furnace at this block, creating an empty one if needed.
    FurnaceState& open(int x, int y, int z);
    FurnaceState* find(int x, int y, int z);
    void restore(int x, int y, int z, const FurnaceState& state);
    void clear() {
        furnaces.clear();
    }
    const std::map<FurnaceKey, FurnaceState>& all() const {
        return furnaces;
    }

    // Advances every furnace (furnaces in unloaded chunks pause) and switches the
    // block between Furnace and LitFurnace.
    void update(World& world, float deltaTime);

    // Breaking a furnace gives its contents to the player: possible only when
    // everything fits into the inventory.
    bool canRelease(int x, int y, int z, const Inventory& inventory) const;
    void release(int x, int y, int z, Inventory& inventory);

  private:
    std::map<FurnaceKey, FurnaceState> furnaces;
};

// Left / right click on a furnace slot (0 input, 1 fuel, 2 output).
bool furnaceClick(FurnaceState& furnace, int slot, bool leftClick, ItemStack& carried,
                  Block furnaceBlock = Block::Furnace);
// Shift + click on a furnace slot: send the stack to the inventory.
bool furnaceQuickMoveOut(FurnaceState& furnace, int slot, Inventory& inventory);
// Shift + click on an inventory slot while the furnace is open.
bool furnaceQuickMoveIn(FurnaceState& furnace, Inventory& inventory, std::size_t slotIndex,
                        Block furnaceBlock = Block::Furnace);

bool saveFurnaces(const std::filesystem::path& worldDirectory, const FurnaceManager& furnaces,
                  std::string& error);
bool loadFurnaces(const std::filesystem::path& worldDirectory, FurnaceManager& furnaces,
                  std::string& error);
