#!/usr/bin/env python3
"""
Adds a working furnace to the Null / Mini Voxel project.

Run from the project ROOT (the folder that contains src/ and assets/):
    python3 apply_furnace.py
    python3 apply_furnace.py --skip-atlas      # do not regenerate the atlases

What it does
  * new blocks Furnace (22) / LitFurnace (23), new items IronIngot / Furnace
  * furnace recipe (8 cobblestone ring, crafting table), iron tools + armor now use
    iron ingots, raw iron is smelted in the furnace
  * furnace screen (gui/furnace.png) with flame + arrow revealed gradually
    (lit_progress.png / burn_progress.png) according to the remaining fuel / cook time
  * furnace state is simulated in the background and saved to worlds/<w>/furnaces.dat
  * block atlas gets 4 furnace tiles (6x5 -> 6x6 cells), ui atlas gets the iron ingot
Every changed file is backed up as <file>.before_furnace. All edits are validated first;
if any anchor does not match exactly once, NOTHING is written.
"""
import shutil
import subprocess
import sys
from pathlib import Path

root = Path(".")
for arg in sys.argv[1:]:
    if not arg.startswith("--"):
        root = Path(arg)
skip_atlas = "--skip-atlas" in sys.argv
src = root / "src"
if not src.is_dir():
    sys.exit("ERROR: run this from the project root (folder containing src/)")

# --------------------------------------------------------------------------- new files
FURNACE_HPP = r'''#pragma once

#include "Inventory.hpp"

#include <cstddef>
#include <filesystem>
#include <map>
#include <string>

class World;

// Seconds needed to smelt one item.
constexpr float FurnaceCookSeconds = 10.0f;

struct FurnaceState {
    ItemStack input;   // item being smelted
    ItemStack fuel;
    ItemStack output;
    float burnRemaining{0.0f};  // seconds of fire left from the current fuel item
    float burnTotal{0.0f};      // seconds that fuel item lasts in total
    float cookProgress{0.0f};   // seconds spent on the current input item

    bool lit() const { return burnRemaining > 0.0f; }
};

enum class FurnaceSlot : int { Input = 0, Fuel = 1, Output = 2 };

struct FurnaceKey {
    int x{0};
    int y{0};
    int z{0};
    bool operator<(const FurnaceKey& other) const {
        if (x != other.x) return x < other.x;
        if (y != other.y) return y < other.y;
        return z < other.z;
    }
};

// Seconds of burning one item gives (0 = not a fuel).
float furnaceFuelSeconds(const ItemStack& stack);
bool furnaceCanSmelt(const ItemStack& stack);
// What one smelted `input` item turns into.
bool furnaceSmeltResult(const ItemStack& input, ItemStack& result);

class FurnaceManager {
public:
    // Finds the furnace at this block, creating an empty one if needed.
    FurnaceState& open(int x, int y, int z);
    FurnaceState* find(int x, int y, int z);
    void restore(int x, int y, int z, const FurnaceState& state);
    void clear() { furnaces.clear(); }
    const std::map<FurnaceKey, FurnaceState>& all() const { return furnaces; }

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
bool furnaceClick(FurnaceState& furnace, int slot, bool leftClick, ItemStack& carried);
// Shift + click on a furnace slot: send the stack to the inventory.
bool furnaceQuickMoveOut(FurnaceState& furnace, int slot, Inventory& inventory);
// Shift + click on an inventory slot while the furnace is open.
bool furnaceQuickMoveIn(FurnaceState& furnace, Inventory& inventory, std::size_t slotIndex);

bool saveFurnaces(const std::filesystem::path& worldDirectory,
                  const FurnaceManager& furnaces, std::string& error);
bool loadFurnaces(const std::filesystem::path& worldDirectory,
                  FurnaceManager& furnaces, std::string& error);
'''

