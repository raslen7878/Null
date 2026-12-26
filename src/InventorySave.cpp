
#include "InventorySave.hpp"

#include <algorithm>
#include <array>
#include <cstdint>
#include <fstream>
#include <iterator>
#include <limits>
#include <system_error>
#include <vector>

namespace {

constexpr std::array<unsigned char, 8> Magic{{'M', 'V', 'I', 'N', 'V', '0', '0', '1'}};

constexpr std::uint32_t LegacyVersion = 1;
constexpr std::uint32_t ToolVersion = 2;
constexpr std::uint32_t CraftItemVersion = 3;
constexpr std::uint32_t ArmorVersion = 4;
constexpr std::uint32_t LegacyEnchantVersion = 5;
constexpr std::uint32_t EnchantVersion = 6;
constexpr std::uint32_t PreviousCurrentVersion = 7;
constexpr std::uint32_t BlockIdVersion = 8;
constexpr std::uint32_t PreviousEnchantVersion = 9;   // REDSTONE_TRIDENT_RIPTIDE: 7 / 11 / 13 enchantment bytes per item
constexpr std::uint32_t ByteItemVersion = 10; // CraftItem saved in one byte
constexpr std::uint32_t CurrentVersion = 11;    // CraftItem saved in two bytes   // REDSTONE_TRIDENT_RIPTIDE: SavedEnchantmentSlots bytes

constexpr std::size_t HeaderSize = 8 + 4 + 4;
constexpr std::size_t LegacyItemSize = 5;
constexpr std::size_t ToolItemSize = 10;
constexpr std::size_t CraftItemSize = 11;
constexpr std::size_t LegacyCurrentItemSize = 12;
constexpr std::size_t EnchantItemSize = 14;
constexpr std::size_t PreviousCurrentItemSize = 15;
constexpr std::size_t BlockIdItemSize = 16;
constexpr std::size_t CurrentItemSize = BlockIdItemSize + SavedEnchantmentSlots + 1; // two-byte CraftItem

constexpr std::size_t LegacySize =
    HeaderSize + Inventory::SlotCount * LegacyItemSize + LegacyItemSize;

constexpr std::size_t ToolSize = HeaderSize + Inventory::SlotCount * ToolItemSize + ToolItemSize;

constexpr std::size_t V3Size = HeaderSize + Inventory::SlotCount * CraftItemSize + CraftItemSize;

constexpr std::size_t LegacyCurrentSize =
    HeaderSize + Inventory::SlotCount * LegacyCurrentItemSize + LegacyCurrentItemSize +
    ArmorSlotCount * LegacyCurrentItemSize;

constexpr std::size_t CurrentSize = HeaderSize + Inventory::SlotCount * CurrentItemSize +
                                    CurrentItemSize + ArmorSlotCount * CurrentItemSize;
constexpr std::size_t BlockIdSize = HeaderSize + Inventory::SlotCount * BlockIdItemSize +
                                    BlockIdItemSize + ArmorSlotCount * BlockIdItemSize;
constexpr std::size_t PreviousCurrentSize =
    HeaderSize + Inventory::SlotCount * PreviousCurrentItemSize + PreviousCurrentItemSize +
    ArmorSlotCount * PreviousCurrentItemSize;
constexpr std::size_t EnchantSize = HeaderSize + Inventory::SlotCount * EnchantItemSize +
                                    EnchantItemSize + ArmorSlotCount * EnchantItemSize;

// REDSTONE_TRIDENT_RIPTIDE: a version 9 file has 7, 11 or 13 enchantment bytes per item; the file size tells which.
constexpr std::size_t NoEnchantBytes = static_cast<std::size_t>(-1);
std::size_t previousEnchantBytes(std::size_t fileSize) {
    constexpr std::size_t itemsInFile = Inventory::SlotCount + 1 + ArmorSlotCount;
    if (fileSize < HeaderSize || (fileSize - HeaderSize) % itemsInFile != 0)
        return NoEnchantBytes;
    const std::size_t perItem = (fileSize - HeaderSize) / itemsInFile;
    if (perItem < BlockIdItemSize || perItem > BlockIdItemSize + SavedEnchantmentSlots)
        return NoEnchantBytes;
    return perItem - BlockIdItemSize;
}

void append32(std::vector<unsigned char>& data, std::uint32_t value) {
    for (unsigned shift = 0; shift < 32; shift += 8) {
        data.push_back(static_cast<unsigned char>((value >> shift) & 0xffU));
    }
}

void append16(std::vector<unsigned char>& data, std::uint16_t value) {
    data.push_back(static_cast<unsigned char>(value & 0xffU));
    data.push_back(static_cast<unsigned char>((value >> 8U) & 0xffU));
}

bool read32(const std::vector<unsigned char>& data, std::size_t& offset, std::uint32_t& value) {
    if (offset > data.size() || data.size() - offset < 4) {
        return false;
    }

    value = 0;

    for (unsigned shift = 0; shift < 32; shift += 8) {
        value |= static_cast<std::uint32_t>(data[offset++]) << shift;
    }

    return true;
}

bool read16(const std::vector<unsigned char>& data, std::size_t& offset, std::uint16_t& value) {
    if (offset > data.size() || data.size() - offset < 2)
        return false;
    value = static_cast<std::uint16_t>(data[offset]) |
            static_cast<std::uint16_t>(static_cast<std::uint16_t>(data[offset + 1]) << 8U);
    offset += 2;
    return true;
}

void appendItem(std::vector<unsigned char>& data, const ItemStack& item) {
    append16(data, static_cast<std::uint16_t>(item.type));
    append32(data, static_cast<std::uint32_t>(item.count));
    data.push_back(static_cast<unsigned char>(item.tool));
    append32(data, static_cast<std::uint32_t>(item.durability));
    append16(data, static_cast<std::uint16_t>(item.craftItem));
    data.push_back(static_cast<unsigned char>(item.armor));
    data.push_back(item.unbreakingLevel);
    data.push_back(item.mending ? 1U : 0U);
    data.push_back(item.efficiencyLevel);
    data.insert(data.end(), item.extraEnchantments.begin(), item.extraEnchantments.end());
    data.insert(data.end(), SavedEnchantmentSlots - item.extraEnchantments.size(), 0); /* REDSTONE_TRIDENT_RIPTIDE */
}

bool readItem(const std::vector<unsigned char>& data, std::size_t& offset, std::uint32_t version,
              std::size_t enchantBytes, ItemStack& item) { // REDSTONE_TRIDENT_RIPTIDE
    // Initialize every field, including fields absent in older versions.
    item = {};

    if (version >= BlockIdVersion) {
        std::uint16_t block = 0;
        if (!read16(data, offset, block))
            return false;
        item.type = static_cast<Block>(block);
    } else {
        if (offset >= data.size())
            return false;
        item.type = static_cast<Block>(data[offset++]);
    }

    std::uint32_t count = 0;

    if (!read32(data, offset, count) ||
        count > static_cast<std::uint32_t>(Inventory::MaximumStackSize)) {
        return false;
    }

    item.count = static_cast<int>(count);

    if (version == LegacyVersion) {
        return true;
    }

    if (offset >= data.size()) {
        return false;
    }

    item.tool = static_cast<ToolType>(data[offset++]);

    std::uint32_t durability = 0;

    if (!read32(data, offset, durability) ||
        durability > static_cast<std::uint32_t>(std::numeric_limits<int>::max())) {
        return false;
    }

    item.durability = static_cast<int>(durability);

    if (version >= CraftItemVersion) {
        if (offset >= data.size()) {
            return false;
        }

        if (version >= CurrentVersion) {
            std::uint16_t id = 0;
            if (!read16(data, offset, id))
                return false;
            item.craftItem = static_cast<CraftItem>(id);
        } else {
            if (offset >= data.size())
                return false;
            item.craftItem = static_cast<CraftItem>(data[offset++]);
        }
    }

    if (version >= ArmorVersion) {
        if (offset >= data.size()) {
            return false;
        }

        item.armor = static_cast<ArmorType>(data[offset++]);
    }
    if (version >= EnchantVersion) {
        if (offset + 2 > data.size() || data[offset + 1] > 1U)
            return false;
        item.unbreakingLevel = data[offset++];
        item.mending = data[offset++] != 0;
    }
    if (version >= PreviousCurrentVersion) {
        if (offset >= data.size())
            return false;
        item.efficiencyLevel = data[offset++];
    }
    if (version >= PreviousEnchantVersion) { // REDSTONE_TRIDENT_RIPTIDE
        if (offset + enchantBytes > data.size())
            return false;
        for (std::size_t slot = 0; slot < enchantBytes; ++slot) {
            const std::uint8_t level = data[offset++];
            if (slot < item.extraEnchantments.size())
                item.extraEnchantments[slot] = level;
        }
    }

    return true;
}

bool validItemStack(const ItemStack& item) {
    const bool canEnchant = item.isTool() || item.isArmor() ||
                            (item.isCraftItem() && item.craftItem == CraftItem::EnchantedBook) ||
                            (item.isCraftItem() && item.craftItem == CraftItem::FlintAndSteel) ||
                            (item.isCraftItem() && (item.craftItem == CraftItem::Trident || item.craftItem == CraftItem::Bow)) || /* REDSTONE_TRIDENT_RIPTIDE */
                            (item.isCraftItem() && item.craftItem == CraftItem::FilledMap); // MAPS
    const bool hasExtraEnchantments =
        std::any_of(item.extraEnchantments.begin(), item.extraEnchantments.end(),
                    [](std::uint8_t level) { return level != 0; });
    if (!validEnchantmentLevels(item.extraEnchantments) || item.unbreakingLevel > 3 ||
        item.efficiencyLevel > 5 || (!canEnchant && (item.unbreakingLevel != 0 || item.mending)) ||
        (!item.isTool() && !(item.isCraftItem() && item.craftItem == CraftItem::EnchantedBook) &&
         item.efficiencyLevel != 0) ||
        (!canEnchant && hasExtraEnchantments)) {
        return false;
    }
    if (item.isArmor()) {
        return isValidArmorType(item.armor) && item.type == Block::Air &&
               item.tool == ToolType::None && item.craftItem == CraftItem::None &&
               item.count == 1 &&
               (item.durability == 0 ||
                (item.durability > 0 && item.durability <= armorMaximumDurability(item.armor)));
    }

    if (item.armor != ArmorType::None) {
        return false;
    }

    if (item.isCraftItem()) {
        const bool durableFlintAndSteel = item.craftItem == CraftItem::FlintAndSteel &&
                                          item.count == 1 && item.durability >= 0 &&
                                          item.durability <= 64;
        return item.tool == ToolType::None && item.type == Block::Air &&
               (item.craftItem == CraftItem::FlintAndSteel
                    ? durableFlintAndSteel
                    : (item.craftItem == CraftItem::FilledMap // MAPS
                           ? item.durability > 0
                           : item.craftItem == CraftItem::Bow // BOW_SAVE: same rule as Inventory
                                 ? item.durability == 0 || (item.count == 1 && item.durability > 0 &&
                                                            item.durability <= 384)
                                 : item.durability == 0)) &&
               item.count > 0 && item.count <= craftItemStackLimit(item.craftItem) &&
               isValidCraftItem(item.craftItem);
    }

    if (item.isTool()) {
        const ToolDefinition* definition = toolDefinition(item.tool);

        return definition != nullptr && item.type == Block::Air &&
               item.craftItem == CraftItem::None && item.count == 1 && item.durability > 0 &&
               item.durability <= definition->maximumDurability;
    }

    if (item.type == Block::Air) {
        return item.count == 0 && item.tool == ToolType::None && item.durability == 0 &&
               item.craftItem == CraftItem::None;
    }

    return Inventory::isValidBlock(item.type) && item.count > 0 &&
           item.count <= Inventory::MaximumStackSize && item.durability == 0 &&
           item.tool == ToolType::None && item.craftItem == CraftItem::None;
}

bool validEquippedArmor(const ItemStack& item, ArmorSlot slot) {
    if (!validItemStack(item)) {
        return false;
    }

    if (item.empty()) {
        return true;
    }

    return item.isArmor() && armorSlotFor(item.armor) == slot;
}

bool validFileSizeForVersion(std::uint32_t version, std::size_t size) {
    switch (version) {
    case LegacyVersion:
        return size == LegacySize;
    case ToolVersion:
        return size == ToolSize;
    case CraftItemVersion:
        return size == V3Size;
    case ArmorVersion:
    case LegacyEnchantVersion:
        return size == LegacyCurrentSize;
    case EnchantVersion:
        return size == EnchantSize;
    case PreviousCurrentVersion:
        return size == PreviousCurrentSize;
    case BlockIdVersion:
        return size == BlockIdSize;
    case PreviousEnchantVersion:   // REDSTONE_TRIDENT_RIPTIDE
        return previousEnchantBytes(size) != NoEnchantBytes;
    case ByteItemVersion: // one byte less in each of the slots, the cursor and the armour
        return size == CurrentSize - (Inventory::SlotCount + 1 + ArmorSlotCount);
    case CurrentVersion:
        return size == CurrentSize;
    default:
        return false;
    }
}

} // namespace

