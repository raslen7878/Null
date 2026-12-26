#include "Chest.hpp"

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
constexpr std::uint32_t LegacyFileVersion = 1;
constexpr std::uint32_t EnchantFileVersion = 2;
constexpr std::uint32_t PreviousFileVersion = 3;
constexpr std::uint32_t BlockIdFileVersion = 4;
constexpr std::uint32_t ItemFileVersion = 5;
constexpr std::uint32_t PreviousEnchantFileVersion = 6;   // REDSTONE_TRIDENT_RIPTIDE
constexpr std::uint32_t ByteItemFileVersion = 7; // CraftItem saved in one byte
constexpr std::uint32_t FileVersion = 8;
constexpr std::size_t HeaderSize = 8 + 4 + 4;
constexpr std::size_t LegacyItemBytes = 12;
constexpr std::size_t EnchantItemBytes = 14;
constexpr std::size_t PreviousItemBytes = 15;
constexpr std::size_t BlockIdItemBytes = 16;
constexpr std::size_t ItemBytes = BlockIdItemBytes + SavedEnchantmentSlots + 1; // two-byte CraftItem
constexpr std::size_t EntryPrefixBytes = 12;
constexpr std::size_t LegacyEntryBytes = EntryPrefixBytes + ChestSlotCount * LegacyItemBytes;
constexpr std::size_t EntryBytes = EntryPrefixBytes + ChestSlotCount * ItemBytes;
constexpr std::size_t CrafterEntryBytes = EntryBytes + 2;
constexpr std::size_t BlockIdEntryBytes = EntryPrefixBytes + ChestSlotCount * BlockIdItemBytes;
constexpr std::size_t PreviousEntryBytes = EntryPrefixBytes + ChestSlotCount * PreviousItemBytes;
constexpr std::size_t EnchantEntryBytes = EntryPrefixBytes + ChestSlotCount * EnchantItemBytes;
constexpr std::uint32_t MaximumChests = 100000;

// REDSTONE_TRIDENT_RIPTIDE: version 5 / 6 files have 7, 11 or 13 enchantment bytes per item; the size tells which.
constexpr std::size_t NoEnchantBytes = static_cast<std::size_t>(-1);
std::size_t legacyEnchantBytes(std::uint32_t version, std::size_t fileSize, std::uint32_t count) {
    if (fileSize < HeaderSize)
        return NoEnchantBytes;
    if (count == 0)
        return fileSize == HeaderSize ? SavedEnchantmentSlots : NoEnchantBytes;
    const std::size_t rest = fileSize - HeaderSize;
    const std::size_t extra = version == PreviousEnchantFileVersion ? 2 : 0;
    if (rest % count != 0 || rest / count < EntryPrefixBytes + extra)
        return NoEnchantBytes;
    const std::size_t items = rest / count - EntryPrefixBytes - extra;
    if (items % ChestSlotCount != 0)
        return NoEnchantBytes;
    const std::size_t perItem = items / ChestSlotCount;
    if (perItem < BlockIdItemBytes || perItem > BlockIdItemBytes + SavedEnchantmentSlots)
        return NoEnchantBytes;
    return perItem - BlockIdItemBytes;
}

void append32(std::vector<unsigned char>& data, std::uint32_t value) {
    for (unsigned shift = 0; shift < 32; shift += 8) {
        data.push_back(static_cast<unsigned char>((value >> shift) & 0xffU));
    }
}

bool read32(const std::vector<unsigned char>& data, std::size_t& offset, std::uint32_t& value) {
    if (offset > data.size() || data.size() - offset < 4)
        return false;
    value = 0;
    for (unsigned shift = 0; shift < 32; shift += 8) {
        value |= static_cast<std::uint32_t>(data[offset++]) << shift;
    }
    return true;
}

