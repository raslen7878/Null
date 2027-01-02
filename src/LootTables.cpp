#include "LootTables.hpp"

#include "EnchantingTable.hpp"
#include "Tools.hpp"
#include "MapSystem.hpp" // BURIED_TREASURE
#include "World.hpp"

#include <algorithm>
#include <cctype>
#include <fstream>
#include <iostream>
#include <iterator>
#include <map>
#include <random>

namespace {

// ----- a small JSON reader ----------------------------------------------------
struct Json {
    enum class Type { Null, Number, String, Array, Object } type{Type::Null};
    double number{0.0};
    std::string text;
    std::vector<Json> items;
    std::map<std::string, Json> fields;

    const Json* get(const char* name) const {
        const auto found = fields.find(name);
        return found == fields.end() ? nullptr : &found->second;
    }
    std::string string(const char* name) const {
        const Json* value = get(name);
        return value != nullptr ? value->text : std::string{};
    }
};

struct Parser {
    const std::string& s;
    std::size_t at{0};
    bool ok{true};

    void space() {
        while (at < s.size() && (std::isspace(static_cast<unsigned char>(s[at])) || s[at] == ',' ||
                                 s[at] == ':'))
            ++at;
    }
    std::string quoted() {
        std::string out;
        ++at;
        while (at < s.size() && s[at] != '"') {
            if (s[at] == '\\' && at + 1 < s.size())
                ++at;
            out += s[at++];
        }
        ok = ok && at < s.size();
        ++at;
        return out;
    }
    Json value(int depth) {
        Json result;
        space();
        if (at >= s.size() || depth > 32) {
            ok = false;
            return result;
        }
        if (s[at] == '{') {
            result.type = Json::Type::Object;
            ++at;
            for (space(); ok && at < s.size() && s[at] != '}'; space()) {
                if (s[at] != '"') {
                    ok = false;
                    break;
                }
                const std::string key = quoted();
                result.fields[key] = value(depth + 1);
            }
            ok = ok && at < s.size();
            ++at;
        } else if (s[at] == '[') {
            result.type = Json::Type::Array;
            ++at;
            for (space(); ok && at < s.size() && s[at] != ']'; space())
                result.items.push_back(value(depth + 1));
            ok = ok && at < s.size();
            ++at;
        } else if (s[at] == '"') {
            result.type = Json::Type::String;
            result.text = quoted();
        } else {
            const std::size_t begin = at;
            while (at < s.size() && (std::isalnum(static_cast<unsigned char>(s[at])) ||
                                     s[at] == '-' || s[at] == '+' || s[at] == '.'))
                ++at;
            const std::string word = s.substr(begin, at - begin);
            ok = ok && !word.empty();
            if (word != "true" && word != "false" && word != "null") {
                result.type = Json::Type::Number;
                try {
                    result.number = std::stod(word);
                } catch (...) {
                    ok = false;
                }
            }
        }
        return result;
    }
};

// ----- item names -------------------------------------------------------------
std::string snake(const char* name) {
    std::string out;
    for (const char* c = name; name != nullptr && *c != '\0'; ++c) {
        if (std::isalnum(static_cast<unsigned char>(*c)))
            out += static_cast<char>(std::tolower(static_cast<unsigned char>(*c)));
        else if (*c == ' ' || *c == '-' || *c == '_')
            out += '_';
    }
    return out;
}

// One sample stack per Minecraft id, made from the game's own display names.
const std::map<std::string, ItemStack>& catalogue() {
    static const std::map<std::string, ItemStack> items = [] {
        std::map<std::string, ItemStack> out;
        const auto keep = [&](const Inventory& holder) {
            for (std::size_t i = 0; i < Inventory::SlotCount; ++i) {
                ItemStack stack = holder.slot(i);
                if (!stack.empty()) {
                    stack.count = 1;
                    out.emplace(snake(itemDisplayName(stack)), stack);
                }
            }
        };
        for (int id = 1; id < static_cast<int>(CraftItem::Count); ++id) {
            Inventory holder;
            holder.add(static_cast<CraftItem>(id), 1);
            keep(holder);
        }
        for (int id = 1; id < 256; ++id) {
            if (toolDefinition(static_cast<ToolType>(id)) != nullptr) {
                Inventory holder;
                holder.addTool(static_cast<ToolType>(id));
                keep(holder);
            }
        }
        for (int id = 1; id <= static_cast<int>(ArmorType::NetheriteBoots); ++id) {
            Inventory holder;
            holder.addArmor(static_cast<ArmorType>(id));
            keep(holder);
        }
        for (int id = 1; id < static_cast<int>(Block::AnvilStateLast); ++id) {
            const auto block = static_cast<Block>(id);
            Inventory holder;
            if (Inventory::isValidBlock(block))
                holder.add(block, 1);
            keep(holder);
        }
        // names that differ from Minecraft's ids
        const std::pair<const char*, const char*> aliases[] = {
            {"oak_planks", "planks"},       {"oak_log", "wood"},
            {"golden_sword", "gold_sword"}, {"golden_pickaxe", "gold_pickaxe"},
            {"golden_axe", "gold_axe"},     {"golden_shovel", "gold_shovel"},
            {"golden_hoe", "gold_hoe"},     {"golden_helmet", "gold_helmet"},
            {"golden_boots", "gold_boots"}, {"golden_chestplate", "gold_chestplate"},
            {"golden_leggings", "gold_leggings"}, {"golden_spear", "gold_spear"},
            {"beef", "raw_beef"},           {"porkchop", "raw_porkchop"},
            {"mutton", "raw_mutton"},       {"cod", "raw_cod"},
            {"salmon", "raw_salmon"},       {"stick", "sticks"},
            {"redstone", "redstone_dust"},  {"leather_chestplate", "leather_tunic"},
            {"leather_leggings", "leather_pants"}};
        for (const auto& [minecraft, ours] : aliases) {
            const auto found = out.find(ours);
            if (found != out.end())
                out.emplace(minecraft, found->second);
        }
        return out;
    }();
    return items;
}

int number(const Json* value, std::mt19937& random, int fallback) {
    if (value == nullptr)
        return fallback;
    if (value->type == Json::Type::Number)
        return static_cast<int>(value->number);
    const Json* low = value->get("min");
    const Json* high = value->get("max");
    if (low == nullptr || high == nullptr || high->number < low->number)
        return fallback;
    return std::uniform_int_distribution<int>(static_cast<int>(low->number),
                                              static_cast<int>(high->number))(random);
}

void enchantRandomly(ItemStack& stack, std::mt19937& random) {
    const bool book = stack.craftItem == CraftItem::Book;
    ItemStack probe = stack;
    if (book) {
        probe.craftItem = CraftItem::EnchantedBook;
        stack = probe;
    }
    std::vector<int> choices; // EnchantmentId values, then Efficiency, Unbreaking, Mending
    const int total = static_cast<int>(EnchantmentCount) + 3;
    for (int bit = 0; bit < total; ++bit) {
        if (book || canReceiveEnchantment(probe, bit))
            choices.push_back(bit);
    }
    if (choices.empty())
        return;
    const int bit = choices[random() % choices.size()];
    const int extra = static_cast<int>(EnchantmentCount);
    const int maximum = bit == extra ? 5 : bit == extra + 1 ? 3 : bit == extra + 2 ? 1
                        : EnchantmentMaximumLevels[static_cast<std::size_t>(bit)];
    const auto level = static_cast<std::uint8_t>(1 + random() % static_cast<unsigned>(maximum));
    if (bit == extra)
        stack.efficiencyLevel = level;
    else if (bit == extra + 1)
        stack.unbreakingLevel = level;
    else if (bit == extra + 2)
        stack.mending = true;
    else
        stack.extraEnchantments[static_cast<std::size_t>(bit)] = level;
}

void add(std::vector<ItemStack>& out, const Json& entry, std::mt19937& random,
         std::set<std::string>* unknown) {
    std::string name = entry.string("name");
    if (name.rfind("minecraft:", 0) == 0)
        name.erase(0, 10);
    const auto found = catalogue().find(name);
    if (found == catalogue().end()) {
        if (unknown != nullptr)
            unknown->insert(name);
        return;
    }
    ItemStack stack = found->second;
    int count = 1;
    bool enchant = false;
    for (const char* key : {"functions", "modifier"}) { // older and newer format
        const Json* list = entry.get(key);
        if (list == nullptr)
            continue;
        const std::size_t size = list->type == Json::Type::Array ? list->items.size() : 1;
        for (std::size_t i = 0; i < size; ++i) {
            const Json& step = list->type == Json::Type::Array ? list->items[i] : *list;
            const std::string kind = step.string(step.get("function") ? "function" : "type");
            if (kind == "minecraft:set_count")
                count = number(step.get("count"), random, 1);
            else if (kind.rfind("minecraft:enchant", 0) == 0)
                enchant = true;
        }
    }
    if (enchant)
        enchantRandomly(stack, random);
    const bool single = stack.isTool() || stack.isArmor() ||
                        stack.craftItem == CraftItem::EnchantedBook;
    count = std::clamp(count, 0, 64);
    while (count > 0 && out.size() < 64) {
        stack.count = single ? 1 : count;
        Inventory check; // the save format only takes valid stacks
        if (!check.setSlot(0, stack)) {
            stack.count = 1;
            if (!check.setSlot(0, stack))
                return;
        }
        out.push_back(stack);
        count -= stack.count;
    }
}

} // namespace