bool saveInventory(const std::filesystem::path& worldDirectory, const Inventory& inventory,
                   const ItemStack& carried, std::string& error) {
    if (!validItemStack(carried)) {
        error = "Invalid carried item stack";
        return false;
    }

    std::vector<unsigned char> bytes(Magic.begin(), Magic.end());

    append32(bytes, CurrentVersion);
    append32(bytes, static_cast<std::uint32_t>(inventory.selectedHotbar()));

    for (const ItemStack& stack : inventory.slotsView()) {
        if (!validItemStack(stack)) {
            error = "Invalid inventory slot";
            return false;
        }

        appendItem(bytes, stack);
    }

    appendItem(bytes, carried);

    // Persist the four equipped armor slots in v4.
    const auto& armor = inventory.equippedArmorView();

    for (std::size_t i = 0; i < ArmorSlotCount; ++i) {
        const auto slot = static_cast<ArmorSlot>(i);

        if (!validEquippedArmor(armor[i], slot)) {
            error = "Invalid equipped armor slot";
            return false;
        }

        appendItem(bytes, armor[i]);
    }

    std::error_code ec;
    std::filesystem::create_directories(worldDirectory, ec);

    if (ec) {
        error = "Could not create inventory save directory: " + ec.message();
        return false;
    }

    const auto path = worldDirectory / "player_inventory.dat";
    const auto temporary = std::filesystem::path(path.string() + ".tmp");

    {
        std::ofstream output(temporary, std::ios::binary | std::ios::trunc);

        if (!output) {
            error = "Could not open temporary inventory file";
            return false;
        }

        output.write(reinterpret_cast<const char*>(bytes.data()),
                     static_cast<std::streamsize>(bytes.size()));

        output.flush();

        if (!output) {
            error = "Could not write complete inventory file";
            output.close();
            std::filesystem::remove(temporary, ec);
            return false;
        }

        output.close();

        if (!output) {
            error = "Could not close inventory file";
            std::filesystem::remove(temporary, ec);
            return false;
        }
    }

    std::filesystem::rename(temporary, path, ec);

    if (ec) {
        error = "Could not replace inventory file: " + ec.message();

        std::error_code ignored;
        std::filesystem::remove(temporary, ignored);
        return false;
    }

    return true;
}

