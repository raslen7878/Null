#pragma once

#include "Inventory.hpp"

#include <array>
#include <cstddef>
#include <cstdint>
#include <filesystem>
#include <map>
#include <string>

constexpr std::size_t ChestSlotCount = 27;
// HOPPER_UI: a hopper keeps its items in the first 5 slots of a ChestState.
constexpr std::size_t HopperSlotCount = 5;
constexpr std::size_t DispenserSlotCount =
    9; // REDSTONE_DISPENSER_UI: a dispenser / dropper uses the first 9 slots

struct ChestState {
    std::array<ItemStack, ChestSlotCount> slots{};
    std::uint16_t crafterDisabledSlots{0};
};

struct ChestKey {
    int x{0};
    int y{0};
    int z{0};
    bool operator<(const ChestKey& other) const {
        if (x != other.x)
            return x < other.x;
        if (y != other.y)
            return y < other.y;
        return z < other.z;
    }
};

class ChestManager {
  public:
    // Finds the chest at this block, creating an empty one if needed.
    ChestState& open(int x, int y, int z);
    ChestState* find(int x, int y, int z);
    void restore(int x, int y, int z, const ChestState& state);
    void clear() {
        chests.clear();
    }
    const std::map<ChestKey, ChestState>& all() const {
        return chests;
    }

    // Breaking a chest hands its contents to the player: only possible when
    // everything fits into the inventory.
    bool canRelease(int x, int y, int z, const Inventory& inventory) const;
    void release(int x, int y, int z, Inventory& inventory);

  private:
    std::map<ChestKey, ChestState> chests;
};

// Left / right click on a chest slot while holding `carried`.
bool chestClick(ChestState& chest, std::size_t slot, bool leftClick, ItemStack& carried);
// Shift + click on a chest slot: send the stack to the inventory.
bool chestQuickMoveOut(ChestState& chest, std::size_t slot, Inventory& inventory);
// Shift + click on an inventory slot while the chest is open.
bool chestQuickMoveIn(ChestState& chest, Inventory& inventory, std::size_t slotIndex);
// HOPPER_UI: the same, but only the first HopperSlotCount slots are used.
bool hopperQuickMoveIn(ChestState& chest, Inventory& inventory, std::size_t slotIndex);
// HOPPER_TRANSFER: put ONE item (`one`, count 1) into the first of the first `usableSlots`
// slots that can take it (a matching stack with room, else an empty slot).
bool chestInsertOne(ChestState& chest, std::size_t usableSlots, const ItemStack& one);
// Moves one item from the first non-empty slot of `source` that fits into `target`.
bool chestMoveOne(ChestState& source, std::size_t sourceSlots, ChestState& target,
                  std::size_t targetSlots);
bool dispenserQuickMoveIn(ChestState& chest, Inventory& inventory,
                          std::size_t slotIndex); // REDSTONE_DISPENSER_UI
bool crafterQuickMoveIn(ChestState& chest, Inventory& inventory, std::size_t slotIndex);

bool saveChests(const std::filesystem::path& worldDirectory, const ChestManager& chests,
                std::string& error);
bool loadChests(const std::filesystem::path& worldDirectory, ChestManager& chests,
                std::string& error);