FURNACE_CPP = r'''#include "Furnace.hpp"

#include "World.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <iterator>
#include <system_error>
#include <vector>

namespace {

constexpr std::array<unsigned char, 8> Magic{{'M', 'V', 'F', 'U', 'R', 'N', '0', '1'}};
constexpr std::uint32_t FileVersion = 1;
constexpr std::size_t HeaderSize = 8 + 4 + 4;
constexpr std::size_t ItemBytes = 12;
constexpr std::size_t EntryBytes = 12 + 3 * ItemBytes + 3 * 4;
constexpr std::uint32_t MaximumFurnaces = 100000;
constexpr float MaximumSeconds = 1.0e6f;

void append32(std::vector<unsigned char>& data, std::uint32_t value) {
    for (unsigned shift = 0; shift < 32; shift += 8) {
        data.push_back(static_cast<unsigned char>((value >> shift) & 0xffU));
    }
}

bool read32(const std::vector<unsigned char>& data, std::size_t& offset,
            std::uint32_t& value) {
    if (offset > data.size() || data.size() - offset < 4) return false;
    value = 0;
    for (unsigned shift = 0; shift < 32; shift += 8) {
        value |= static_cast<std::uint32_t>(data[offset++]) << shift;
    }
    return true;
}

void appendFloat(std::vector<unsigned char>& data, float value) {
    std::uint32_t bits = 0;
    std::memcpy(&bits, &value, sizeof(bits));
    append32(data, bits);
}

bool readFloat(const std::vector<unsigned char>& data, std::size_t& offset, float& value) {
    std::uint32_t bits = 0;
    if (!read32(data, offset, bits)) return false;
    std::memcpy(&value, &bits, sizeof(value));
    return std::isfinite(value) && value >= 0.0f && value <= MaximumSeconds;
}

void appendItem(std::vector<unsigned char>& data, const ItemStack& item) {
    data.push_back(static_cast<unsigned char>(item.type));
    append32(data, static_cast<std::uint32_t>(item.count));
    data.push_back(static_cast<unsigned char>(item.tool));
    append32(data, static_cast<std::uint32_t>(item.durability));
    data.push_back(static_cast<unsigned char>(item.craftItem));
    data.push_back(static_cast<unsigned char>(item.armor));
}

bool readItem(const std::vector<unsigned char>& data, std::size_t& offset, ItemStack& item) {
    item = {};
    if (offset >= data.size()) return false;
    item.type = static_cast<Block>(data[offset++]);
    std::uint32_t count = 0;
    if (!read32(data, offset, count) || count > 64U || offset >= data.size()) return false;
    item.count = static_cast<int>(count);
    item.tool = static_cast<ToolType>(data[offset++]);
    std::uint32_t durability = 0;
    if (!read32(data, offset, durability) || durability != 0U || offset + 2 > data.size()) {
        return false;
    }
    item.durability = 0;
    item.craftItem = static_cast<CraftItem>(data[offset++]);
    item.armor = static_cast<ArmorType>(data[offset++]);
    return true;
}

// A furnace slot only ever holds plain blocks or craft items.
bool validFurnaceStack(const ItemStack& item) {
    if (item.empty()) return item.count == 0 && item.durability == 0;
    if (item.isTool() || item.isArmor() || item.durability != 0) return false;
    if (item.count <= 0 || item.count > Inventory::MaximumStackSize) return false;
    if (item.isCraftItem()) {
        return item.type == Block::Air && isValidCraftItem(item.craftItem);
    }
    return Inventory::isValidBlock(item.type);
}

bool outputHasRoom(const ItemStack& output, const ItemStack& result) {
    return output.empty()
        || (stacksMerge(output, result) && output.count < Inventory::MaximumStackSize);
}

void stepFurnace(FurnaceState& furnace, float deltaTime) {
    ItemStack result{};
    const bool canCook = furnaceSmeltResult(furnace.input, result)
        && outputHasRoom(furnace.output, result);

    if (furnace.burnRemaining > 0.0f) {
        furnace.burnRemaining = std::max(0.0f, furnace.burnRemaining - deltaTime);
    }

    // Light a new fuel item only when there is something to cook.
    if (furnace.burnRemaining <= 0.0f && canCook) {
        const float seconds = furnaceFuelSeconds(furnace.fuel);
        if (seconds > 0.0f) {
            furnace.burnRemaining = seconds;
            furnace.burnTotal = seconds;
            if (--furnace.fuel.count <= 0) furnace.fuel = {};
        }
    }

    if (furnace.burnRemaining > 0.0f && canCook) {
        furnace.cookProgress += deltaTime;
        if (furnace.cookProgress >= FurnaceCookSeconds) {
            furnace.cookProgress = 0.0f;
            if (--furnace.input.count <= 0) furnace.input = {};
            if (furnace.output.empty()) furnace.output = result;
            else ++furnace.output.count;
        }
    } else if (furnace.cookProgress > 0.0f) {
        furnace.cookProgress = std::max(0.0f, furnace.cookProgress - 2.0f * deltaTime);
    }

    if (furnace.burnRemaining <= 0.0f) furnace.burnTotal = 0.0f;
}

}  // namespace

float furnaceFuelSeconds(const ItemStack& stack) {
    if (stack.empty() || stack.isTool() || stack.isArmor()) return 0.0f;
    if (stack.isCraftItem()) {
        if (stack.craftItem == CraftItem::Coal) return 80.0f;
        if (isPlanksItem(stack.craftItem)) return 15.0f;
        if (stack.craftItem == CraftItem::Stick) return 5.0f;
        return 0.0f;
    }
    if (stack.type == Block::Wood || stack.type == Block::JungleLog
        || stack.type == Block::AcaciaLog) {
        return 15.0f;
    }
    return 0.0f;
}

bool furnaceSmeltResult(const ItemStack& input, ItemStack& result) {
    if (input.empty() || input.isTool() || input.isArmor()) return false;
    if (input.isCraftItem()) {
        if (input.craftItem == CraftItem::RawIron) {
            result = ItemStack{Block::Air, 1, ToolType::None, 0, CraftItem::IronIngot};
            return true;
        }
        return false;
    }
    if (input.type == Block::Cobblestone) {
        result = ItemStack{Block::Stone, 1};
        return true;
    }
    return false;
}

bool furnaceCanSmelt(const ItemStack& stack) {
    ItemStack ignored{};
    return furnaceSmeltResult(stack, ignored);
}

FurnaceState& FurnaceManager::open(int x, int y, int z) {
    return furnaces[FurnaceKey{x, y, z}];
}

FurnaceState* FurnaceManager::find(int x, int y, int z) {
    const auto it = furnaces.find(FurnaceKey{x, y, z});
    return it == furnaces.end() ? nullptr : &it->second;
}

void FurnaceManager::restore(int x, int y, int z, const FurnaceState& state) {
    furnaces[FurnaceKey{x, y, z}] = state;
}

void FurnaceManager::update(World& world, float deltaTime) {
    if (deltaTime <= 0.0f) return;
    const float step = std::min(deltaTime, 0.1f);

    for (auto it = furnaces.begin(); it != furnaces.end();) {
        const FurnaceKey key = it->first;
        Block block = Block::Air;
        if (!world.tryGetBlockAtWorld(key.x, key.y, key.z, block)) {
            ++it;  // chunk not loaded: this furnace waits
            continue;
        }
        if (block != Block::Furnace && block != Block::LitFurnace) {
            it = furnaces.erase(it);  // the block is gone
            continue;
        }
        FurnaceState& furnace = it->second;
        stepFurnace(furnace, step);
        const Block wanted = furnace.lit() ? Block::LitFurnace : Block::Furnace;
        if (block != wanted) world.setBlockAtWorld(key.x, key.y, key.z, wanted);
        ++it;
    }
}

bool FurnaceManager::canRelease(int x, int y, int z, const Inventory& inventory) const {
    const auto it = furnaces.find(FurnaceKey{x, y, z});
    if (it == furnaces.end()) return true;
    Inventory candidate = inventory;
    for (const ItemStack* stack : {&it->second.input, &it->second.fuel, &it->second.output}) {
        ItemStack moving = *stack;
        if (!insertStack(candidate, moving)) return false;
    }
    return true;
}

void FurnaceManager::release(int x, int y, int z, Inventory& inventory) {
    const auto it = furnaces.find(FurnaceKey{x, y, z});
    if (it == furnaces.end()) return;
    for (ItemStack* stack : {&it->second.input, &it->second.fuel, &it->second.output}) {
        ItemStack moving = *stack;
        insertStack(inventory, moving);
    }
    furnaces.erase(it);
}

bool furnaceClick(FurnaceState& furnace, int slot, bool leftClick, ItemStack& carried) {
    if (slot == static_cast<int>(FurnaceSlot::Output)) {
        if (furnace.output.empty()) return false;
        if (carried.empty()) {
            carried = furnace.output;
            furnace.output = {};
            return true;
        }
        if (!stacksMerge(carried, furnace.output)) return false;
        const int space = Inventory::MaximumStackSize - carried.count;
        if (space <= 0) return false;
        const int moved = std::min(space, furnace.output.count);
        carried.count += moved;
        furnace.output.count -= moved;
        if (furnace.output.count <= 0) furnace.output = {};
        return true;
    }

    const bool isInput = slot == static_cast<int>(FurnaceSlot::Input);
    if (!isInput && slot != static_cast<int>(FurnaceSlot::Fuel)) return false;
    ItemStack& target = isInput ? furnace.input : furnace.fuel;

    if (!carried.empty()) {
        const bool accepted = isInput ? furnaceCanSmelt(carried)
                                      : furnaceFuelSeconds(carried) > 0.0f;
        if (!accepted) return false;
    }

    const ItemStack before = target;
    const bool changed = leftClick ? placeCarried(target, carried)
                                   : splitCarried(target, carried);
    if (isInput && (before.type != target.type || before.craftItem != target.craftItem)) {
        furnace.cookProgress = 0.0f;
    }
    return changed;
}

bool furnaceQuickMoveOut(FurnaceState& furnace, int slot, Inventory& inventory) {
    ItemStack* target = nullptr;
    if (slot == static_cast<int>(FurnaceSlot::Input)) target = &furnace.input;
    else if (slot == static_cast<int>(FurnaceSlot::Fuel)) target = &furnace.fuel;
    else if (slot == static_cast<int>(FurnaceSlot::Output)) target = &furnace.output;
    if (target == nullptr || target->empty()) return false;

    ItemStack moving = *target;
    const int before = moving.count;
    insertStack(inventory, moving);
    const bool changed = moving.empty() || moving.count != before;
    *target = moving;
    if (slot == static_cast<int>(FurnaceSlot::Input) && target->empty()) {
        furnace.cookProgress = 0.0f;
    }
    return changed;
}

bool furnaceQuickMoveIn(FurnaceState& furnace, Inventory& inventory, std::size_t slotIndex) {
    if (slotIndex >= Inventory::SlotCount) return false;
    ItemStack stack = inventory.slot(slotIndex);
    if (stack.empty()) return false;

    ItemStack* target = nullptr;
    if (furnaceCanSmelt(stack)) target = &furnace.input;
    else if (furnaceFuelSeconds(stack) > 0.0f) target = &furnace.fuel;
    if (target == nullptr) return false;

    if (!target->empty() && !stacksMerge(*target, stack)) return false;
    const int space = target->empty() ? Inventory::MaximumStackSize
                                      : Inventory::MaximumStackSize - target->count;
    if (space <= 0) return false;
    const int moved = std::min(space, stack.count);
    if (target->empty()) {
        *target = stack;
        target->count = moved;
    } else {
        target->count += moved;
    }
    stack.count -= moved;
    if (stack.count <= 0) stack = {};
    return inventory.setSlot(slotIndex, stack);
}

bool saveFurnaces(const std::filesystem::path& worldDirectory,
                  const FurnaceManager& furnaces, std::string& error) {
    std::vector<unsigned char> bytes(Magic.begin(), Magic.end());
    append32(bytes, FileVersion);
    append32(bytes, static_cast<std::uint32_t>(furnaces.all().size()));

    for (const auto& entry : furnaces.all()) {
        const FurnaceKey& key = entry.first;
        const FurnaceState& state = entry.second;
        if (!validFurnaceStack(state.input) || !validFurnaceStack(state.fuel)
            || !validFurnaceStack(state.output)) {
            error = "Invalid furnace contents";
            return false;
        }
        append32(bytes, static_cast<std::uint32_t>(key.x));
        append32(bytes, static_cast<std::uint32_t>(key.y));
        append32(bytes, static_cast<std::uint32_t>(key.z));
        appendItem(bytes, state.input);
        appendItem(bytes, state.fuel);
        appendItem(bytes, state.output);
        appendFloat(bytes, state.burnRemaining);
        appendFloat(bytes, state.burnTotal);
        appendFloat(bytes, state.cookProgress);
    }

    std::error_code ec;
    std::filesystem::create_directories(worldDirectory, ec);
    if (ec) {
        error = "Could not create furnace save directory: " + ec.message();
        return false;
    }

    const auto path = worldDirectory / "furnaces.dat";
    const auto temporary = std::filesystem::path(path.string() + ".tmp");
    {
        std::ofstream output(temporary, std::ios::binary | std::ios::trunc);
        if (!output) {
            error = "Could not open temporary furnace file";
            return false;
        }
        output.write(reinterpret_cast<const char*>(bytes.data()),
                     static_cast<std::streamsize>(bytes.size()));
        output.flush();
        if (!output) {
            error = "Could not write furnace file";
            output.close();
            std::filesystem::remove(temporary, ec);
            return false;
        }
    }
    std::filesystem::rename(temporary, path, ec);
    if (ec) {
        error = "Could not replace furnace file: " + ec.message();
        std::error_code ignored;
        std::filesystem::remove(temporary, ignored);
        return false;
    }
    return true;
}

bool loadFurnaces(const std::filesystem::path& worldDirectory,
                  FurnaceManager& furnaces, std::string& error) {
    furnaces.clear();
    const auto path = worldDirectory / "furnaces.dat";
    std::error_code ec;
    if (!std::filesystem::exists(path, ec)) return !ec;

    std::ifstream input(path, std::ios::binary);
    if (!input) {
        error = "Could not open furnace file";
        return false;
    }
    const std::vector<unsigned char> bytes((std::istreambuf_iterator<char>(input)),
                                           std::istreambuf_iterator<char>());
    if (bytes.size() < HeaderSize
        || !std::equal(Magic.begin(), Magic.end(), bytes.begin())) {
        error = "Invalid furnace file header";
        return false;
    }

    std::size_t offset = Magic.size();
    std::uint32_t version = 0;
    std::uint32_t count = 0;
    if (!read32(bytes, offset, version) || !read32(bytes, offset, count)
        || version != FileVersion || count > MaximumFurnaces
        || bytes.size() != HeaderSize + static_cast<std::size_t>(count) * EntryBytes) {
        error = "Unsupported or damaged furnace file";
        return false;
    }

    FurnaceManager loaded;
    for (std::uint32_t i = 0; i < count; ++i) {
        std::uint32_t rawX = 0;
        std::uint32_t rawY = 0;
        std::uint32_t rawZ = 0;
        FurnaceState state;
        if (!read32(bytes, offset, rawX) || !read32(bytes, offset, rawY)
            || !read32(bytes, offset, rawZ)
            || !readItem(bytes, offset, state.input)
            || !readItem(bytes, offset, state.fuel)
            || !readItem(bytes, offset, state.output)
            || !readFloat(bytes, offset, state.burnRemaining)
            || !readFloat(bytes, offset, state.burnTotal)
            || !readFloat(bytes, offset, state.cookProgress)
            || !validFurnaceStack(state.input) || !validFurnaceStack(state.fuel)
            || !validFurnaceStack(state.output)) {
            error = "Invalid furnace data";
            return false;
        }
        loaded.restore(static_cast<int>(rawX), static_cast<int>(rawY),
                       static_cast<int>(rawZ), state);
    }
    furnaces = std::move(loaded);
    return true;
}
'''

