#!/usr/bin/env python3
"""
Adds a placeable, persistent storage CHEST (27 slots).
Run from the project root, after apply_furnace.py, apply_furnace_fix2.py and
apply_glass_charcoal.py:

    python3 apply_chest.py            (add --skip-atlas to keep the current atlases)

  * Block::Chest; crafted/picked-up chests are placed with right click, right click opens it
  * chest screen: left/right click, Shift+click moves stacks in/out, contents are saved
    to worlds/<w>/chests.dat, breaking a chest returns its items to your inventory
    (the chest will not break if they do not fit)
  * the block atlas gets 3 chest tiles cut from entity/chest/normal.png
  * crafting tables / furnaces / chests picked up from the world now stack with the
    crafted ones
Backups: <file>.before_chest. All-or-nothing.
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
if not (root / "src").is_dir():
    sys.exit("ERROR: run this from the project root (folder containing src/)")

CHEST_HPP = r'''#pragma once

#include "Inventory.hpp"

#include <array>
#include <cstddef>
#include <filesystem>
#include <map>
#include <string>

constexpr std::size_t ChestSlotCount = 27;

struct ChestState {
    std::array<ItemStack, ChestSlotCount> slots{};
};

struct ChestKey {
    int x{0};
    int y{0};
    int z{0};
    bool operator<(const ChestKey& other) const {
        if (x != other.x) return x < other.x;
        if (y != other.y) return y < other.y;
        return z < other.z;
    }
};

class ChestManager {
public:
    // Finds the chest at this block, creating an empty one if needed.
    ChestState& open(int x, int y, int z);
    ChestState* find(int x, int y, int z);
    void restore(int x, int y, int z, const ChestState& state);
    void clear() { chests.clear(); }
    const std::map<ChestKey, ChestState>& all() const { return chests; }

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

bool saveChests(const std::filesystem::path& worldDirectory,
                const ChestManager& chests, std::string& error);
bool loadChests(const std::filesystem::path& worldDirectory,
                ChestManager& chests, std::string& error);
'''

CHEST_CPP = r'''#include "Chest.hpp"

#include "Tools.hpp"

#include <algorithm>
#include <array>
#include <cstdint>
#include <fstream>
#include <iterator>
#include <system_error>
#include <vector>

namespace {

constexpr std::array<unsigned char, 8> Magic{{'M', 'V', 'C', 'H', 'E', 'S', 'T', '1'}};
constexpr std::uint32_t FileVersion = 1;
constexpr std::size_t HeaderSize = 8 + 4 + 4;
constexpr std::size_t ItemBytes = 12;
constexpr std::size_t EntryBytes = 12 + ChestSlotCount * ItemBytes;
constexpr std::uint32_t MaximumChests = 100000;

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
    if (!read32(data, offset, durability) || durability > 100000U
        || offset + 2 > data.size()) {
        return false;
    }
    item.durability = static_cast<int>(durability);
    item.craftItem = static_cast<CraftItem>(data[offset++]);
    item.armor = static_cast<ArmorType>(data[offset++]);
    return true;
}

bool validChestStack(const ItemStack& item) {
    if (item.empty()) return item.count == 0 && item.durability == 0;
    if (item.isArmor()) {
        return isValidArmorType(item.armor) && item.type == Block::Air
            && item.tool == ToolType::None && item.craftItem == CraftItem::None
            && item.count == 1 && item.durability == 0;
    }
    if (item.isTool()) {
        const ToolDefinition* definition = toolDefinition(item.tool);
        return definition != nullptr && item.type == Block::Air
            && item.craftItem == CraftItem::None && item.count == 1
            && item.durability > 0 && item.durability <= definition->maximumDurability;
    }
    if (item.count <= 0 || item.count > Inventory::MaximumStackSize
        || item.durability != 0) {
        return false;
    }
    if (item.isCraftItem()) {
        return item.type == Block::Air && isValidCraftItem(item.craftItem);
    }
    return Inventory::isValidBlock(item.type);
}

// Moves `stack` into the inventory (armor goes through addArmor); true when all fit.
bool giveToInventory(Inventory& inventory, ItemStack& stack) {
    if (stack.empty()) return true;
    if (stack.isArmor()) {
        if (!inventory.addArmor(stack.armor)) return false;
        stack = {};
        return true;
    }
    return insertStack(inventory, stack);
}

bool stackable(const ItemStack& stack) {
    return !stack.isTool() && !stack.isArmor();
}

}  // namespace

ChestState& ChestManager::open(int x, int y, int z) {
    return chests[ChestKey{x, y, z}];
}

ChestState* ChestManager::find(int x, int y, int z) {
    const auto it = chests.find(ChestKey{x, y, z});
    return it == chests.end() ? nullptr : &it->second;
}

void ChestManager::restore(int x, int y, int z, const ChestState& state) {
    chests[ChestKey{x, y, z}] = state;
}

bool ChestManager::canRelease(int x, int y, int z, const Inventory& inventory) const {
    const auto it = chests.find(ChestKey{x, y, z});
    if (it == chests.end()) return true;
    Inventory candidate = inventory;
    for (const ItemStack& stack : it->second.slots) {
        ItemStack moving = stack;
        if (!giveToInventory(candidate, moving)) return false;
    }
    return true;
}

void ChestManager::release(int x, int y, int z, Inventory& inventory) {
    const auto it = chests.find(ChestKey{x, y, z});
    if (it == chests.end()) return;
    for (const ItemStack& stack : it->second.slots) {
        ItemStack moving = stack;
        giveToInventory(inventory, moving);
    }
    chests.erase(it);
}

bool chestClick(ChestState& chest, std::size_t slot, bool leftClick, ItemStack& carried) {
    if (slot >= ChestSlotCount) return false;
    return leftClick ? placeCarried(chest.slots[slot], carried)
                     : splitCarried(chest.slots[slot], carried);
}

bool chestQuickMoveOut(ChestState& chest, std::size_t slot, Inventory& inventory) {
    if (slot >= ChestSlotCount || chest.slots[slot].empty()) return false;
    ItemStack moving = chest.slots[slot];
    const int before = moving.count;
    giveToInventory(inventory, moving);
    const bool changed = moving.empty() || moving.count != before;
    chest.slots[slot] = moving;
    return changed;
}

bool chestQuickMoveIn(ChestState& chest, Inventory& inventory, std::size_t slotIndex) {
    if (slotIndex >= Inventory::SlotCount) return false;
    ItemStack stack = inventory.slot(slotIndex);
    if (stack.empty()) return false;
    const int original = stack.count;

    if (stackable(stack)) {
        for (ItemStack& target : chest.slots) {
            if (stack.empty()) break;
            if (target.empty() || !stacksMerge(target, stack)) continue;
            const int moved = std::min(stack.count,
                                       Inventory::MaximumStackSize - target.count);
            if (moved <= 0) continue;
            target.count += moved;
            stack.count -= moved;
            if (stack.count <= 0) stack = {};
        }
    }
    for (ItemStack& target : chest.slots) {
        if (stack.empty()) break;
        if (!target.empty()) continue;
        target = stack;
        stack = {};
    }

    if (!stack.empty() && stack.count == original) return false;  // chest is full
    return inventory.setSlot(slotIndex, stack);
}

bool saveChests(const std::filesystem::path& worldDirectory,
                const ChestManager& chests, std::string& error) {
    std::vector<unsigned char> bytes(Magic.begin(), Magic.end());
    append32(bytes, FileVersion);
    append32(bytes, static_cast<std::uint32_t>(chests.all().size()));

    for (const auto& entry : chests.all()) {
        append32(bytes, static_cast<std::uint32_t>(entry.first.x));
        append32(bytes, static_cast<std::uint32_t>(entry.first.y));
        append32(bytes, static_cast<std::uint32_t>(entry.first.z));
        for (const ItemStack& stack : entry.second.slots) {
            if (!validChestStack(stack)) {
                error = "Invalid chest contents";
                return false;
            }
            appendItem(bytes, stack);
        }
    }

    std::error_code ec;
    std::filesystem::create_directories(worldDirectory, ec);
    if (ec) {
        error = "Could not create chest save directory: " + ec.message();
        return false;
    }

    const auto path = worldDirectory / "chests.dat";
    const auto temporary = std::filesystem::path(path.string() + ".tmp");
    {
        std::ofstream output(temporary, std::ios::binary | std::ios::trunc);
        if (!output) {
            error = "Could not open temporary chest file";
            return false;
        }
        output.write(reinterpret_cast<const char*>(bytes.data()),
                     static_cast<std::streamsize>(bytes.size()));
        output.flush();
        if (!output) {
            error = "Could not write chest file";
            output.close();
            std::filesystem::remove(temporary, ec);
            return false;
        }
    }
    std::filesystem::rename(temporary, path, ec);
    if (ec) {
        error = "Could not replace chest file: " + ec.message();
        std::error_code ignored;
        std::filesystem::remove(temporary, ignored);
        return false;
    }
    return true;
}

bool loadChests(const std::filesystem::path& worldDirectory,
                ChestManager& chests, std::string& error) {
    chests.clear();
    const auto path = worldDirectory / "chests.dat";
    std::error_code ec;
    if (!std::filesystem::exists(path, ec)) return !ec;

    std::ifstream input(path, std::ios::binary);
    if (!input) {
        error = "Could not open chest file";
        return false;
    }
    const std::vector<unsigned char> bytes((std::istreambuf_iterator<char>(input)),
                                           std::istreambuf_iterator<char>());
    if (bytes.size() < HeaderSize
        || !std::equal(Magic.begin(), Magic.end(), bytes.begin())) {
        error = "Invalid chest file header";
        return false;
    }

    std::size_t offset = Magic.size();
    std::uint32_t version = 0;
    std::uint32_t count = 0;
    if (!read32(bytes, offset, version) || !read32(bytes, offset, count)
        || version != FileVersion || count > MaximumChests
        || bytes.size() != HeaderSize + static_cast<std::size_t>(count) * EntryBytes) {
        error = "Unsupported or damaged chest file";
        return false;
    }

    ChestManager loaded;
    for (std::uint32_t i = 0; i < count; ++i) {
        std::uint32_t rawX = 0;
        std::uint32_t rawY = 0;
        std::uint32_t rawZ = 0;
        if (!read32(bytes, offset, rawX) || !read32(bytes, offset, rawY)
            || !read32(bytes, offset, rawZ)) {
            error = "Invalid chest data";
            return false;
        }
        ChestState state;
        for (ItemStack& stack : state.slots) {
            if (!readItem(bytes, offset, stack) || !validChestStack(stack)) {
                error = "Invalid chest data";
                return false;
            }
        }
        loaded.restore(static_cast<int>(rawX), static_cast<int>(rawY),
                       static_cast<int>(rawZ), state);
    }
    chests = std::move(loaded);
    return true;
}
'''

DRAW_CHEST = r'''int InventoryUI::chestSlotAt(int width, int height, double cursorX,
                             double cursorY) const {
    if (width <= 0 || height <= 0) return -1;
    const Layout layout = makeLayout(width, height, false);
    const float x = static_cast<float>(cursorX);
    const float y = static_cast<float>(cursorY);
    for (int index = 0; index < static_cast<int>(ChestSlotCount); ++index) {
        if (chestSlotRect(layout, index).contains(x, y)) return index;
    }
    return -1;
}

void InventoryUI::drawChest(int width, int height, const Inventory& inventory,
                            const ItemStack& carried, double cursorX, double cursorY,
                            const ChestState& chest, GLuint atlas, GLuint uiAtlas) {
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
    const int hoverChest = chestSlotAt(width, height, cursorX, cursorY);
    const bool hasPanel = assets != nullptr && assets->chestPanel.valid();

    addQuad(0.0f, 0.0f, static_cast<float>(width), static_cast<float>(height),
            0.06f, 0.06f, 0.06f, 0.72f, false);
    if (hasPanel) {
        // gui/generic_54.png: the chest rows on top (70 px) + the 96 px inventory part,
        // which gives the same 166 px tall panel as the other screens.
        const UiBackground& background = assets->chestPanel;
        const float vSpan = background.v1 - background.v0;
        drawVertices(width, height, uiAtlas);
        addQuad(layout.panel.x, layout.panel.y, layout.panel.width, 70.0f * s,
                1.0f, 1.0f, 1.0f, 1.0f, true, background.u0, background.v0,
                background.u1, background.v0 + vSpan * (70.0f / 222.0f));
        addQuad(layout.panel.x, layout.panel.y + 70.0f * s, layout.panel.width, 96.0f * s,
                1.0f, 1.0f, 1.0f, 1.0f, true, background.u0,
                background.v0 + vSpan * (126.0f / 222.0f), background.u1, background.v1);
        drawVertices(width, height, background.texture);
    } else {
        addPanel(layout.panel.x, layout.panel.y, layout.panel.width, layout.panel.height, s);
        for (int index = 0; index < static_cast<int>(ChestSlotCount); ++index) {
            const Rect r = chestSlotRect(layout, index);
            addInsetSlot(r.x, r.y, slotBox);
        }
        for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
            const Rect r = mainSlotRect(layout, index);
            addInsetSlot(r.x, r.y, slotBox);
        }
        for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
            const Rect r = hotbarSlotRect(layout, column);
            addInsetSlot(r.x, r.y, slotBox);
        }
    }

    const float titleR = 0.25f;
    addText(layout.panel.x + 8.0f * s, layout.panel.y + 6.0f * s, "Chest", s,
            titleR, titleR, titleR, false);
    addText(layout.panel.x + 8.0f * s, layout.panel.y + 72.0f * s, "Inventory", s,
            titleR, titleR, titleR, false);

    if (hoverSlot >= 0) {
        const Rect r = hoverSlot < static_cast<int>(Inventory::MainSlotCount)
            ? mainSlotRect(layout, hoverSlot)
            : hotbarSlotRect(layout, hoverSlot - static_cast<int>(Inventory::MainSlotCount));
        addSlotHover(r.x, r.y, slotBox);
    }
    if (hoverChest >= 0) {
        const Rect r = chestSlotRect(layout, hoverChest);
        addSlotHover(r.x, r.y, slotBox);
    }
    drawVertices(width, height, uiAtlas);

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
    for (int index = 0; index < static_cast<int>(ChestSlotCount); ++index) {
        drawItem(chestSlotRect(layout, index), chest.slots[static_cast<std::size_t>(index)]);
    }
    for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
        drawItem(mainSlotRect(layout, index), inventory.slot(static_cast<std::size_t>(index)));
    }
    for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
        drawItem(hotbarSlotRect(layout, column),
                 inventory.slot(Inventory::MainSlotCount + static_cast<std::size_t>(column)));
    }
    drawVertices(width, height, uiAtlas);

    // Stack counts.
    vertices.clear();
    const auto drawCount = [&](const Rect& r, const ItemStack& stack) {
        if (!stack.empty() && shouldDisplayStackCount(stack.count)) {
            addStackCount(r.x, r.y, s, stack.count);
        }
    };
    for (int index = 0; index < static_cast<int>(ChestSlotCount); ++index) {
        drawCount(chestSlotRect(layout, index), chest.slots[static_cast<std::size_t>(index)]);
    }
    for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
        drawCount(mainSlotRect(layout, index), inventory.slot(static_cast<std::size_t>(index)));
    }
    for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
        drawCount(hotbarSlotRect(layout, column),
                  inventory.slot(Inventory::MainSlotCount + static_cast<std::size_t>(column)));
    }
    drawVertices(width, height, uiAtlas);

    // Tooltip (only while the cursor is empty).
    vertices.clear();
    ItemStack hovered{};
    if (hoverSlot >= 0) hovered = inventory.slot(static_cast<std::size_t>(hoverSlot));
    else if (hoverChest >= 0) hovered = chest.slots[static_cast<std::size_t>(hoverChest)];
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

CHEST_ATLAS_FUNCTION = r'''def composite_rgba(source_dir, relative_path):
    """Tiles cut from a sheet instead of a file: 'composite:chest_top|chest_side|chest_front'
    are made from entity/chest/normal.png (64x64): lid on top of the body, latch on the front."""
    part = relative_path.split(":", 1)[1]
    sheet_path = resolve_tile_path(source_dir, "entity/chest/normal.png")
    if sheet_path is None:
        print("note: entity/chest/normal.png is missing, drawing a brown chest placeholder")
        return [bytearray((0x8b, 0x5a, 0x2b, 255) * 16) for _ in range(16)]
    sheet = read_rgba_png(sheet_path)

    def crop(x0, y0, width, height):
        return [bytearray(sheet[y0 + y][x0 * 4:(x0 + width) * 4]) for y in range(height)]

    if part == "chest_top":
        return _resize_nearest(crop(14, 0, 14, 14), 14, 14, 16)
    lid_x, body_x = (14, 14) if part == "chest_front" else (0, 0)
    rows = crop(lid_x, 14, 14, 5) + crop(body_x, 33, 14, 10)  # 14 wide, 15 tall
    if part == "chest_front":
        latch = crop(1, 1, 2, 4)
        for y in range(4):
            for x in range(2):
                pixel = latch[y][x * 4:x * 4 + 4]
                if pixel[3] > 0:
                    rows[3 + y][(6 + x) * 4:(6 + x) * 4 + 4] = pixel
    return _resize_nearest(rows, 14, 15, 16)


def build_atlas('''

EDITS = {}

EDITS["src/Chunk.hpp"] = [
("    Glass = 24\n};", "    Glass = 24,\n    Chest = 25\n};"),
("    FurnaceTop,\n    Glass\n};",
 "    FurnaceTop,\n    Glass,\n    ChestTop,\n    ChestSide,\n    ChestFront\n};"),
]
EDITS["src/Chunk.cpp"] = [(
"    if (block == Block::Glass) return TextureTile::Glass;",
"""    if (block == Block::Chest) {
        if (face == static_cast<int>(BlockFace::Top)
            || face == static_cast<int>(BlockFace::Bottom)) {
            return TextureTile::ChestTop;
        }
        return face == static_cast<int>(BlockFace::Front) ? TextureTile::ChestFront
                                                          : TextureTile::ChestSide;
    }
    if (block == Block::Glass) return TextureTile::Glass;""")]

EDITS["src/WorldSave.cpp"] = [(
"static_cast<std::uint8_t>(Block::Glass);", "static_cast<std::uint8_t>(Block::Chest);")]
EDITS["src/DroppedItems.hpp"] = [(
"static_cast<std::size_t>(Block::Glass) + 1;", "static_cast<std::size_t>(Block::Chest) + 1;")]
EDITS["src/DroppedItems.cpp"] = [(
"blockId <= static_cast<int>(Block::Glass); ++blockId) {",
"blockId <= static_cast<int>(Block::Chest); ++blockId) {")]

EDITS["src/SoundManager.cpp"] = [(
"""    case Block::CraftingTable:
        category = SoundCategory::Wood;""",
"""    case Block::CraftingTable:
    case Block::Chest:
        category = SoundCategory::Wood;""")]

EDITS["src/Tools.cpp"] = [
("""    if (block == Block::Wood || block == Block::JungleLog
        || block == Block::AcaciaLog) {
        return BlockCategory::Wood;""",
"""    if (block == Block::Wood || block == Block::JungleLog
        || block == Block::AcaciaLog || block == Block::Chest) {
        return BlockCategory::Wood;"""),
("""               || block == Block::CraftingTable) {""",
"""               || block == Block::CraftingTable
               || block == Block::Chest) {"""),
]

EDITS["src/Inventory.cpp"] = [
("""        || type == Block::Glass;""", """        || type == Block::Glass
        || type == Block::Chest;"""),
("""    case Block::Glass: return "Glass";""",
 """    case Block::Glass: return "Glass";
    case Block::Chest: return "Chest";"""),
("""int Inventory::add(Block type, int count) {
    if (!isValidBlock(type) || count <= 0) return count;""",
"""int Inventory::add(Block type, int count) {
    if (!isValidBlock(type) || count <= 0) return count;
    // Placeable "device" blocks live in the inventory as craft items, so crafted and
    // picked-up copies stack together.
    if (type == Block::CraftingTable) return add(CraftItem::CraftingTable, count);
    if (type == Block::Furnace) return add(CraftItem::Furnace, count);
    if (type == Block::Chest) return add(CraftItem::Chest, count);"""),
]

EDITS["src/BlockInteraction.cpp"] = [(
"""        } else if (stack.craftItem == CraftItem::Furnace) {
            placementBlock = Block::Furnace;
        }""",
"""        } else if (stack.craftItem == CraftItem::Furnace) {
            placementBlock = Block::Furnace;
        } else if (stack.craftItem == CraftItem::Chest) {
            placementBlock = Block::Chest;
        }""")]

EDITS["src/UiAssets.hpp"] = [(
"    GLuint burnProgress{0};             // burn_progress.png (arrow, 24x16)\n",
"""    GLuint burnProgress{0};             // burn_progress.png (arrow, 24x16)
    UiBackground chestPanel;            // gui/generic_54.png (176x222), optional
""")]
EDITS["src/UiAssets.cpp"] = [
("""    loadPanel(directory + "/gui/furnace.png", 176, 166, assets.furnace);
""",
"""    loadPanel(directory + "/gui/furnace.png", 176, 166, assets.furnace);
    for (const char* candidate : {"/gui/generic_54.png", "/gui/container/generic_54.png"}) {
        std::error_code ignored;
        if (std::filesystem::exists(directory + candidate, ignored)
            && loadPanel(directory + candidate, 176, 222, assets.chestPanel)) {
            break;
        }
    }
"""),
("""                               assets.furnace.texture, assets.litProgress,
                               assets.burnProgress};""",
"""                               assets.furnace.texture, assets.litProgress,
                               assets.burnProgress, assets.chestPanel.texture};"""),
]

EDITS["src/InventoryUI.hpp"] = [
("""#include "Furnace.hpp"
""", """#include "Furnace.hpp"
#include "Chest.hpp"
"""),
("""                     const FurnaceState& furnace, GLuint atlas, GLuint uiAtlas);
""",
"""                     const FurnaceState& furnace, GLuint atlas, GLuint uiAtlas);
    // Chest screen: 0..26 = chest slot, -1 = none.
    int chestSlotAt(int width, int height, double cursorX, double cursorY) const;
    void drawChest(int width, int height, const Inventory& inventory,
                   const ItemStack& carried, double cursorX, double cursorY,
                   const ChestState& chest, GLuint atlas, GLuint uiAtlas);
