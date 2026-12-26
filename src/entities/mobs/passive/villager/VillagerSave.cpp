#include "entities/mobs/passive/villager/VillagerSave.hpp"

#include "World.hpp"
#include "entities/mobs/passive/villager/Villager.hpp"
#include "entities/mobs/passive/villager/VillagerClock.hpp"
#include "entities/mobs/passive/cat/Cat.hpp"
#include "entities/mobs/passive/nautilus/Nautilus.hpp"
#include "entities/mobs/passive/parrot/Parrot.hpp"
#include "entities/mobs/passive/wolf/Wolf.hpp"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <fstream>
#include <iterator>
#include <memory>
#include <stdexcept>
#include <system_error>

namespace {

constexpr std::uint32_t FileVersion = 1;
constexpr std::uint16_t VillagerType = 1; // ids of this file, not MobType
constexpr std::uint32_t MaxMobs = 10000;
constexpr std::uint32_t MaxRecordSize = 1u << 16;
constexpr float BabyGrowthSeconds = 2400.0f; // as in Villager's constructor

// little-endian
struct Writer {
    std::vector<std::uint8_t> bytes;
    void u(std::uint32_t value, int size) {
        for (int i = 0; i < size; ++i)
            bytes.push_back(static_cast<std::uint8_t>(value >> (8 * i)));
    }
    void f(float value) {
        std::uint32_t raw = 0;
        std::memcpy(&raw, &value, 4);
        u(raw, 4);
    }
};

struct Reader {
    const std::vector<std::uint8_t>& bytes;
    std::size_t at{0};
    std::uint32_t u(int size) {
        if (bytes.size() - at < static_cast<std::size_t>(size))
            throw std::runtime_error("file is cut short");
        std::uint32_t value = 0;
        for (int i = 0; i < size; ++i)
            value |= static_cast<std::uint32_t>(bytes[at++]) << (8 * i);
        return value;
    }
    std::uint32_t upTo(int size, std::uint32_t maximum) {
        const std::uint32_t value = u(size);
        if (value > maximum)
            throw std::runtime_error("value out of range");
        return value;
    }
    float f() {
        const std::uint32_t raw = u(4);
        float value = 0.0f;
        std::memcpy(&value, &raw, 4);
        if (!std::isfinite(value))
            throw std::runtime_error("bad number");
        return value;
    }
};

using villager_trades::TradeOffer;
using villager_trades::TradeStack;

void writeStack(Writer& out, const TradeStack& stack) {
    out.u(static_cast<std::uint32_t>(stack.item), 1);
    out.u(static_cast<std::uint32_t>(stack.block), 2);
    out.u(static_cast<std::uint32_t>(stack.armor), 1);
    out.u(static_cast<std::uint32_t>(stack.tool), 1);
    out.u(static_cast<std::uint32_t>(stack.count), 1);
    out.u(static_cast<std::uint32_t>(stack.unbreaking), 1);
    out.u(static_cast<std::uint32_t>(stack.efficiency), 1);
    out.u(stack.mending ? 1 : 0, 1);
    for (std::size_t i = 0; i < SavedEnchantmentSlots; ++i)
        out.u(i < EnchantmentCount ? stack.enchantments[i] : 0, 1);
}

TradeStack readStack(Reader& in) {
    TradeStack stack;
    stack.item = static_cast<CraftItem>(
        in.upTo(1, static_cast<std::uint32_t>(CraftItem::Count) - 1));
    stack.block = static_cast<Block>(in.upTo(2, static_cast<std::uint32_t>(BlockCount) - 1));
    stack.armor = static_cast<ArmorType>(in.u(1));
    stack.tool = static_cast<ToolType>(in.u(1));
    stack.count = static_cast<int>(in.upTo(1, 64));
    stack.unbreaking = static_cast<int>(in.upTo(1, 3));
    stack.efficiency = static_cast<int>(in.upTo(1, 5));
    stack.mending = in.upTo(1, 1) != 0;
    for (std::size_t i = 0; i < SavedEnchantmentSlots; ++i) {
        const std::uint32_t level = in.u(1);
        if (i < EnchantmentCount)
            stack.enchantments[i] = static_cast<std::uint8_t>(level);
    }
    if (!validEnchantmentLevels(stack.enchantments) ||
        (stack.tool != ToolType::None && toolDefinition(stack.tool) == nullptr) ||
        (stack.armor != ArmorType::None && armorMaximumDurability(stack.armor) <= 0))
        throw std::runtime_error("unknown item");
    return stack;
}

std::vector<std::uint8_t> writeVillager(const Villager& villager) {
    const villager_trades::TraderState& trader = villager.trader();
    Writer out;
    out.f(villager.position.x);
    out.f(villager.position.y);
    out.f(villager.position.z);
    out.f(villager.yaw);
    out.f(villager.health);
    out.u(villager.isBabyVillager() ? 1 : 0, 1);
    out.f(villager.growthRemaining());
    out.u(static_cast<std::uint32_t>(villager.getProfession()), 1);
    out.u(static_cast<std::uint32_t>(trader.level), 1);
    out.u(static_cast<std::uint32_t>(trader.xp), 2);
    out.u(static_cast<std::uint32_t>(trader.reputation), 2);
    // the day counter restarts with the game, so only today's count is kept
    out.u(static_cast<std::uint32_t>(std::min(trader.restocksToday, 2)), 1);
    out.u(villager.jobSite() ? 1 : 0, 1);
    const villager_jobs::Cell site = villager.jobSite().value_or(villager_jobs::Cell{});
    out.u(static_cast<std::uint32_t>(site.x), 4);
    out.u(static_cast<std::uint32_t>(site.y), 4);
    out.u(static_cast<std::uint32_t>(site.z), 4);
    for (const int crop : villager.cropPockets())
        out.u(static_cast<std::uint32_t>(crop), 4);
    const std::size_t count = std::min<std::size_t>(trader.offers.size(), 64);
    out.u(static_cast<std::uint32_t>(count), 1);
    for (std::size_t i = 0; i < count; ++i) {
        const TradeOffer& offer = trader.offers[i];
        writeStack(out, offer.wants);
        writeStack(out, offer.additionalWants);
        writeStack(out, offer.gives);
        out.u(static_cast<std::uint32_t>(offer.uses), 2);
        out.u(static_cast<std::uint32_t>(offer.maxUses), 2);
        out.u(static_cast<std::uint32_t>(offer.xp), 2);
        out.u(static_cast<std::uint32_t>(std::min(offer.demand, 65535)), 2);
        out.f(offer.reputationDiscount);
    }
    return out.bytes;
}

std::unique_ptr<Villager> readVillager(const std::vector<std::uint8_t>& data) {
    Reader in{data};
    Vec3 position{};
    position.x = in.f();
    position.y = in.f();
    position.z = in.f();
    const float yaw = in.f();
    const float health = in.f();
    const bool baby = in.upTo(1, 1) != 0;
    const float growth = std::clamp(in.f(), 0.0f, BabyGrowthSeconds);
    const auto profession = static_cast<VillagerModel::Profession>(
        in.upTo(1, static_cast<std::uint32_t>(VillagerModel::Profession::Count) - 1));

    auto villager = std::make_unique<Villager>(position, baby);
    villager->yaw = yaw;
    villager->health = std::clamp(health, 1.0f, 20.0f);
    if (baby)
        villager->advanceGrowth(BabyGrowthSeconds - growth);
    villager->setProfession(profession); // rolls offers, replaced below

    villager_trades::TraderState& trader = villager->trader();
    trader.level = static_cast<int>(in.upTo(1, 5));
    trader.xp = static_cast<int>(in.u(2));
    trader.reputation = static_cast<std::int16_t>(in.u(2));
    trader.restocksToday = static_cast<int>(in.upTo(1, 2));
    trader.lastRestockDay = villager_clock::day;
    const bool hasSite = in.upTo(1, 1) != 0;
    villager_jobs::Cell site;
    site.x = static_cast<std::int32_t>(in.u(4));
    site.y = static_cast<std::int32_t>(in.u(4));
    site.z = static_cast<std::int32_t>(in.u(4));
    if (hasSite)
        villager->takeJobSite(site);
    for (int& crop : villager->cropPockets())
        crop = static_cast<std::int32_t>(in.u(4));
    trader.offers.clear();
    const std::uint32_t count = in.upTo(1, 64);
    for (std::uint32_t i = 0; i < count; ++i) {
        TradeOffer offer;
        offer.wants = readStack(in);
        offer.additionalWants = readStack(in);
        offer.gives = readStack(in);
        offer.uses = static_cast<int>(in.u(2));
        offer.maxUses = static_cast<int>(in.u(2));
        offer.xp = static_cast<int>(in.u(2));
        offer.demand = static_cast<int>(in.u(2));
        offer.reputationDiscount = in.f();
        trader.offers.push_back(offer);
    }
    return villager;
}

#include "entities/mobs/passive/villager/PetSave.inl"

} // namespace