DRAW_FURNACE = r'''int InventoryUI::furnaceSlotAt(int width, int height, double cursorX,
                               double cursorY) const {
    if (width <= 0 || height <= 0) return -1;
    const Layout layout = makeLayout(width, height, false);
    const float x = static_cast<float>(cursorX);
    const float y = static_cast<float>(cursorY);
    for (int index = 0; index < 3; ++index) {
        if (furnaceSlotRect(layout, index).contains(x, y)) return index;
    }
    return -1;
}

void InventoryUI::drawFurnace(int width, int height, const Inventory& inventory,
                              const ItemStack& carried, double cursorX, double cursorY,
                              const FurnaceState& furnace, GLuint atlas, GLuint uiAtlas) {
    if (width <= 0 || height <= 0 || program == 0) return;
    blockAtlas = atlas;
    iconAlpha = 1.0f;
    vertices.clear();
    blockVertices.clear();

    const Layout layout = makeLayout(width, height, false);
    const float s = layout.s;
    const float slotBox = 18.0f * s;
    const float cursorPixelX = static_cast<float>(cursorX);
    const float cursorPixelY = static_cast<float>(cursorY);
    const int hoverSlot = slotAt(width, height, cursorX, cursorY, true, false);
    const int hoverFurnace = furnaceSlotAt(width, height, cursorX, cursorY);
    const bool hasPanel = assets != nullptr && assets->furnace.valid();

    addQuad(0.0f, 0.0f, static_cast<float>(width), static_cast<float>(height),
            0.06f, 0.06f, 0.06f, 0.72f, false);
    if (hasPanel) {
        const UiBackground& background = assets->furnace;
        drawVertices(width, height, uiAtlas);
        addQuad(layout.panel.x, layout.panel.y, layout.panel.width, layout.panel.height,
                1.0f, 1.0f, 1.0f, 1.0f, true,
                background.u0, background.v0, background.u1, background.v1);
        drawVertices(width, height, background.texture);
    } else {
        addPanel(layout.panel.x, layout.panel.y, layout.panel.width, layout.panel.height, s);
        for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
            const Rect r = mainSlotRect(layout, index);
            addInsetSlot(r.x, r.y, slotBox);
        }
        for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
            const Rect r = hotbarSlotRect(layout, column);
            addInsetSlot(r.x, r.y, slotBox);
        }
        for (int index = 0; index < 3; ++index) {
            const Rect r = furnaceSlotRect(layout, index);
            addInsetSlot(r.x, r.y, slotBox);
        }
    }

    const float titleR = 0.25f;
    const std::string title = "Furnace";
    addText(layout.panel.x + (layout.panel.width - textWidth(title, s)) * 0.5f,
            layout.panel.y + 6.0f * s, title.c_str(), s, titleR, titleR, titleR, false);
    addText(layout.panel.x + 8.0f * s, layout.panel.y + 72.0f * s, "Inventory", s,
            titleR, titleR, titleR, false);

    if (hoverSlot >= 0) {
        const Rect r = hoverSlot < static_cast<int>(Inventory::MainSlotCount)
            ? mainSlotRect(layout, hoverSlot)
            : hotbarSlotRect(layout, hoverSlot - static_cast<int>(Inventory::MainSlotCount));
        addSlotHover(r.x, r.y, slotBox);
    }
    if (hoverFurnace >= 0) {
        const Rect r = furnaceSlotRect(layout, hoverFurnace);
        addSlotHover(r.x, r.y, slotBox);
    }
    drawVertices(width, height, uiAtlas);

    // Flame (fuel left) and arrow (cook progress): the textures are revealed gradually,
    // the flame from the bottom up, the arrow from left to right, like vanilla.
    const Rect flame = furnaceFlameRect(layout);
    const Rect arrow = furnaceArrowRect(layout);
    const float burnFraction = (furnace.burnTotal > 0.0f && furnace.burnRemaining > 0.0f)
        ? std::clamp(furnace.burnRemaining / furnace.burnTotal, 0.0f, 1.0f) : 0.0f;
    const float cookFraction = std::clamp(furnace.cookProgress / FurnaceCookSeconds,
                                          0.0f, 1.0f);
    if (burnFraction > 0.0f) {
        const int rows = std::clamp(
            static_cast<int>(std::ceil(burnFraction * 13.0f)) + 1, 1, 14);
        const float top = static_cast<float>(14 - rows);
        if (assets != nullptr && assets->litProgress != 0) {
            addQuad(flame.x, flame.y + top * s, flame.width, static_cast<float>(rows) * s,
                    1.0f, 1.0f, 1.0f, 1.0f, true, 0.0f, top / 14.0f, 1.0f, 1.0f);
            drawVertices(width, height, assets->litProgress);
        } else {
            addQuad(flame.x, flame.y + top * s, flame.width, static_cast<float>(rows) * s,
                    1.0f, 0.55f, 0.1f, 1.0f, false);
            drawVertices(width, height, uiAtlas);
        }
    }
    if (cookFraction > 0.0f) {
        const int columns = std::clamp(
            static_cast<int>(std::ceil(cookFraction * 24.0f)), 1, 24);
        if (assets != nullptr && assets->burnProgress != 0) {
            addQuad(arrow.x, arrow.y, static_cast<float>(columns) * s, arrow.height,
                    1.0f, 1.0f, 1.0f, 1.0f, true,
                    0.0f, 0.0f, static_cast<float>(columns) / 24.0f, 1.0f);
            drawVertices(width, height, assets->burnProgress);
        } else {
            addQuad(arrow.x, arrow.y, static_cast<float>(columns) * s, arrow.height,
                    1.0f, 1.0f, 1.0f, 1.0f, false);
            drawVertices(width, height, uiAtlas);
        }
    }

    // Items.
    vertices.clear();
    const auto drawItem = [&](const Rect& r, const ItemStack& stack) {
        if (stack.empty()) return;
        const float pad = 1.0f * s;
        const float size = r.width - 2.0f * pad;
        if (stack.isTool()) addToolIcon(r.x + pad, r.y + pad, size, stack);
        else if (stack.isArmor()) addArmorIcon(r.x + pad, r.y + pad, size, stack.armor);
        else if (stack.isCraftItem()) addCraftItemIcon(r.x + pad, r.y + pad, size, stack.craftItem);
        else addBlockIcon(r.x + pad, r.y + pad, size, stack.type);
    };
    for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
        drawItem(mainSlotRect(layout, index), inventory.slot(static_cast<std::size_t>(index)));
    }
    for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
        drawItem(hotbarSlotRect(layout, column),
                 inventory.slot(Inventory::MainSlotCount + static_cast<std::size_t>(column)));
    }
    drawItem(furnaceSlotRect(layout, 0), furnace.input);
    drawItem(furnaceSlotRect(layout, 1), furnace.fuel);
    drawItem(furnaceSlotRect(layout, 2), furnace.output);
    drawVertices(width, height, uiAtlas);

    // Stack counts.
    vertices.clear();
    const auto drawCount = [&](const Rect& r, const ItemStack& stack) {
        if (!stack.empty() && shouldDisplayStackCount(stack.count)) {
            addStackCount(r.x, r.y, s, stack.count);
        }
    };
    for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
        drawCount(mainSlotRect(layout, index), inventory.slot(static_cast<std::size_t>(index)));
    }
    for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
        drawCount(hotbarSlotRect(layout, column),
                  inventory.slot(Inventory::MainSlotCount + static_cast<std::size_t>(column)));
    }
    drawCount(furnaceSlotRect(layout, 0), furnace.input);
    drawCount(furnaceSlotRect(layout, 1), furnace.fuel);
    drawCount(furnaceSlotRect(layout, 2), furnace.output);
    drawVertices(width, height, uiAtlas);

    // Tooltip (only while the cursor is empty).
    vertices.clear();
    ItemStack hovered{};
    if (hoverSlot >= 0) hovered = inventory.slot(static_cast<std::size_t>(hoverSlot));
    else if (hoverFurnace == 0) hovered = furnace.input;
    else if (hoverFurnace == 1) hovered = furnace.fuel;
    else if (hoverFurnace == 2) hovered = furnace.output;
    if (carried.empty() && !hovered.empty()) {
        std::string first = itemDisplayName(hovered);
        std::string second;
        if (hovered.isTool()) {
            const ToolDefinition* definition = toolDefinition(hovered.tool);
            second = "Durability: " + std::to_string(hovered.durability) + "/"
                + std::to_string(definition != nullptr ? definition->maximumDurability : 0);
        }
        const float lineAdvance = 10.0f * s;
        const float tooltipTextWidth = std::max(textWidth(first, s), textWidth(second, s));
        const float boxWidth = tooltipTextWidth + 8.0f * s;
        const float boxHeight = (second.empty() ? 1.0f : 2.0f) * lineAdvance + 4.0f * s;
        const float boxX = std::clamp(cursorPixelX + 6.0f * s, 2.0f,
            std::max(2.0f, static_cast<float>(width) - boxWidth - 2.0f));
        const float boxY = std::clamp(cursorPixelY - 6.0f * s - boxHeight, 2.0f,
            std::max(2.0f, static_cast<float>(height) - boxHeight - 2.0f));
        addQuad(boxX - s, boxY - s, boxWidth + 2.0f * s, boxHeight + 2.0f * s,
                0.063f, 0.0f, 0.063f, 0.94f, false);
        addQuad(boxX, boxY, boxWidth, boxHeight, 0.16f, 0.0f, 0.39f, 0.94f, false);
        addQuad(boxX + s, boxY + s, boxWidth - 2.0f * s, boxHeight - 2.0f * s,
                0.063f, 0.0f, 0.063f, 0.94f, false);
        addText(boxX + 4.0f * s, boxY + 3.0f * s, first.c_str(), s);
        if (!second.empty()) {
            addText(boxX + 4.0f * s, boxY + 3.0f * s + lineAdvance, second.c_str(), s,
                    0.67f, 0.67f, 0.67f);
        }
    }
    drawVertices(width, height, uiAtlas);

    // Carried stack follows the cursor.
    if (!carried.empty()) {
        const Rect hand{cursorPixelX - slotBox * 0.5f, cursorPixelY - slotBox * 0.5f,
                        slotBox, slotBox};
        vertices.clear();
        drawItem(hand, carried);
        drawVertices(width, height, uiAtlas);
        vertices.clear();
        drawCount(hand, carried);
        drawVertices(width, height, uiAtlas);
    }
}

'''