"""),
]

EDITS["src/InventoryUI.cpp"] = [
("""Rect hotbarSlotRect(const Layout& layout, int column) {""",
"""Rect chestSlotRect(const Layout& layout, int index) {
    return guiRect(layout, 7.0f + 18.0f * static_cast<float>(index % 9),
                   17.0f + 18.0f * static_cast<float>(index / 9), 18.0f, 18.0f);
}

Rect hotbarSlotRect(const Layout& layout, int column) {"""),
("""void InventoryUI::flush(const std::vector<float>& data, GLuint texture,""",
 DRAW_CHEST + """void InventoryUI::flush(const std::vector<float>& data, GLuint texture,"""),
]

EDITS["src/main.cpp"] = [
("""#include "Furnace.hpp"
""", """#include "Furnace.hpp"
#include "Chest.hpp"
"""),
("""bool furnaceOpen = false;
""", """bool furnaceOpen = false;
bool chestOpen = false;
"""),
("""    FurnaceManager furnaces;
    int furnaceX = 0;""",
"""    ChestManager chests;
    int chestX = 0;
    int chestY = 0;
    int chestZ = 0;
    {
        std::string chestLoadError;
        if (!loadChests(worldDirectory, chests, chestLoadError)) {
            std::cerr << "Could not load chests: " << chestLoadError << '\\n';
        }
    }
    FurnaceManager furnaces;
    int furnaceX = 0;"""),
("""        craftingOpen = false;
        furnaceOpen = false;
""", """        craftingOpen = false;
        furnaceOpen = false;
        chestOpen = false;
"""),
("""            if (furnaceOpen) {
                FurnaceState& furnace = furnaces.open(furnaceX, furnaceY, furnaceZ);""",
"""            if (chestOpen) {
                ChestState& chest = chests.open(chestX, chestY, chestZ);
                const int chestSlot = inventoryUI.chestSlotAt(
                    framebufferWidth, framebufferHeight, cursorX, cursorY);
                const int slot = inventoryUI.slotAt(
                    framebufferWidth, framebufferHeight, cursorX, cursorY, true, false);
                if (chestSlot >= 0) {
                    const std::size_t chestIndex = static_cast<std::size_t>(chestSlot);
                    if (shiftDown) chestQuickMoveOut(chest, chestIndex, inventory);
                    else chestClick(chest, chestIndex, leftClicked, carried);
                } else if (slot >= 0) {
                    const std::size_t index = static_cast<std::size_t>(slot);
                    if (shiftDown) {
                        chestQuickMoveIn(chest, inventory, index);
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
            } else if (furnaceOpen) {
                FurnaceState& furnace = furnaces.open(furnaceX, furnaceY, furnaceZ);"""),
("""                    && breakTargetedBlock(world, droppedItems, breakParticles, inventory,
                                          selectedToolSlot, target)) {
                    if (furnaceTarget) {
                        furnaces.release(target.block.x, target.block.y,
                                         target.block.z, inventory);
                    }""",
"""                    && (target.blockType != Block::Chest
                        || chests.canRelease(target.block.x, target.block.y,
                                             target.block.z, inventory))
                    && breakTargetedBlock(world, droppedItems, breakParticles, inventory,
                                          selectedToolSlot, target)) {
                    if (furnaceTarget) {
                        furnaces.release(target.block.x, target.block.y,
                                         target.block.z, inventory);
                    }
                    if (target.blockType == Block::Chest) {
                        chests.release(target.block.x, target.block.y,
                                       target.block.z, inventory);
                    }"""),
("""            } else if (target.blockType == Block::Furnace
                       || target.blockType == Block::LitFurnace) {""",
"""            } else if (target.blockType == Block::Chest) {
                chestX = target.block.x;
                chestY = target.block.y;
                chestZ = target.block.z;
                chests.open(chestX, chestY, chestZ);
                chestOpen = true;
                craftingOpen = true;
                craftingGridSize = 3;
                recipeBook.close();
                glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_NORMAL);
                firstMouse = true;
            } else if (target.blockType == Block::Furnace
                       || target.blockType == Block::LitFurnace) {"""),
("""            if (furnaceOpen) {
                const FurnaceState* shownFurnace""",
"""            if (chestOpen) {
                const ChestState* shownChest = chests.find(chestX, chestY, chestZ);
                const ChestState emptyChest{};
                inventoryUI.drawChest(width, height, inventory, carried, cursorX, cursorY,
                                      shownChest != nullptr ? *shownChest : emptyChest,
                                      textureAtlas, uiAtlas);
            } else if (furnaceOpen) {
                const FurnaceState* shownFurnace"""),
("""    {
        std::string furnaceSaveError;""",
"""    {
        std::string chestSaveError;
        if (!saveChests(worldDirectory, chests, chestSaveError)) {
            std::cerr << "Could not save chests: " << chestSaveError << '\\n';
        }
    }
    {
        std::string furnaceSaveError;"""),
]

EDITS["assets/textures/generate_atlas.py"] = [
("""    ("blocks/glass.png", "Glass"),
)""",
"""    ("blocks/glass.png", "Glass"),
    ("composite:chest_top", "Chest top"),
    ("composite:chest_side", "Chest side"),
    ("composite:chest_front", "Chest front"),
)"""),
("def build_atlas(", CHEST_ATLAS_FUNCTION),
("""               if resolve_tile_path(source_dir, relative_path) is None
               and relative_path not in PLACEHOLDER_TILES]""",
"""               if not relative_path.startswith("composite:")
               and resolve_tile_path(source_dir, relative_path) is None
               and relative_path not in PLACEHOLDER_TILES]"""),
("""            path = resolve_tile_path(source_dir, relative_path)
            if path is None:""",
"""            composite = relative_path.startswith("composite:")
            path = None if composite else resolve_tile_path(source_dir, relative_path)
            if composite:
                rgba = composite_rgba(source_dir, relative_path)
            elif path is None:"""),
]

NEW_FILES = {"src/Chest.hpp": CHEST_HPP, "src/Chest.cpp": CHEST_CPP}

texts = {}
for name, edits in EDITS.items():
    path = root / name
    if not path.is_file():
        sys.exit(f"ERROR: {path} not found (run from the project root)")
    text = path.read_text(encoding="utf-8")
    for old, new in edits:
        found = text.count(old)
        if found != 1:
            sys.exit(f"ERROR: in {name} an anchor matched {found} times (expected 1):\n"
                     f"{old[:160]}...\nNothing was changed. Did you run apply_furnace.py, "
                     "apply_furnace_fix2.py and apply_glass_charcoal.py first?")
        text = text.replace(old, new)
    texts[name] = text

for name, text in texts.items():
    path = root / name
    shutil.copy2(path, str(path) + ".before_chest")
    path.write_text(text, encoding="utf-8")
    print("patched", path)
for name, text in NEW_FILES.items():
    path = root / name
    if path.exists():
        shutil.copy2(path, str(path) + ".before_chest")
    path.write_text(text, encoding="utf-8")
    print("wrote  ", path)

if not skip_atlas:
    textures = root / "assets" / "textures"
    for atlas in ("atlas.png", "ui_atlas.png"):
        if (textures / atlas).is_file():
            shutil.copy2(textures / atlas, textures / (atlas + ".before_chest"))
    result = subprocess.run([sys.executable, "generate_atlas.py"], cwd=textures)
    print("atlases regenerated" if result.returncode == 0
          else "WARNING: generate_atlas.py failed; run it yourself from assets/textures")

print("Done. Add src/Chest.cpp to the game target in CMakeLists.txt (next to src/Furnace.cpp),")
print("then rebuild:  cmake -S . -B build && cmake --build build")