std::vector<ItemStack> rollLootTable(const std::filesystem::path& path, std::uint64_t seed,
                                     std::set<std::string>* unknown) {
    std::vector<ItemStack> out;
    std::ifstream input(path);
    if (!input) {
        std::cerr << "Missing loot table " << path << '\n';
        return out;
    }
    const std::string text{std::istreambuf_iterator<char>(input), std::istreambuf_iterator<char>()};
    Parser parser{text};
    const Json root = parser.value(0);
    const Json* pools = root.get("pools");
    if (!parser.ok || pools == nullptr) {
        std::cerr << "Cannot read loot table " << path << '\n';
        return out;
    }
    std::mt19937 random(static_cast<std::uint32_t>(seed ^ (seed >> 32U)));
    for (const Json& pool : pools->items) {
        const Json* entries = pool.get("entries");
        if (entries == nullptr)
            continue;
        const auto weight = [](const Json& entry) {
            const Json* value = entry.get("weight");
            return value != nullptr ? std::max(0, static_cast<int>(value->number)) : 1;
        };
        int total = 0;
        for (const Json& entry : entries->items)
            total += weight(entry);
        const int rolls = std::clamp(number(pool.get("rolls"), random, 1), 0, 64);
        for (int roll = 0; roll < rolls && total > 0; ++roll) {
            int pick = std::uniform_int_distribution<int>(0, total - 1)(random);
            for (const Json& entry : entries->items) {
                pick -= weight(entry);
                if (pick < 0) {
                    if (entry.string("type") == "minecraft:item")
                        add(out, entry, random, unknown);
                    break;
                }
            }
        }
    }
    return out;
}