# --------------------------------------------------------------------------- edits
# (old, new) must match once; (old, new, n) must match exactly n times.
EDITS = {}
OPTIONAL = set()

EDITS["src/Chunk.hpp"] = [
("""    DeepslateDiamondOre = 21
};""",
"""    DeepslateDiamondOre = 21,
    Furnace = 22,
    LitFurnace = 23
};"""),
("""    DeepslateDiamondOre,
    Bedrock
};""",
"""    DeepslateDiamondOre,
    Bedrock,
    FurnaceFront,
    FurnaceFrontOn,
    FurnaceSide,
    FurnaceTop
};"""),
]

EDITS["src/Chunk.cpp"] = [(
"""    if (block == Block::Bedrock) return TextureTile::Bedrock;
    return TextureTile::Leaves;""",
"""    if (block == Block::Bedrock) return TextureTile::Bedrock;
    if (block == Block::Furnace || block == Block::LitFurnace) {
        if (face == static_cast<int>(BlockFace::Top)
            || face == static_cast<int>(BlockFace::Bottom)) {
            return TextureTile::FurnaceTop;
        }
        if (face == static_cast<int>(BlockFace::Front)) {
            return block == Block::LitFurnace ? TextureTile::FurnaceFrontOn
                                              : TextureTile::FurnaceFront;
        }
        return TextureTile::FurnaceSide;
    }
    return TextureTile::Leaves;""")]