bool VillagerStore::load(const std::filesystem::path& directory, std::string& error) {
    pending.clear();
    writable = true;
    const std::filesystem::path path = directory / "mobs.dat";
    std::error_code code;
    if (!std::filesystem::exists(path, code) && !code)
        return true;
    try {
        std::ifstream file(path, std::ios::binary);
        if (!file)
            throw std::runtime_error("cannot open " + path.string());
        const std::vector<std::uint8_t> bytes{std::istreambuf_iterator<char>(file),
                                              std::istreambuf_iterator<char>()};
        Reader in{bytes};
        if (in.u(4) != 0x53424F4Du) // "MOBS"
            throw std::runtime_error("not a mob file");
        if (in.u(4) != FileVersion)
            throw std::runtime_error("unsupported version");
        const std::uint32_t count = in.upTo(4, MaxMobs);
        for (std::uint32_t i = 0; i < count; ++i) {
            Record record;
            record.type = static_cast<std::uint16_t>(in.u(2));
            const std::uint32_t size = in.upTo(4, MaxRecordSize);
            if (bytes.size() - in.at < size)
                throw std::runtime_error("file is cut short");
            record.data.assign(bytes.begin() + static_cast<std::ptrdiff_t>(in.at),
                               bytes.begin() + static_cast<std::ptrdiff_t>(in.at + size));
            in.at += size;
            pending.push_back(std::move(record));
        }
    } catch (const std::exception& failure) {
        pending.clear();
        writable = false;
        error = failure.what();
        return false;
    }
    return true;
}

