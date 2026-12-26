#include "entities/vehicles/VehicleSave.hpp"

#include "BoatTypes.hpp"
#include "Chest.hpp"
#include "entities/core/EntityManager.hpp"
#include "entities/vehicles/Boat.hpp"
#include "entities/vehicles/Minecart.hpp"

#include <cmath>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <iterator>
#include <memory>
#include <vector>

namespace {

constexpr char Magic[8] = {'M', 'V', 'V', 'E', 'H', 'I', '0', '1'};
constexpr std::uint8_t KindBoat = 0;
constexpr std::uint8_t KindMinecart = 1;
constexpr std::uint32_t MaximumVehicles = 10000;

struct Writer {
    std::vector<unsigned char> bytes;
    void put(std::uint32_t value, int size) { // little endian
        for (int i = 0; i < size; ++i)
            bytes.push_back(static_cast<unsigned char>((value >> (8 * i)) & 0xffU));
    }
    void real(float value) {
        std::uint32_t raw = 0;
        std::memcpy(&raw, &value, sizeof raw);
        put(raw, 4);
    }
};

struct Reader {
    const std::vector<unsigned char>& bytes;
    std::size_t offset{0};
    bool ok{true};
    std::uint32_t get(int size) {
        if (!ok || bytes.size() - offset < static_cast<std::size_t>(size)) {
            ok = false;
            return 0;
        }
        std::uint32_t value = 0;
        for (int i = 0; i < size; ++i)
            value |= static_cast<std::uint32_t>(bytes[offset++]) << (8 * i);
        return value;
    }
    float real() {
        const std::uint32_t raw = get(4);
        float value = 0.0f;
        std::memcpy(&value, &raw, sizeof value);
        ok = ok && std::isfinite(value);
        return value;
    }
};

void writeCargo(Writer& out, const ChestState& cargo) {
    for (const ItemStack& item : cargo.slots) {
        out.put(static_cast<std::uint32_t>(item.type), 2);
        out.put(static_cast<std::uint32_t>(item.count), 4);
        out.put(static_cast<std::uint32_t>(item.tool), 1);
        out.put(static_cast<std::uint32_t>(item.durability), 4);
        out.put(static_cast<std::uint32_t>(item.craftItem), 2);
        out.put(static_cast<std::uint32_t>(item.armor), 1);
        out.put(item.unbreakingLevel, 1);
        out.put(item.mending ? 1U : 0U, 1);
        out.put(item.efficiencyLevel, 1);
        out.put(static_cast<std::uint32_t>(item.extraEnchantments.size()), 1);
        for (const std::uint8_t level : item.extraEnchantments)
            out.put(level, 1);
    }
}

void readCargo(Reader& in, ChestState& cargo) {
    for (ItemStack& item : cargo.slots) {
        item.type = static_cast<Block>(in.get(2));
        item.count = static_cast<int>(in.get(4));
        item.tool = static_cast<ToolType>(in.get(1));
        item.durability = static_cast<int>(in.get(4));
        item.craftItem = static_cast<CraftItem>(in.get(2));
        item.armor = static_cast<ArmorType>(in.get(1));
        item.unbreakingLevel = static_cast<std::uint8_t>(in.get(1));
        item.mending = in.get(1) != 0;
        item.efficiencyLevel = static_cast<std::uint8_t>(in.get(1));
        // A file from before a new enchantment was added simply has fewer entries.
        const std::uint32_t saved = in.get(1);
        for (std::uint32_t i = 0; i < saved; ++i) {
            const auto level = static_cast<std::uint8_t>(in.get(1));
            if (i < item.extraEnchantments.size())
                item.extraEnchantments[i] = level;
        }
        if (item.count < 0 || item.count > 64)
            in.ok = false;
    }
}

} // namespace