EDITS["src/TextureAtlasLayout.hpp"] = [(
"constexpr int BlockRows = 5;", "constexpr int BlockRows = 6;")]

EDITS["src/WorldSave.cpp"] = [(
"    static_cast<std::uint8_t>(Block::DeepslateDiamondOre);",
"    static_cast<std::uint8_t>(Block::LitFurnace);")]

EDITS["src/Inventory.hpp"] = [
("    Diamond = 9", "    Diamond = 9,\n    IronIngot = 10,\n    Furnace = 11"),
("        && item <= CraftItem::Diamond;", "        && item <= CraftItem::Furnace;"),
]

EDITS["src/Inventory.cpp"] = [
("""        || type == Block::DiamondOre
        || type == Block::DeepslateDiamondOre;""",
"""        || type == Block::DiamondOre
        || type == Block::DeepslateDiamondOre
        || type == Block::Furnace;"""),
("""case Block::DeepslateDiamondOre: return "Deepslate Diamond Ore";""",
"""case Block::DeepslateDiamondOre: return "Deepslate Diamond Ore";
    case Block::Furnace: return "Furnace";
    case Block::LitFurnace: return "Furnace";"""),
("""    case CraftItem::Diamond: return "Diamond";""",
"""    case CraftItem::Diamond: return "Diamond";
    case CraftItem::IronIngot: return "Iron Ingot";
    case CraftItem::Furnace: return "Furnace";"""),
]

