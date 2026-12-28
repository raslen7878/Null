#include "Furnace.hpp"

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
constexpr std::uint32_t LegacyFileVersion = 1;
constexpr std::uint32_t ByteItemFileVersion = 2; // CraftItem saved in one byte
constexpr std::uint32_t FileVersion = 3;
constexpr std::size_t HeaderSize = 8 + 4 + 4;
constexpr std::size_t LegacyItemBytes = 12;
constexpr std::size_t ByteItemBytes = 13;
constexpr std::size_t ItemBytes = 14;
constexpr std::size_t LegacyEntryBytes = 12 + 3 * LegacyItemBytes + 3 * 4;
constexpr std::size_t ByteEntryBytes = 12 + 3 * ByteItemBytes + 3 * 4;
constexpr std::size_t EntryBytes = 12 + 3 * ItemBytes + 3 * 4;
constexpr std::uint32_t MaximumFurnaces = 100000;
constexpr float MaximumSeconds = 1.0e6f;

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

void appendFloat(std::vector<unsigned char>& data, float value) {
    std::uint32_t bits = 0;
    std::memcpy(&bits, &value, sizeof(bits));
    append32(data, bits);
}

bool readFloat(const std::vector<unsigned char>& data, std::size_t& offset, float& value) {
    std::uint32_t bits = 0;
    if (!read32(data, offset, bits))
        return false;
    std::memcpy(&value, &bits, sizeof(value));
    return std::isfinite(value) && value >= 0.0f && value <= MaximumSeconds;
}

void appendItem(std::vector<unsigned char>& data, const ItemStack& item) {
    append16(data, static_cast<std::uint16_t>(item.type));
    append32(data, static_cast<std::uint32_t>(item.count));
    data.push_back(static_cast<unsigned char>(item.tool));
    append32(data, static_cast<std::uint32_t>(item.durability));
    append16(data, static_cast<std::uint16_t>(item.craftItem));
    data.push_back(static_cast<unsigned char>(item.armor));
}

bool readItem(const std::vector<unsigned char>& data, std::size_t& offset, std::uint32_t version,
              ItemStack& item) {
    item = {};
    if (version >= ByteItemFileVersion) {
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
    if (!read32(data, offset, durability) || durability != 0U || offset + 2 > data.size()) {
        return false;
    }
    item.durability = 0;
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
    return true;
}

// A furnace slot only ever holds plain blocks or craft items.
bool validFurnaceStack(const ItemStack& item) {
    if (item.empty())
        return item.count == 0 && item.durability == 0;
    if (item.isTool() || item.isArmor() || item.durability != 0)
        return false;
    if (item.count <= 0 || item.count > (item.isCraftItem() ? craftItemStackLimit(item.craftItem)
                                                            : Inventory::MaximumStackSize))
        return false;
    if (item.isCraftItem()) {
        return item.type == Block::Air && isValidCraftItem(item.craftItem);
    }
    return Inventory::isValidBlock(item.type);
}

bool outputHasRoom(const ItemStack& output, const ItemStack& result) {
    return output.empty() ||
           (stacksMerge(output, result) && output.count < Inventory::MaximumStackSize);
}

void stepFurnace(FurnaceState& furnace, Block furnaceBlock, float deltaTime) {
    ItemStack result{};
    const bool canCook = furnaceCanSmelt(furnace.input, furnaceBlock) &&
                         furnaceSmeltResult(furnace.input, result) &&
                         outputHasRoom(furnace.output, result);

    if (furnace.burnRemaining > 0.0f) {
        furnace.burnRemaining = std::max(0.0f, furnace.burnRemaining - deltaTime);
    }

    // Light a new fuel item only when there is something to cook.
    if (furnace.burnRemaining <= 0.0f && canCook) {
        const float seconds = furnaceFuelSeconds(furnace.fuel);
        if (seconds > 0.0f) {
            furnace.burnRemaining = seconds;
            furnace.burnTotal = seconds;
            if (--furnace.fuel.count <= 0)
                furnace.fuel = {};
        }
    }

    if (furnace.burnRemaining > 0.0f && canCook) {
        furnace.cookProgress += deltaTime;
        if (furnace.cookProgress >= furnaceSmeltingSeconds(furnaceBlock)) {
            furnace.cookProgress = 0.0f;
            if (--furnace.input.count <= 0)
                furnace.input = {};
            if (furnace.output.empty())
                furnace.output = result;
            else
                ++furnace.output.count;
        }
    } else if (furnace.cookProgress > 0.0f) {
        furnace.cookProgress = std::max(0.0f, furnace.cookProgress - 2.0f * deltaTime);
    }

    if (furnace.burnRemaining <= 0.0f)
        furnace.burnTotal = 0.0f;
}

} // namespace