bool saveVehicles(const std::filesystem::path& worldDirectory, const EntityManager& entities,
                  std::string& error) {
    Writer body;
    std::uint32_t count = 0;
    for (const auto& entity : entities.entities()) {
        if (entity->dead || entity->dying)
            continue;
        const auto* boat = dynamic_cast<const Boat*>(entity.get());
        const auto* cart = dynamic_cast<const Minecart*>(entity.get());
        if (boat == nullptr && cart == nullptr)
            continue;
        const bool hasChest = boat != nullptr ? boat->hasChest : cart->hasChest;
        body.put(boat != nullptr ? KindBoat : KindMinecart, 1);
        body.put(boat != nullptr ? static_cast<std::uint32_t>(boat->wood) : 0U, 1);
        body.put(hasChest ? 1U : 0U, 1);
        body.real(entity->position.x);
        body.real(entity->position.y);
        body.real(entity->position.z);
        body.real(entity->yaw);
        if (hasChest)
            writeCargo(body, boat != nullptr ? boat->cargo : cart->cargo);
        ++count;
    }

    Writer out;
    out.bytes.assign(std::begin(Magic), std::end(Magic));
    out.put(count, 4);
    out.bytes.insert(out.bytes.end(), body.bytes.begin(), body.bytes.end());

    // Write beside the old file first, so a crash cannot leave half a save.
    const auto path = worldDirectory / "vehicles.dat";
    const auto temporary = worldDirectory / "vehicles.dat.tmp";
    {
        std::ofstream file(temporary, std::ios::binary | std::ios::trunc);
        file.write(reinterpret_cast<const char*>(out.bytes.data()),
                   static_cast<std::streamsize>(out.bytes.size()));
        if (!file.flush()) {
            error = "Could not write the vehicle file";
            return false;
        }
    }
    std::error_code code;
    std::filesystem::rename(temporary, path, code);
    if (code) {
        error = "Could not replace the vehicle file: " + code.message();
        return false;
    }
    return true;
}

bool loadVehicles(const std::filesystem::path& worldDirectory, EntityManager& entities,
                  std::string& error) {
    std::ifstream file(worldDirectory / "vehicles.dat", std::ios::binary);
    if (!file)
        return true;
    const std::vector<unsigned char> bytes{std::istreambuf_iterator<char>(file),
                                           std::istreambuf_iterator<char>()};
    Reader in{bytes};
    if (bytes.size() < 12 || std::memcmp(bytes.data(), Magic, sizeof Magic) != 0) {
        error = "Unsupported vehicle file";
        return false;
    }
    in.offset = sizeof Magic;
    const std::uint32_t count = in.get(4);
    std::vector<std::unique_ptr<Entity>> loaded;
    for (std::uint32_t i = 0; in.ok && count <= MaximumVehicles && i < count; ++i) {
        const std::uint32_t kind = in.get(1);
        const std::uint32_t wood = in.get(1);
        const bool hasChest = in.get(1) != 0;
        const float x = in.real();
        const float y = in.real();
        const float z = in.real();
        const float yaw = in.real();
        ChestState cargo;
        if (hasChest)
            readCargo(in, cargo);
        if (kind == KindBoat && wood < BoatTypes.size()) {
            auto boat = std::make_unique<Boat>(Vec3{x, y, z}, yaw);
            boat->wood = static_cast<int>(wood);
            boat->hasChest = hasChest;
            boat->cargo = cargo;
            loaded.push_back(std::move(boat));
        } else if (kind == KindMinecart) {
            auto cart = std::make_unique<Minecart>(Vec3{x, y, z});
            cart->yaw = yaw;
            cart->hasChest = hasChest;
            cart->cargo = cargo;
            loaded.push_back(std::move(cart));
        } else {
            in.ok = false;
        }
    }
    if (!in.ok || count > MaximumVehicles || in.offset != bytes.size()) {
        error = "Damaged vehicle file";
        return false;
    }
    for (auto& entity : loaded)
        entities.spawn(std::move(entity));
    return true;
}