EDITS["src/Tools.cpp"] = [
("""        || block == Block::DiamondOre
        || block == Block::DeepslateDiamondOre) {
        return BlockCategory::Stone;""",
"""        || block == Block::DiamondOre
        || block == Block::DeepslateDiamondOre
        || block == Block::Furnace || block == Block::LitFurnace) {
        return BlockCategory::Stone;"""),
("""    } else if (block == Block::Bedrock) {
        duration = 3600.0f;""",
"""    } else if (block == Block::Furnace || block == Block::LitFurnace) {
        duration = 1.3f;
    } else if (block == Block::Bedrock) {
        duration = 3600.0f;"""),
]

EDITS["src/Crafting.hpp"] = [(
"DiamondBoots,\n    Count", "DiamondBoots,\n    Furnace,\n    Count")]

EDITS["src/Crafting.cpp"] = [
("CraftItem::RawIron", "CraftItem::IronIngot", 8),
("    // Raw iron stands in for ingots until there is a furnace.",
 "    // Iron gear needs ingots: smelt raw iron in a furnace."),
("""     {Block::Air, CraftItem::Diamond, 4}, {}, CraftItem::None, ToolType::None, 1,
     ArmorType::DiamondBoots}
}};""",
"""     {Block::Air, CraftItem::Diamond, 4}, {}, CraftItem::None, ToolType::None, 1,
     ArmorType::DiamondBoots},
    {CraftRecipeId::Furnace, "Furnace",
     {Block::Cobblestone, CraftItem::None, 8}, {}, CraftItem::Furnace, ToolType::None, 1}
}};"""),
("""     {DiamondItem, {}, DiamondItem, {}}}
}};""",
"""     {DiamondItem, {}, DiamondItem, {}}},
    // Furnace: ring of 8 cobblestone
    {3, 3, false, true, {Cobble, Cobble, Cobble, Cobble, {}, Cobble, Cobble, Cobble, Cobble}}
}};"""),
]

EDITS["src/RecipeBook.cpp"] = [(
"""    case CraftRecipeId::CraftingTable:
    case CraftRecipeId::Chest:
        return RecipeTab::Building;""",
"""    case CraftRecipeId::CraftingTable:
    case CraftRecipeId::Chest:
    case CraftRecipeId::Furnace:
        return RecipeTab::Building;""")]

EDITS["src/DroppedItems.hpp"] = [(
"static_cast<std::size_t>(Block::Gravel) + 1;",
"static_cast<std::size_t>(Block::LitFurnace) + 1;")]

EDITS["src/DroppedItems.cpp"] = [(
"blockId <= static_cast<int>(Block::Gravel); ++blockId) {",
"blockId <= static_cast<int>(Block::LitFurnace); ++blockId) {")]

EDITS["src/BlockInteraction.cpp"] = [
("""        || actual == Block::Air || !Inventory::isValidBlock(actual)) {""",
"""        || actual == Block::Air
        || !Inventory::isValidBlock(
               actual == Block::LitFurnace ? Block::Furnace : actual)) {"""),
("""    const Block dropped = actual == Block::Stone ? Block::Cobblestone : actual;""",
"""    const Block dropped = actual == Block::Stone ? Block::Cobblestone
        : actual == Block::LitFurnace ? Block::Furnace : actual;"""),
("""    const Block placementBlock = stack.isCraftItem()
            && stack.craftItem == CraftItem::CraftingTable
        ? Block::CraftingTable : stack.type;""",
"""    Block placementBlock = stack.type;
    if (stack.isCraftItem()) {
        if (stack.craftItem == CraftItem::CraftingTable) {
            placementBlock = Block::CraftingTable;
        } else if (stack.craftItem == CraftItem::Furnace) {
            placementBlock = Block::Furnace;
        }
    }"""),
]

EDITS["src/TextureAtlas.hpp"] = [(
"    DiamondSword,\n};", "    DiamondSword,\n    IronIngot,\n};")]

EDITS["src/UiAssets.hpp"] = [(
"    GLuint bookButtonHighlighted{0};    // button_highlighted.png\n",
"""    GLuint bookButtonHighlighted{0};    // button_highlighted.png
    UiBackground furnace;               // gui/furnace.png (176x166 panel)
    GLuint litProgress{0};              // lit_progress.png (flame, 14x14)
    GLuint burnProgress{0};             // burn_progress.png (arrow, 24x16)
""")]