bool furnaceNautilusMode = false;

float furnaceFuelSeconds(const ItemStack& stack) {
    if (furnaceNautilusMode)
        return 0.0f; // the armor slot accepts nothing yet
    if (stack.empty() || stack.isTool() || stack.isArmor())
        return 0.0f;
    if (stack.isCraftItem()) {
        if (stack.craftItem == CraftItem::Coal || stack.craftItem == CraftItem::Charcoal)
            return 80.0f;
        if (isPlanksItem(stack.craftItem))
            return 15.0f;
        if (stack.craftItem == CraftItem::Stick)
            return 5.0f;
        if (stack.craftItem == CraftItem::BlazeRod)
            return 120.0f; // REDSTONE_BLAZE_POWDER
        return 0.0f;
    }
    if (isLogBlock(stack.type) ||
        (stack.type == Block::BirchPlanks || stack.type == Block::OakPlanks)) {
        return 15.0f;
    }
    return 0.0f;
}

bool furnaceSmeltResult(const ItemStack& input, ItemStack& result) {
    if (input.empty() || input.isTool() || input.isArmor())
        return false;
    if (input.isCraftItem()) {
        if (input.craftItem == CraftItem::ClayBall) {
            result = ItemStack{Block::Air, 1, ToolType::None, 0, CraftItem::Brick};
            return true;
        }
        if (input.craftItem == CraftItem::Kelp) {
            result = ItemStack{Block::Air, 1, ToolType::None, 0, CraftItem::DriedKelp};
            return true;
        }
        if (input.craftItem == CraftItem::RawIron) {
            result = ItemStack{Block::Air, 1, ToolType::None, 0, CraftItem::IronIngot};
            return true;
        }
        if (input.craftItem == CraftItem::RawCopper) {
            result = ItemStack{Block::Air, 1, ToolType::None, 0, CraftItem::CopperIngot};
            return true;
        }
        if (input.craftItem == CraftItem::RawGold) {
            result = ItemStack{Block::Air, 1, ToolType::None, 0, CraftItem::GoldIngot};
            return true;
        }
        if (input.craftItem == CraftItem::AncientDebris) { // NETHERITE
            result = ItemStack{Block::Air, 1, ToolType::None, 0, CraftItem::NetheriteScrap};
            return true;
        }
        if (input.craftItem == CraftItem::RawBeef) {
            result = ItemStack{Block::Air, 1, ToolType::None, 0, CraftItem::CookedBeef};
            return true;
        }
        if (input.craftItem == CraftItem::RawMutton) {
            result = ItemStack{Block::Air, 1, ToolType::None, 0, CraftItem::CookedMutton};
            return true;
        }
        if (input.craftItem == CraftItem::RawPorkchop) {
            result = ItemStack{Block::Air, 1, ToolType::None, 0, CraftItem::CookedPorkchop};
            return true;
        }
        if (input.craftItem == CraftItem::RawChicken) {
            result = ItemStack{Block::Air, 1, ToolType::None, 0, CraftItem::CookedChicken};
            return true;
        }
        if (input.craftItem == CraftItem::RawCod) { // FISH_ITEMS
            result = ItemStack{Block::Air, 1, ToolType::None, 0, CraftItem::CookedCod};
            return true;
        }
        if (input.craftItem == CraftItem::RawSalmon) { // FISH_ITEMS
            result = ItemStack{Block::Air, 1, ToolType::None, 0, CraftItem::CookedSalmon};
            return true;
        }
        if (input.craftItem == CraftItem::RawRabbit) {
            result = ItemStack{Block::Air, 1, ToolType::None, 0, CraftItem::CookedRabbit};
            return true;
        }
        if (input.craftItem == CraftItem::Potato) {
            result = ItemStack{Block::Air, 1, ToolType::None, 0, CraftItem::BakedPotato};
            return true;
        }
        return false;
    }
    if (input.type == Block::Cobblestone) {
        result = ItemStack{Block::Stone, 1};
        return true;
    }
    if (input.type == Block::Sand) {
        result = ItemStack{Block::Glass, 1};
        return true;
    }
    if (input.type == Block::Sandstone) {
        result = ItemStack{Block::SmoothSandstone, 1};
        return true;
    }
    if (input.type == Block::DeepslateBricks) {
        result = ItemStack{Block::CrackedDeepslateBricks, 1};
        return true;
    }
    if (input.type == Block::DeepslateTiles) {
        result = ItemStack{Block::CrackedDeepslateTiles, 1};
        return true;
    }
    const Block glazedTerracotta = glazedTerracottaOf(input.type);
    if (glazedTerracotta != Block::Air) {
        result = ItemStack{glazedTerracotta, 1};
        return true;
    }
    if (isLogBlock(input.type) ||
        (input.type == Block::BirchPlanks || input.type == Block::OakPlanks)) {
        result = ItemStack{Block::Air, 1, ToolType::None, 0, CraftItem::Charcoal};
        return true;
    }
    return false;
}