bool loadInventory(const std::filesystem::path& worldDirectory, Inventory& inventory,
                   ItemStack& carried, std::string& error) {
    const auto path = worldDirectory / "player_inventory.dat";

    std::error_code ec;

    if (!std::filesystem::exists(path, ec)) {
        if (ec) {
            error = "Could not inspect inventory file: " + ec.message();
            return false;
        }

        inventory = Inventory{};
        carried = {};
        return true;
    }

    const std::uintmax_t fileSize = std::filesystem::file_size(path, ec);

    if (ec) {
        error = "Could not inspect inventory file: " + ec.message();
        return false;
    }

    if (fileSize > static_cast<std::uintmax_t>(std::numeric_limits<std::size_t>::max())) {
        error = "Invalid inventory file size";
        return false;
    }

    const auto size = static_cast<std::size_t>(fileSize);

    // Coarse bound only: validFileSizeForVersion checks the exact size after reading the version.
    if (size < LegacySize || size > CurrentSize) {
        error = "Invalid inventory file size";
        return false;
    }

    std::ifstream input(path, std::ios::binary);

    if (!input) {
        error = "Could not open inventory file";
        return false;
    }

    std::vector<unsigned char> bytes((std::istreambuf_iterator<char>(input)),
                                     std::istreambuf_iterator<char>());

    if (bytes.size() != size || bytes.size() < Magic.size() ||
        !std::equal(Magic.begin(), Magic.end(), bytes.begin())) {
        error = "Invalid inventory file header or size";
        return false;
    }

    std::size_t offset = Magic.size();
    std::uint32_t version = 0;
    std::uint32_t selected = 0;

    if (!read32(bytes, offset, version) || !read32(bytes, offset, selected) ||
        !validFileSizeForVersion(version, bytes.size()) || selected >= Inventory::HotbarSlotCount) {
        error = "Unsupported inventory version or hotbar selection";
        return false;
    }

    const std::size_t savedEnchantBytes = // REDSTONE_TRIDENT_RIPTIDE
        version == PreviousEnchantVersion ? previousEnchantBytes(bytes.size()) : SavedEnchantmentSlots;
    Inventory loaded;

    for (std::size_t i = 0; i < Inventory::SlotCount; ++i) {
        ItemStack item;

        if (!readItem(bytes, offset, version, savedEnchantBytes, item) || !loaded.setSlot(i, item)) {
            error = "Invalid inventory slot data";
            return false;
        }
    }

    ItemStack loadedCarried;

    if (!readItem(bytes, offset, version, savedEnchantBytes, loadedCarried) || !validItemStack(loadedCarried)) {
        error = "Invalid carried stack data";
        return false;
    }
    if (loadedCarried.isArmor() && loadedCarried.durability == 0) {
        loadedCarried.durability = armorMaximumDurability(loadedCarried.armor);
    }
    if (loadedCarried.isCraftItem() && loadedCarried.craftItem == CraftItem::FlintAndSteel &&
        loadedCarried.durability == 0) {
        loadedCarried.durability = 64;
    }

    // Armor data exists only in version 4.
    // Older save files start with all armor slots empty.
    if (version >= ArmorVersion) {
        for (std::size_t i = 0; i < ArmorSlotCount; ++i) {
            ItemStack item;
            const auto slot = static_cast<ArmorSlot>(i);

            if (!readItem(bytes, offset, version, savedEnchantBytes, item) || !validEquippedArmor(item, slot) ||
                !loaded.setEquippedArmor(slot, item)) {
                error = "Invalid equipped armor data";
                return false;
            }
        }
    }

    if (offset != bytes.size()) {
        error = "Unexpected trailing inventory data";
        return false;
    }

    if (version == LegacyVersion) {
        loaded.addTool(ToolType::WoodenPickaxe);
        loaded.addTool(ToolType::WoodenAxe);
    }

    loaded.selectHotbar(selected);

    inventory = loaded;
    carried = loadedCarried;

    return true;
}