EDITS["src/UiAssets.cpp"] = [
("""    loadPanel(directory + "/gui/recipe_book.png", 147, 166, assets.recipeBook);
""",
"""    loadPanel(directory + "/gui/recipe_book.png", 147, 166, assets.recipeBook);
    loadPanel(directory + "/gui/furnace.png", 176, 166, assets.furnace);
"""),
("""        directory + "/gui/recipe_book/button_highlighted.png"});
""",
"""        directory + "/gui/recipe_book/button_highlighted.png"});
    assets.litProgress = loadFirstTexture("lit_progress.png", {
        directory + "/gui/lit_progress.png",
        directory + "/gui/recipe_book/lit_progress.png"});
    assets.burnProgress = loadFirstTexture("burn_progress.png", {
        directory + "/gui/burn_progress.png",
        directory + "/gui/recipe_book/burn_progress.png"});
"""),
("assets.bookButton, assets.bookButtonHighlighted};",
 "assets.bookButton, assets.bookButtonHighlighted,\n"
 "                               assets.furnace.texture, assets.litProgress,\n"
 "                               assets.burnProgress};"),
]

EDITS["src/InventoryUI.hpp"] = [
("""#include "UiAssets.hpp"
""", """#include "UiAssets.hpp"
#include "Furnace.hpp"
"""),
("""    int armorSlotAt(int width, int height, double cursorX, double cursorY,
                    bool inventoryOpen, bool recipeBookOpen = false) const;
""",
"""    int armorSlotAt(int width, int height, double cursorX, double cursorY,
                    bool inventoryOpen, bool recipeBookOpen = false) const;
    // Furnace screen: 0 = input, 1 = fuel, 2 = output, -1 = none.
    int furnaceSlotAt(int width, int height, double cursorX, double cursorY) const;
    void drawFurnace(int width, int height, const Inventory& inventory,
                     const ItemStack& carried, double cursorX, double cursorY,
                     const FurnaceState& furnace, GLuint atlas, GLuint uiAtlas);
"""),
]

EDITS["src/InventoryUI.cpp"] = [
("""Rect hotbarSlotRect(const Layout& layout, int column) {""",
"""Rect furnaceSlotRect(const Layout& layout, int index) {
    switch (index) {
    case 0: return guiRect(layout, 55.0f, 16.0f, 18.0f, 18.0f);   // input
    case 1: return guiRect(layout, 55.0f, 52.0f, 18.0f, 18.0f);   // fuel
    default: return guiRect(layout, 115.0f, 34.0f, 18.0f, 18.0f); // output
    }
}

Rect furnaceFlameRect(const Layout& layout) {
    return guiRect(layout, 56.0f, 36.0f, 14.0f, 14.0f);
}

Rect furnaceArrowRect(const Layout& layout) {
    return guiRect(layout, 79.0f, 34.0f, 24.0f, 16.0f);
}

Rect hotbarSlotRect(const Layout& layout, int column) {"""),
("""           || item == CraftItem::Diamond) {""",
"""           || item == CraftItem::Diamond
           || item == CraftItem::IronIngot) {"""),
("""        : item == CraftItem::Diamond ? UiTextureTile::Diamond
        : UiTextureTile::Stick;""",
"""        : item == CraftItem::Diamond ? UiTextureTile::Diamond
        : item == CraftItem::IronIngot ? UiTextureTile::IronIngot
        : UiTextureTile::Stick;"""),
("""    } else if (item == CraftItem::CraftingTable) {
        addBlockIcon(x, y, size, Block::CraftingTable);""",
"""    } else if (item == CraftItem::CraftingTable) {
        addBlockIcon(x, y, size, Block::CraftingTable);
    } else if (item == CraftItem::Furnace) {
        addBlockIcon(x, y, size, Block::Furnace);"""),
("""void InventoryUI::flush(const std::vector<float>& data, GLuint texture,""",
 DRAW_FURNACE + """void InventoryUI::flush(const std::vector<float>& data, GLuint texture,"""),
]