bool furnaceCanSmelt(const ItemStack& stack) {
    if (furnaceNautilusMode) {
        return stack.isCraftItem() && stack.craftItem == CraftItem::Saddle;
    }
    ItemStack ignored{};
    return furnaceSmeltResult(stack, ignored);
}

bool furnaceCanSmelt(const ItemStack& stack, Block furnaceBlock) {
    furnaceBlock = unlitFurnaceBlock(furnaceBlock);
    if (furnaceBlock == Block::Smoker) {
        if (!stack.isCraftItem())
            return false;
        switch (stack.craftItem) {
        case CraftItem::RawBeef:
        case CraftItem::RawMutton:
        case CraftItem::RawPorkchop:
        case CraftItem::RawChicken:
        case CraftItem::RawCod:
        case CraftItem::RawSalmon:
        case CraftItem::RawRabbit:
        case CraftItem::Potato:
        case CraftItem::Kelp:
            return true;
        default:
            return false;
        }
    }
    if (furnaceBlock == Block::BlastFurnace) {
        return stack.isCraftItem() &&
               (stack.craftItem == CraftItem::RawIron || stack.craftItem == CraftItem::RawCopper ||
                stack.craftItem == CraftItem::RawGold ||
                stack.craftItem == CraftItem::AncientDebris); // NETHERITE
    }
    return furnaceCanSmelt(stack);
}