void VillagerStore::spawnReady(World& world, EntityManager& entities) {
    for (auto record = pending.begin(); record != pending.end();) {
        if (record->type < VillagerType || record->type > NautilusType || record->data.size() < 12) {
            ++record;
            continue;
        }
        Reader in{record->data};
        try {
            const float x = in.f();
            in.f();
            const float z = in.f();
            if (!world.isChunkLoadedAt(static_cast<int>(std::floor(x)),
                                       static_cast<int>(std::floor(z)))) {
                ++record;
                continue;
            }
            if (record->type == VillagerType)
                entities.spawn(readVillager(record->data));
            else
                entities.spawn(readPet(record->type, record->data));
            record = pending.erase(record);
        } catch (const std::exception&) {
            record->type = 0xFFFF; // unreadable: kept in the file, not tried again
            ++record;
        }
    }
}

bool VillagerStore::save(const std::filesystem::path& directory, const EntityManager& entities,
                         std::string& error) const {
    if (!writable) {
        error = "mobs.dat could not be read, so it is left untouched";
        return false;
    }
    std::vector<Record> records = pending;
    for (const auto& entity : entities.entities()) {
        if (entity->dying || entity->dead)
            continue;
        Record pet;
        if (entity->mobType() == MobType::Villager)
            records.push_back({VillagerType, writeVillager(static_cast<const Villager&>(*entity))});
        else if (writePet(*entity, pet.type, pet.data))
            records.push_back(std::move(pet));
    }
    Writer out;
    out.u(0x53424F4Du, 4);
    out.u(FileVersion, 4);
    out.u(static_cast<std::uint32_t>(records.size()), 4);
    for (const Record& record : records) {
        out.u(record.type, 2);
        out.u(static_cast<std::uint32_t>(record.data.size()), 4);
        out.bytes.insert(out.bytes.end(), record.data.begin(), record.data.end());
    }
    std::error_code code;
    std::filesystem::create_directories(directory, code);
    const std::filesystem::path path = directory / "mobs.dat";
    const std::filesystem::path temporary = directory / "mobs.dat.tmp";
    {
        std::ofstream file(temporary, std::ios::binary | std::ios::trunc);
        file.write(reinterpret_cast<const char*>(out.bytes.data()),
                   static_cast<std::streamsize>(out.bytes.size()));
        if (!file.flush()) {
            error = "cannot write " + temporary.string();
            return false;
        }
    }
    std::filesystem::rename(temporary, path, code);
    if (code) {
        error = code.message();
        return false;
    }
    return true;
}