EDITS["src/main.cpp"] = [
("""#include "DroppedItems.hpp"
""", """#include "DroppedItems.hpp"
#include "Furnace.hpp"
"""),
("""bool inventoryOpen = false;
bool craftingOpen = false;
""", """bool inventoryOpen = false;
bool craftingOpen = false;
bool furnaceOpen = false;
"""),
("""    int craftingGridSize = 2;
    std::array<ItemStack, 9> craftingGrid{};
""",
"""    int craftingGridSize = 2;
    std::array<ItemStack, 9> craftingGrid{};
    FurnaceManager furnaces;
    int furnaceX = 0;
    int furnaceY = 0;
    int furnaceZ = 0;
    {
        std::string furnaceLoadError;
        if (!loadFurnaces(worldDirectory, furnaces, furnaceLoadError)) {
            std::cerr << "Could not load furnaces: " << furnaceLoadError << '\\n';
        }
    }
"""),
("""        inventoryOpen = false;
        craftingOpen = false;
""", """        inventoryOpen = false;
        craftingOpen = false;
        furnaceOpen = false;
"""),
("""            if (leftClicked && inventoryUI.toggleRecipeBookButtonAt(""",
"""            if (furnaceOpen) {
                FurnaceState& furnace = furnaces.open(furnaceX, furnaceY, furnaceZ);
                const int furnaceSlot = inventoryUI.furnaceSlotAt(
                    framebufferWidth, framebufferHeight, cursorX, cursorY);
                const int slot = inventoryUI.slotAt(
                    framebufferWidth, framebufferHeight, cursorX, cursorY, true, false);
                if (furnaceSlot >= 0) {
                    if (shiftDown) furnaceQuickMoveOut(furnace, furnaceSlot, inventory);
                    else furnaceClick(furnace, furnaceSlot, leftClicked, carried);
                } else if (slot >= 0) {
                    const std::size_t index = static_cast<std::size_t>(slot);
                    if (shiftDown) {
                        if (!furnaceQuickMoveIn(furnace, inventory, index)) {
                            inventory.quickMove(index);
                        }
                    } else if (leftClicked) {
                        inventory.moveCarried(index, carried);
                    } else {
                        inventory.moveCarriedSplit(index, carried);
                    }
                } else if (!carried.empty()
                           && !inventoryUI.panelContains(framebufferWidth, framebufferHeight,
                                                         cursorX, cursorY, false)) {
                    ItemStack thrown = carried;
                    if (rightClicked && thrown.count > 1) thrown.count = 1;
                    if (dropStack(thrown)) {
                        carried.count -= thrown.count;
                        if (carried.count <= 0) carried = {};
                    }
                }
                lastSlotClickIndex = -1;
            } else if (leftClicked && inventoryUI.toggleRecipeBookButtonAt("""),
("""                if (breakTargetedBlock(world, droppedItems, breakParticles, inventory,
                                       selectedToolSlot, target)) {
                    soundManager.playBreak(target.blockType);
                }""",
"""                const bool furnaceTarget = target.blockType == Block::Furnace
                    || target.blockType == Block::LitFurnace;
                if ((!furnaceTarget
                     || furnaces.canRelease(target.block.x, target.block.y,
                                            target.block.z, inventory))
                    && breakTargetedBlock(world, droppedItems, breakParticles, inventory,
                                          selectedToolSlot, target)) {
                    if (furnaceTarget) {
                        furnaces.release(target.block.x, target.block.y,
                                         target.block.z, inventory);
                    }
                    soundManager.playBreak(target.blockType);
                }"""),
("""            } else {
                const bool intersects = player.intersectsBlock(""",
"""            } else if (target.blockType == Block::Furnace
                       || target.blockType == Block::LitFurnace) {
                furnaceX = target.block.x;
                furnaceY = target.block.y;
                furnaceZ = target.block.z;
                furnaces.open(furnaceX, furnaceY, furnaceZ);
                furnaceOpen = true;
                craftingOpen = true;
                craftingGridSize = 3;
                recipeBook.close();
                glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_NORMAL);
                firstMouse = true;
            } else {
                const bool intersects = player.intersectsBlock("""),
("""        droppedItems.update(world, inventory, player.position(), deltaTime);""",
"""        droppedItems.update(world, inventory, player.position(), deltaTime);
        furnaces.update(world, deltaTime);"""),
("""            inventoryUI.draw(width, height, inventory, carried, cursorX, cursorY,
                             inventoryOpen, craftingOpen, craftingGridSize, craftingGrid,
                             recipeBook, drawRecipes,
                             textureAtlas, uiAtlas, program, droppedItems);""",
"""            if (furnaceOpen) {
                const FurnaceState* shownFurnace = furnaces.find(furnaceX, furnaceY, furnaceZ);
                const FurnaceState emptyFurnace{};
                inventoryUI.drawFurnace(width, height, inventory, carried, cursorX, cursorY,
                                        shownFurnace != nullptr ? *shownFurnace : emptyFurnace,
                                        textureAtlas, uiAtlas);
            } else {
                inventoryUI.draw(width, height, inventory, carried, cursorX, cursorY,
                                 inventoryOpen, craftingOpen, craftingGridSize, craftingGrid,
                                 recipeBook, drawRecipes,
                                 textureAtlas, uiAtlas, program, droppedItems);
            }"""),
("""    inventoryError.clear();
    const bool craftingGridReturned""",
"""    {
        std::string furnaceSaveError;
        if (!saveFurnaces(worldDirectory, furnaces, furnaceSaveError)) {
            std::cerr << "Could not save furnaces: " << furnaceSaveError << '\\n';
        }
    }
    inventoryError.clear();
    const bool craftingGridReturned"""),
]

EDITS["assets/textures/generate_atlas.py"] = [
("BLOCK_ROWS = 5", "BLOCK_ROWS = 6"),
("""    ("blocks/bedrock.png", "Bedrock")
)""",
"""    ("blocks/bedrock.png", "Bedrock"),
    ("blocks/furnace_front.png", "Furnace front"),
    ("blocks/furnace_front_on.png", "Furnace front (lit)"),
    ("blocks/furnace_side.png", "Furnace side"),
    ("blocks/furnace_top.png", "Furnace top"),
)"""),
("""    ("items/diamond_sword.png", "Diamond sword"),
)""",
"""    ("items/diamond_sword.png", "Diamond sword"),
    ("items/iron_ingot.png", "Iron ingot"),
)"""),
("""    "items/diamond_sword.png",
}""",
"""    "items/diamond_sword.png",
    "items/iron_ingot.png",
}"""),
]

EDITS["tests/TextureAtlasTests.py"] = [
("(120, 60)", "(120, 120)"),
("(132, 44)", "(132, 88)"),
]
OPTIONAL.add("tests/TextureAtlasTests.py")

NEW_FILES = {
    "src/Furnace.hpp": FURNACE_HPP,
    "src/Furnace.cpp": FURNACE_CPP,
}

# --------------------------------------------------------------------------- apply
texts = {}
for name, edits in EDITS.items():
    path = root / name
    if not path.is_file():
        if name in OPTIONAL:
            print("skipping (not found):", name)
            continue
        sys.exit(f"ERROR: {path} not found (run from the project root)")
    text = path.read_text(encoding="utf-8")
    ok = True
    for edit in edits:
        old, new = edit[0], edit[1]
        expected = edit[2] if len(edit) > 2 else 1
        found = text.count(old)
        if found != expected:
            if name in OPTIONAL:
                print(f"skipping {name}: anchor matched {found} times")
                ok = False
                break
            sys.exit(f"ERROR: in {name} an anchor matched {found} times "
                     f"(expected {expected}):\n{old[:160]}...\n"
                     "Nothing was changed. Send me this file again.")
        text = text.replace(old, new)
    if ok:
        texts[name] = text

for name, text in texts.items():
    path = root / name
    shutil.copy2(path, str(path) + ".before_furnace")
    path.write_text(text, encoding="utf-8")
    print("patched", path)

for name, text in NEW_FILES.items():
    path = root / name
    if path.exists():
        shutil.copy2(path, str(path) + ".before_furnace")
    path.write_text(text, encoding="utf-8")
    print("wrote  ", path)

# --------------------------------------------------------------------------- atlases
if not skip_atlas:
    textures = root / "assets" / "textures"
    for atlas in ("atlas.png", "ui_atlas.png"):
        if (textures / atlas).is_file():
            shutil.copy2(textures / atlas, textures / (atlas + ".before_furnace"))
    result = subprocess.run([sys.executable, "generate_atlas.py"], cwd=textures)
    if result.returncode != 0:
        print("WARNING: generate_atlas.py failed; run it yourself from assets/textures")
    else:
        print("atlases regenerated")

print("Done. Rebuild:  cmake -S . -B build && cmake --build build")
print("If CMakeLists.txt lists sources by hand, add src/Furnace.cpp to the game target.")