void append16(std::vector<unsigned char>& data, std::uint16_t value) {
    data.push_back(static_cast<unsigned char>(value & 0xffU));
    data.push_back(static_cast<unsigned char>((value >> 8U) & 0xffU));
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
    item = {};
    if (version >= BlockIdFileVersion) {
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
    if (!read32(data, offset, count) || count > 64U || offset >= data.size())
        return false;
    item.count = static_cast<int>(count);
    item.tool = static_cast<ToolType>(data[offset++]);
    std::uint32_t durability = 0;
    if (!read32(data, offset, durability) || durability > 100000U || offset + 2 > data.size()) {
        return false;
    }
    item.durability = static_cast<int>(durability);
    if (version >= FileVersion) {
        std::uint16_t id = 0;
        if (!read16(data, offset, id))
            return false;
        item.craftItem = static_cast<CraftItem>(id);
    } else {
        if (offset >= data.size())
            return false;
        item.craftItem = static_cast<CraftItem>(data[offset++]);
    }
    item.armor = static_cast<ArmorType>(data[offset++]);
    if (version >= EnchantFileVersion) {
        if (offset + 2 > data.size() || data[offset + 1] > 1U)
            return false;
        item.unbreakingLevel = data[offset++];
        item.mending = data[offset++] != 0;
    }
    if (version >= PreviousFileVersion) {
        if (offset >= data.size())
            return false;
        item.efficiencyLevel = data[offset++];
    }
    if (version >= ItemFileVersion) { // REDSTONE_TRIDENT_RIPTIDE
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

bool validChestStack(const ItemStack& item) {
    const bool canEnchant = item.isTool() || item.isArmor() ||
                            (item.isCraftItem() && item.craftItem == CraftItem::EnchantedBook) ||
                            (item.isCraftItem() && item.craftItem == CraftItem::FlintAndSteel) ||
                            (item.isCraftItem() && (item.craftItem == CraftItem::Trident || item.craftItem == CraftItem::Bow)) || /* REDSTONE_TRIDENT_RIPTIDE */
                            (item.isCraftItem() && item.craftItem == CraftItem::FilledMap); // MAPS
    const bool hasExtraEnchantment =
        std::any_of(item.extraEnchantments.begin(), item.extraEnchantments.end(),
                    [](std::uint8_t level) { return level != 0; });
    if (!validEnchantmentLevels(item.extraEnchantments) || item.unbreakingLevel > 3 ||
        item.efficiencyLevel > 5 || (!canEnchant && (item.unbreakingLevel != 0 || item.mending)) ||
        (!item.isTool() && !(item.isCraftItem() && item.craftItem == CraftItem::EnchantedBook) &&
         item.efficiencyLevel != 0) ||
        (!canEnchant && hasExtraEnchantment)) {
        return false;
    }
    if (item.empty())
        return item.count == 0 && item.durability == 0;
    if (item.isArmor()) {
        return isValidArmorType(item.armor) && item.type == Block::Air &&
               item.tool == ToolType::None && item.craftItem == CraftItem::None &&
               item.count == 1 &&
               (item.durability == 0 ||
                (item.durability > 0 && item.durability <= armorMaximumDurability(item.armor)));
    }
    if (item.isTool()) {
        const ToolDefinition* definition = toolDefinition(item.tool);
        return definition != nullptr && item.type == Block::Air &&
               item.craftItem == CraftItem::None && item.count == 1 && item.durability > 0 &&
               item.durability <= definition->maximumDurability;
    }
    if (item.count <= 0 ||
        item.count > (item.isCraftItem() ? craftItemStackLimit(item.craftItem)
                                         : Inventory::MaximumStackSize) ||
        (item.durability != 0 &&
         !(item.isCraftItem() && (item.craftItem == CraftItem::FlintAndSteel ||
                                  item.craftItem == CraftItem::FilledMap)))) { // MAPS
        return false;
    }
    if (item.isCraftItem()) {
        const bool durableFlintAndSteel = item.craftItem == CraftItem::FlintAndSteel &&
                                          item.count == 1 && item.durability >= 0 &&
                                          item.durability <= 64;
        return item.type == Block::Air && isValidCraftItem(item.craftItem) &&
               (item.craftItem == CraftItem::FlintAndSteel
                    ? durableFlintAndSteel
                    : (item.craftItem == CraftItem::FilledMap // MAPS
                           ? item.durability > 0
                           : item.durability == 0));
    }
    return Inventory::isValidBlock(item.type);
}

// Moves `stack` into the inventory (armor goes through addArmor); true when all fit.
bool giveToInventory(Inventory& inventory, ItemStack& stack) {
    if (stack.empty())
        return true;
    if (stack.isArmor()) {
        if (!inventory.addArmor(stack))
            return false;
        stack = {};
        return true;
    }
    return insertStack(inventory, stack);
}

bool stackable(const ItemStack& stack) {
    return !stack.isTool() && !stack.isArmor() &&
           (!stack.isCraftItem() || craftItemStackLimit(stack.craftItem) > 1);
}

} // namespace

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
    if (it == chests.end())
        return true;
    Inventory candidate = inventory;
    for (const ItemStack& stack : it->second.slots) {
        ItemStack moving = stack;
        if (!giveToInventory(candidate, moving))
            return false;
    }
    return true;
}

void ChestManager::release(int x, int y, int z, Inventory& inventory) {
    const auto it = chests.find(ChestKey{x, y, z});
    if (it == chests.end())
        return;
    for (const ItemStack& stack : it->second.slots) {
        ItemStack moving = stack;
        giveToInventory(inventory, moving);
    }
    chests.erase(it);
}

bool chestClick(ChestState& chest, std::size_t slot, bool leftClick, ItemStack& carried) {
    if (slot >= ChestSlotCount)
        return false;
    return leftClick ? placeCarried(chest.slots[slot], carried)
                     : splitCarried(chest.slots[slot], carried);
}

bool chestQuickMoveOut(ChestState& chest, std::size_t slot, Inventory& inventory) {
    if (slot >= ChestSlotCount || chest.slots[slot].empty())
        return false;
    ItemStack moving = chest.slots[slot];
    const int before = moving.count;
    giveToInventory(inventory, moving);
    const bool changed = moving.empty() || moving.count != before;
    chest.slots[slot] = moving;
    return changed;
}

// HOPPER_UI: shared by the chest (27 slots) and the hopper (the first 5).
static bool quickMoveIntoSlots(ChestState& chest, Inventory& inventory, std::size_t slotIndex,
                               std::size_t usableSlots) {
    if (slotIndex >= Inventory::SlotCount)
        return false;
    ItemStack stack = inventory.slot(slotIndex);
    if (stack.empty())
        return false;
    const int original = stack.count;

    if (stackable(stack)) {
        for (std::size_t slotNumber = 0; slotNumber < usableSlots; ++slotNumber) {
            ItemStack& target = chest.slots[slotNumber];
            if (stack.empty())
                break;
            if (target.empty() || !stacksMerge(target, stack))
                continue;
            const int moved = std::min(stack.count, Inventory::MaximumStackSize - target.count);
            if (moved <= 0)
                continue;
            target.count += moved;
            stack.count -= moved;
            if (stack.count <= 0)
                stack = {};
        }
    }
    for (std::size_t slotNumber = 0; slotNumber < usableSlots; ++slotNumber) {
        ItemStack& target = chest.slots[slotNumber];
        if (stack.empty())
            break;
        if (!target.empty())
            continue;
        target = stack;
        stack = {};
    }

    if (!stack.empty() && stack.count == original)
        return false; // chest is full
    return inventory.setSlot(slotIndex, stack);
}

bool chestQuickMoveIn(ChestState& chest, Inventory& inventory, std::size_t slotIndex) {
    return quickMoveIntoSlots(chest, inventory, slotIndex, ChestSlotCount);
}

bool hopperQuickMoveIn(ChestState& chest, Inventory& inventory, std::size_t slotIndex) {
    return quickMoveIntoSlots(chest, inventory, slotIndex, HopperSlotCount);
}

// HOPPER_TRANSFER
static int hopperStackLimit(const ItemStack& item) {
    if (item.isTool() || item.isArmor())
        return 1;
    if (item.isCraftItem())
        return craftItemStackLimit(item.craftItem);
    return Inventory::MaximumStackSize;
}

bool chestInsertOne(ChestState& chest, std::size_t usableSlots, const ItemStack& one) {
    if (one.empty())
        return false;
    const std::size_t slotLimit = std::min(usableSlots, ChestSlotCount);
    const int limit = hopperStackLimit(one);
    if (limit > 1) {
        for (std::size_t index = 0; index < slotLimit; ++index) {
            ItemStack& target = chest.slots[index];
            if (target.empty() || !stacksMerge(target, one) || target.count >= limit)
                continue;
            target.count += 1;
            return true;
        }
    }
    for (std::size_t index = 0; index < slotLimit; ++index) {
        if (!chest.slots[index].empty())
            continue;
        chest.slots[index] = one;
        chest.slots[index].count = 1;
        return true;
    }
    return false;
}

bool chestMoveOne(ChestState& source, std::size_t sourceSlots, ChestState& target,
                  std::size_t targetSlots) {
    const std::size_t slotLimit = std::min(sourceSlots, ChestSlotCount);
    for (std::size_t index = 0; index < slotLimit; ++index) {
        ItemStack& slot = source.slots[index];
        if (slot.empty())
            continue;
        ItemStack one = slot;
        one.count = 1;
        if (!chestInsertOne(target, targetSlots, one))
            continue;
        if (--slot.count <= 0)
            slot = {};
        return true;
    }
    return false;
}

// REDSTONE_DISPENSER_UI
bool dispenserQuickMoveIn(ChestState& chest, Inventory& inventory, std::size_t slotIndex) {
    return quickMoveIntoSlots(chest, inventory, slotIndex, DispenserSlotCount);
}

bool crafterQuickMoveIn(ChestState& chest, Inventory& inventory, std::size_t slotIndex) {
    if (slotIndex >= Inventory::SlotCount)
        return false;
    ItemStack stack = inventory.slot(slotIndex);
    if (stack.empty())
        return false;
    const int original = stack.count;
    const auto enabled = [&chest](std::size_t i) {
        return (chest.crafterDisabledSlots & (std::uint16_t{1} << i)) == 0;
    };
    if (stackable(stack)) {
        for (std::size_t i = 0; i < DispenserSlotCount && !stack.empty(); ++i) {
            ItemStack& target = chest.slots[i];
            if (!enabled(i) || target.empty() || !stacksMerge(target, stack))
                continue;
            const int moved = std::min(stack.count, Inventory::MaximumStackSize - target.count);
            if (moved <= 0)
                continue;
            target.count += moved;
            stack.count -= moved;
            if (stack.count <= 0)
                stack = {};
        }
    }
    for (std::size_t i = 0; i < DispenserSlotCount && !stack.empty(); ++i) {
        if (!enabled(i) || !chest.slots[i].empty())
            continue;
        chest.slots[i] = stack;
        stack = {};
    }
    if (!stack.empty() && stack.count == original)
        return false;
    return inventory.setSlot(slotIndex, stack);
}

bool saveChests(const std::filesystem::path& worldDirectory, const ChestManager& chests,
                std::string& error) {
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
        append16(bytes, entry.second.crafterDisabledSlots & 0x01ffU);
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

bool loadChests(const std::filesystem::path& worldDirectory, ChestManager& chests,
                std::string& error) {
    chests.clear();
    const auto path = worldDirectory / "chests.dat";
    std::error_code ec;
    if (!std::filesystem::exists(path, ec))
        return !ec;

    std::ifstream input(path, std::ios::binary);
    if (!input) {
        error = "Could not open chest file";
        return false;
    }
    const std::vector<unsigned char> bytes((std::istreambuf_iterator<char>(input)),
                                           std::istreambuf_iterator<char>());
    if (bytes.size() < HeaderSize || !std::equal(Magic.begin(), Magic.end(), bytes.begin())) {
        error = "Invalid chest file header";
        return false;
    }

    std::size_t offset = Magic.size();
    std::uint32_t version = 0;
    std::uint32_t count = 0;
    if (!read32(bytes, offset, version) || !read32(bytes, offset, count) ||
        (version != LegacyFileVersion && version != EnchantFileVersion &&
         version != PreviousFileVersion && version != BlockIdFileVersion &&
         version != ItemFileVersion && version != PreviousEnchantFileVersion &&
         version != ByteItemFileVersion && version != FileVersion) ||
        count > MaximumChests ||
        (version == ItemFileVersion || version == PreviousEnchantFileVersion
             ? legacyEnchantBytes(version, bytes.size(), count) == NoEnchantBytes
             : bytes.size() != HeaderSize + static_cast<std::size_t>(count) *
                                   (version == LegacyFileVersion     ? LegacyEntryBytes
                                    : version == EnchantFileVersion  ? EnchantEntryBytes
                                    : version == PreviousFileVersion ? PreviousEntryBytes
                                    : version == BlockIdFileVersion  ? BlockIdEntryBytes
                                                                     : version == ByteItemFileVersion ? CrafterEntryBytes - ChestSlotCount
                                                                     : CrafterEntryBytes))) {
        error = "Unsupported or damaged chest file";
        return false;
    }

    const std::size_t savedEnchantBytes = // REDSTONE_TRIDENT_RIPTIDE
        (version == ItemFileVersion || version == PreviousEnchantFileVersion)
            ? legacyEnchantBytes(version, bytes.size(), count)
            : SavedEnchantmentSlots;
    ChestManager loaded;
    for (std::uint32_t i = 0; i < count; ++i) {
        std::uint32_t rawX = 0;
        std::uint32_t rawY = 0;
        std::uint32_t rawZ = 0;
        if (!read32(bytes, offset, rawX) || !read32(bytes, offset, rawY) ||
            !read32(bytes, offset, rawZ)) {
            error = "Invalid chest data";
            return false;
        }
        ChestState state;
        for (ItemStack& stack : state.slots) {
            if (!readItem(bytes, offset, version, savedEnchantBytes, stack) || !validChestStack(stack)) {
                error = "Invalid chest data";
                return false;
            }
        }
        if (version >= PreviousEnchantFileVersion) { // REDSTONE_TRIDENT_RIPTIDE
            if (!read16(bytes, offset, state.crafterDisabledSlots) ||
                (state.crafterDisabledSlots & ~std::uint16_t{0x01ffU}) != 0) {
                error = "Invalid crafter slot data";
                return false;
            }
        }
        loaded.restore(static_cast<int>(rawX), static_cast<int>(rawY), static_cast<int>(rawZ),
                       state);
    }
    chests = std::move(loaded);
    return true;
}