void StructureLoot::load(const std::filesystem::path& worldDirectory) {
    file = worldDirectory / "looted.txt";
    done.clear();
    std::ifstream input(file);
    int x = 0, y = 0, z = 0;
    while (input >> x >> y >> z)
        done.emplace(x, y, z);
}

void StructureLoot::fill(const World& world, ChestManager& chests, int x, int y, int z) {
    if (done.count({x, y, z}) != 0)
        return;
    const std::string table = world.structureLootTable(x, y, z);
    if (table.empty())
        return;
    ChestState& chest = chests.open(x, y, z);
    const bool untouched = std::all_of(chest.slots.begin(), chest.slots.end(),
                                       [](const ItemStack& stack) { return stack.empty(); });
    if (untouched) {
        const std::uint64_t seed = world.seed() ^ (static_cast<std::uint64_t>(x) * 341873128712ULL) ^
                                   (static_cast<std::uint64_t>(z) * 132897987541ULL) ^
                                   (static_cast<std::uint64_t>(y) * 6151ULL);
        std::set<std::string> unknown;
        const auto items = rollLootTable(
            std::filesystem::path("assets/data/minecraft/loot_table/chests") / (table + ".json"),
            seed, &unknown);
        // scatter the stacks over the chest
        std::vector<std::size_t> slots(chest.slots.size());
        for (std::size_t i = 0; i < slots.size(); ++i)
            slots[i] = i;
        std::mt19937 random(static_cast<std::uint32_t>(seed));
        std::shuffle(slots.begin(), slots.end(), random);
        for (std::size_t i = 0; i < items.size() && i < slots.size(); ++i)
            chest.slots[slots[i]] = items[i];
        // BURIED_TREASURE: a shipwreck map chest also holds a map to the nearest treasure
        int treasureX = 0;
        int treasureY = 0;
        int treasureZ = 0;
        if (table == "shipwreck_map" &&
            world.findNearestStructure("buried_treasure", x, z, 0, 2048, {}, treasureX, treasureY,
                                       treasureZ)) {
            // one zoom step: 256 x 256 blocks
            const int map = MapSystem::zoomOutMap(MapSystem::createMap(treasureX, treasureZ));
            if (map > 0) {
                MapSystem::setTreasureMark(map, treasureX, treasureZ);
                for (ItemStack& slot : chest.slots) {
                    if (!slot.empty())
                        continue;
                    slot.craftItem = CraftItem::FilledMap;
                    slot.count = 1;
                    slot.durability = map;
                    break;
                }
            }
        }
        for (const std::string& name : unknown)
            std::cerr << "Loot " << table << ": the game has no '" << name << "'\n";
    }
    done.emplace(x, y, z);
    std::ofstream(file, std::ios::app) << x << ' ' << y << ' ' << z << '\n';
}