float furnaceSmeltingSeconds(Block furnaceBlock) {
    furnaceBlock = unlitFurnaceBlock(furnaceBlock);
    return furnaceBlock == Block::BlastFurnace || furnaceBlock == Block::Smoker
               ? FurnaceCookSeconds * 0.5f
               : FurnaceCookSeconds;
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
    if (deltaTime <= 0.0f)
        return;
    const float step = std::min(deltaTime, 0.1f);

    for (auto it = furnaces.begin(); it != furnaces.end();) {
        const FurnaceKey key = it->first;
        Block block = Block::Air;
        if (!world.tryGetBlockAtWorld(key.x, key.y, key.z, block)) {
            ++it; // chunk not loaded: this furnace waits
            continue;
        }
        if (!isFurnaceLikeBlock(block)) {
            it = furnaces.erase(it); // the block is gone
            continue;
        }
        FurnaceState& furnace = it->second;
        const Block base = unlitFurnaceBlock(block);
        stepFurnace(furnace, base, step);
        const Block wanted = furnace.lit() ? base == Block::BlastFurnace ? Block::LitBlastFurnace
                                             : base == Block::Smoker     ? Block::LitSmoker
                                                                         : Block::LitFurnace
                                           : base;
        if (block != wanted)
            world.setBlockAtWorld(key.x, key.y, key.z, wanted);
        ++it;
    }
}

bool FurnaceManager::canRelease(int x, int y, int z, const Inventory& inventory) const {
    const auto it = furnaces.find(FurnaceKey{x, y, z});
    if (it == furnaces.end())
        return true;
    Inventory candidate = inventory;
    for (const ItemStack* stack : {&it->second.input, &it->second.fuel, &it->second.output}) {
        ItemStack moving = *stack;
        if (!insertStack(candidate, moving))
            return false;
    }
    return true;
}

void FurnaceManager::release(int x, int y, int z, Inventory& inventory) {
    const auto it = furnaces.find(FurnaceKey{x, y, z});
    if (it == furnaces.end())
        return;
    for (ItemStack* stack : {&it->second.input, &it->second.fuel, &it->second.output}) {
        ItemStack moving = *stack;
        insertStack(inventory, moving);
    }
    furnaces.erase(it);
}

bool furnaceClick(FurnaceState& furnace, int slot, bool leftClick, ItemStack& carried,
                  Block furnaceBlock) {
    if (slot == static_cast<int>(FurnaceSlot::Output)) {
        if (furnace.output.empty())
            return false;
        if (carried.empty()) {
            carried = furnace.output;
            furnace.output = {};
            return true;
        }
        if (!stacksMerge(carried, furnace.output))
            return false;
        const int space = Inventory::MaximumStackSize - carried.count;
        if (space <= 0)
            return false;
        const int moved = std::min(space, furnace.output.count);
        carried.count += moved;
        furnace.output.count -= moved;
        if (furnace.output.count <= 0)
            furnace.output = {};
        return true;
    }

    const bool isInput = slot == static_cast<int>(FurnaceSlot::Input);
    if (!isInput && slot != static_cast<int>(FurnaceSlot::Fuel))
        return false;
    ItemStack& target = isInput ? furnace.input : furnace.fuel;

    if (!carried.empty()) {
        const bool accepted =
            isInput ? furnaceCanSmelt(carried, furnaceBlock) : furnaceFuelSeconds(carried) > 0.0f;
        if (!accepted)
            return false;
    }

    const ItemStack before = target;
    const bool changed = leftClick ? placeCarried(target, carried) : splitCarried(target, carried);
    if (isInput && (before.type != target.type || before.craftItem != target.craftItem)) {
        furnace.cookProgress = 0.0f;
    }
    return changed;
}

bool furnaceQuickMoveOut(FurnaceState& furnace, int slot, Inventory& inventory) {
    ItemStack* target = nullptr;
    if (slot == static_cast<int>(FurnaceSlot::Input))
        target = &furnace.input;
    else if (slot == static_cast<int>(FurnaceSlot::Fuel))
        target = &furnace.fuel;
    else if (slot == static_cast<int>(FurnaceSlot::Output))
        target = &furnace.output;
    if (target == nullptr || target->empty())
        return false;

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

bool furnaceQuickMoveIn(FurnaceState& furnace, Inventory& inventory, std::size_t slotIndex,
                        Block furnaceBlock) {
    if (slotIndex >= Inventory::SlotCount)
        return false;
    ItemStack stack = inventory.slot(slotIndex);
    if (stack.empty())
        return false;

    ItemStack* target = nullptr;
    if (furnaceCanSmelt(stack, furnaceBlock))
        target = &furnace.input;
    else if (furnaceFuelSeconds(stack) > 0.0f)
        target = &furnace.fuel;
    if (target == nullptr)
        return false;

    if (!target->empty() && !stacksMerge(*target, stack))
        return false;
    const int space =
        target->empty() ? Inventory::MaximumStackSize : Inventory::MaximumStackSize - target->count;
    if (space <= 0)
        return false;
    const int moved = std::min(space, stack.count);
    if (target->empty()) {
        *target = stack;
        target->count = moved;
    } else {
        target->count += moved;
    }
    stack.count -= moved;
    if (stack.count <= 0)
        stack = {};
    return inventory.setSlot(slotIndex, stack);
}

bool saveFurnaces(const std::filesystem::path& worldDirectory, const FurnaceManager& furnaces,
                  std::string& error) {
    std::vector<unsigned char> bytes(Magic.begin(), Magic.end());
    append32(bytes, FileVersion);
    append32(bytes, static_cast<std::uint32_t>(furnaces.all().size()));

    for (const auto& entry : furnaces.all()) {
        const FurnaceKey& key = entry.first;
        const FurnaceState& state = entry.second;
        if (!validFurnaceStack(state.input) || !validFurnaceStack(state.fuel) ||
            !validFurnaceStack(state.output)) {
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

bool loadFurnaces(const std::filesystem::path& worldDirectory, FurnaceManager& furnaces,
                  std::string& error) {
    furnaces.clear();
    const auto path = worldDirectory / "furnaces.dat";
    std::error_code ec;
    if (!std::filesystem::exists(path, ec))
        return !ec;

    std::ifstream input(path, std::ios::binary);
    if (!input) {
        error = "Could not open furnace file";
        return false;
    }
    const std::vector<unsigned char> bytes((std::istreambuf_iterator<char>(input)),
                                           std::istreambuf_iterator<char>());
    if (bytes.size() < HeaderSize || !std::equal(Magic.begin(), Magic.end(), bytes.begin())) {
        error = "Invalid furnace file header";
        return false;
    }

    std::size_t offset = Magic.size();
    std::uint32_t version = 0;
    std::uint32_t count = 0;
    if (!read32(bytes, offset, version) || !read32(bytes, offset, count) ||
        (version != LegacyFileVersion && version != ByteItemFileVersion &&
         version != FileVersion) ||
        count > MaximumFurnaces ||
        bytes.size() != HeaderSize + static_cast<std::size_t>(count) *
                                         (version == LegacyFileVersion     ? LegacyEntryBytes
                                          : version == ByteItemFileVersion ? ByteEntryBytes
                                                                           : EntryBytes)) {
        error = "Unsupported or damaged furnace file";
        return false;
    }

    FurnaceManager loaded;
    for (std::uint32_t i = 0; i < count; ++i) {
        std::uint32_t rawX = 0;
        std::uint32_t rawY = 0;
        std::uint32_t rawZ = 0;
        FurnaceState state;
        if (!read32(bytes, offset, rawX) || !read32(bytes, offset, rawY) ||
            !read32(bytes, offset, rawZ) || !readItem(bytes, offset, version, state.input) ||
            !readItem(bytes, offset, version, state.fuel) ||
            !readItem(bytes, offset, version, state.output) ||
            !readFloat(bytes, offset, state.burnRemaining) ||
            !readFloat(bytes, offset, state.burnTotal) ||
            !readFloat(bytes, offset, state.cookProgress) || !validFurnaceStack(state.input) ||
            !validFurnaceStack(state.fuel) || !validFurnaceStack(state.output)) {
            error = "Invalid furnace data";
            return false;
        }
        loaded.restore(static_cast<int>(rawX), static_cast<int>(rawY), static_cast<int>(rawZ),
                       state);
    }
    furnaces = std::move(loaded);
    return true;
}
