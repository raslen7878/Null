#!/usr/bin/env python3
"""apply_villager_trading.py

Run from the project root AFTER apply_villager_model_fix.py, apply_villager_profession.py
and apply_villager_farmer.py:

    python3 apply_villager_trading.py            # apply
    python3 apply_villager_trading.py --revert   # restore the .tradebak files

What it does:
  * src/Inventory.hpp / Inventory.cpp: two new items appended to CraftItem (saved ids are
    kept): Emerald = 207 and Beetroot = 208 (Count = 209), with display names.
  * src/entities/mobs/passive/villager/VillagerTrades.hpp (header only, new): the trading core
      - reads the vanilla villager_trade JSON files (wants / additional_wants / gives /
        max_uses / xp / reputation_discount); offers with items the game does not have yet
        (or with components such as enchantments) are skipped with a message on stderr,
      - a villager gets 2 random offers per level (level 1 on getting a job),
      - trading against the real Inventory is ATOMIC (nothing changes if it fails),
      - villager xp and levels: 0 -> 10 -> 70 -> 150 -> 250 (VillagerData.java),
      - offers restock every 10 minutes (RestockSeconds).
  * Villager: trader() gives the state; setProfession() / the constructor create the offers.

Trade files are read from  assets/data/minecraft/villager_trade/<profession>/<level>/*.json
(change TradeLibrary::root()). If that folder does not exist the five farmer level-1
trades are used from a built-in copy, so it works without copying anything.

NOT included yet: the trade screen, right-clicking a villager, and the item icons
(see the note printed at the end).
"""
import shutil
import sys
from pathlib import Path

DIR = Path("src/entities/mobs/passive/villager")
F_TRADES = DIR / "VillagerTrades.hpp"
F_VILLAGER_CPP = DIR / "Villager.cpp"
F_VILLAGER_HPP = DIR / "Villager.hpp"
F_INV_HPP = Path("src/Inventory.hpp")
F_INV_CPP = Path("src/Inventory.cpp")
BAK = ".tradebak"
MARK = "VILLAGER-TRADES"

TRADES_HPP = r"""// VILLAGER-TRADES
#pragma once

#include "Inventory.hpp"
#include "entities/mobs/passive/villager/VillagerModel.hpp"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstddef>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <map>
#include <numeric>
#include <optional>
#include <random>
#include <sstream>
#include <string>
#include <system_error>
#include <utility>
#include <vector>

namespace villager_trades {

// ---- tiny JSON reader (the trade files are small) ------------------------------------------
struct Json {
    enum class Type { Null, Bool, Number, String, Array, Object };
    Type type{Type::Null};
    bool boolean{false};
    double number{0.0};
    std::string text;
    std::vector<Json> items;         // array elements, or object values
    std::vector<std::string> keys;   // object keys, same order as `items`

    const Json* find(const std::string& key) const {
        if (type != Type::Object) return nullptr;
        for (std::size_t i = 0; i < keys.size(); ++i) {
            if (keys[i] == key) return &items[i];
        }
        return nullptr;
    }
};

class JsonParser {
public:
    explicit JsonParser(const std::string& source) : src(source) {}

    bool parse(Json& out) {
        skipSpace();
        if (!value(out, 0)) return false;
        skipSpace();
        return pos == src.size();
    }

private:
    const std::string& src;
    std::size_t pos{0};

    void skipSpace() {
        while (pos < src.size() && std::isspace(static_cast<unsigned char>(src[pos]))) ++pos;
    }
    bool literal(const char* word) {
        const std::size_t length = std::char_traits<char>::length(word);
        if (src.compare(pos, length, word) != 0) return false;
        pos += length;
        return true;
    }
    bool value(Json& out, int depth) {
        if (depth > 32 || pos >= src.size()) return false;
        const char c = src[pos];
        if (c == '{') return readObject(out, depth);
        if (c == '[') return readArray(out, depth);
        if (c == '"') {
            out.type = Json::Type::String;
            return readString(out.text);
        }
        if (c == 't') {
            out.type = Json::Type::Bool;
            out.boolean = true;
            return literal("true");
        }
        if (c == 'f') {
            out.type = Json::Type::Bool;
            out.boolean = false;
            return literal("false");
        }
        if (c == 'n') {
            out.type = Json::Type::Null;
            return literal("null");
        }
        return readNumber(out);
    }
    bool readNumber(Json& out) {
        const char* begin = src.c_str() + pos;
        char* end = nullptr;
        const double parsed = std::strtod(begin, &end);
        if (end == begin) return false;
        pos += static_cast<std::size_t>(end - begin);
        out.type = Json::Type::Number;
        out.number = parsed;
        return true;
    }
    bool readString(std::string& out) {
        ++pos;   // opening quote
        out.clear();
        while (pos < src.size()) {
            char c = src[pos++];
            if (c == '"') return true;
            if (c != '\\') {
                out.push_back(c);
                continue;
            }
            if (pos >= src.size()) return false;
            c = src[pos++];
            switch (c) {
                case 'n': out.push_back('\n'); break;
                case 't': out.push_back('\t'); break;
                case 'r': out.push_back('\r'); break;
                case 'b': out.push_back('\b'); break;
                case 'f': out.push_back('\f'); break;
                case 'u':
                    if (pos + 4 > src.size()) return false;
                    pos += 4;
                    out.push_back('?');
                    break;
                default: out.push_back(c); break;   // \" \\ \/
            }
        }
        return false;
    }
    bool readArray(Json& out, int depth) {
        out.type = Json::Type::Array;
        ++pos;
        skipSpace();
        if (pos < src.size() && src[pos] == ']') {
            ++pos;
            return true;
        }
        while (true) {
            skipSpace();
            Json item;
            if (!value(item, depth + 1)) return false;
            out.items.push_back(std::move(item));
            skipSpace();
            if (pos >= src.size()) return false;
            if (src[pos] == ',') {
                ++pos;
                continue;
            }
            if (src[pos] == ']') {
                ++pos;
                return true;
            }
            return false;
        }
    }
    bool readObject(Json& out, int depth) {
        out.type = Json::Type::Object;
        ++pos;
        skipSpace();
        if (pos < src.size() && src[pos] == '}') {
            ++pos;
            return true;
        }
        while (true) {
            skipSpace();
            if (pos >= src.size() || src[pos] != '"') return false;
            std::string key;
            if (!readString(key)) return false;
            skipSpace();
            if (pos >= src.size() || src[pos] != ':') return false;
            ++pos;
            skipSpace();
            Json item;
            if (!value(item, depth + 1)) return false;
            out.keys.push_back(std::move(key));
            out.items.push_back(std::move(item));
            skipSpace();
            if (pos >= src.size()) return false;
            if (src[pos] == ',') {
                ++pos;
                continue;
            }
            if (src[pos] == '}') {
                ++pos;
                return true;
            }
            return false;
        }
    }
};

// ---- items ------------------------------------------------------------------------------
// Vanilla item id -> the game's CraftItem. Anything not listed makes a trade unavailable
// (so a villager never offers something the player cannot hold). Add lines as items arrive.
inline std::optional<CraftItem> craftItemForId(std::string id) {
    if (id.rfind("minecraft:", 0) == 0) id.erase(0, 10);
    static const std::map<std::string, CraftItem> table = {
        {"emerald", CraftItem::Emerald},
        {"beetroot", CraftItem::Beetroot},
        {"wheat", CraftItem::Wheat},
        {"carrot", CraftItem::Carrot},
        {"potato", CraftItem::Potato},
        {"baked_potato", CraftItem::BakedPotato},
        {"bread", CraftItem::Bread},
        {"apple", CraftItem::Apple},
        {"melon_slice", CraftItem::MelonSlice},
        {"golden_carrot", CraftItem::GoldenCarrot},
        {"sweet_berries", CraftItem::SweetBerries},
        {"dried_kelp", CraftItem::DriedKelp},
        {"coal", CraftItem::Coal},
        {"iron_ingot", CraftItem::IronIngot},
        {"gold_ingot", CraftItem::GoldIngot},
        {"diamond", CraftItem::Diamond},
        {"stick", CraftItem::Stick},
        {"string", CraftItem::String},
        {"flint", CraftItem::Flint},
        {"feather", CraftItem::Feather},
        {"leather", CraftItem::Leather},
        {"paper", CraftItem::Paper},
        {"book", CraftItem::Book},
        {"ink_sac", CraftItem::InkSac},
        {"clay_ball", CraftItem::ClayBall},
        {"brick", CraftItem::Brick},
        {"rabbit_foot", CraftItem::RabbitFoot},
        {"rotten_flesh", CraftItem::RottenFlesh},
        {"lapis_lazuli", CraftItem::LapisLazuli},
        {"redstone", CraftItem::RedstoneDust},
        {"glowstone_dust", CraftItem::GlowstoneDust},
        {"ender_pearl", CraftItem::EnderPearl},
        {"turtle_scute", CraftItem::TurtleScute},
        {"compass", CraftItem::Compass},
        {"gunpowder", CraftItem::Gunpowder},
        {"slime_ball", CraftItem::SlimeBall},
        {"nautilus_shell", CraftItem::NautilusShell},
        {"porkchop", CraftItem::RawPorkchop},
        {"cooked_porkchop", CraftItem::CookedPorkchop},
        {"chicken", CraftItem::RawChicken},
        {"cooked_chicken", CraftItem::CookedChicken},
        {"rabbit", CraftItem::RawRabbit},
        {"beef", CraftItem::RawBeef},
        {"mutton", CraftItem::RawMutton},
        {"cod", CraftItem::RawCod},
        {"salmon", CraftItem::RawSalmon},
        {"cooked_cod", CraftItem::CookedCod},
        {"cooked_salmon", CraftItem::CookedSalmon},
        {"tropical_fish", CraftItem::TropicalFish},
        {"pufferfish", CraftItem::Pufferfish},
        {"arrow", CraftItem::Arrow},
        {"bow", CraftItem::Bow},
        {"saddle", CraftItem::Saddle},
    };
    const auto found = table.find(id);
    if (found == table.end()) return std::nullopt;
    return found->second;
}

struct TradeStack {
    CraftItem item{CraftItem::None};
    int count{1};
};

struct TradeOffer {
    TradeStack wants;
    TradeStack additionalWants;   // item == None: not used
    TradeStack gives;
    int maxUses{4};
    int uses{0};
    int xp{1};
    float reputationDiscount{0.0f};
    std::string source;           // file name, for messages

    bool soldOut() const { return uses >= maxUses; }
};

inline bool parseStack(const Json* node, TradeStack& out, std::string& why) {
    if (node == nullptr || node->type != Json::Type::Object) {
        why = "missing item";
        return false;
    }
    const Json* id = node->find("id");
    if (id == nullptr || id->type != Json::Type::String) {
        why = "item without id";
        return false;
    }
    if (node->find("components") != nullptr || node->find("functions") != nullptr) {
        why = "item with components/functions (" + id->text + ")";
        return false;
    }
    const std::optional<CraftItem> item = craftItemForId(id->text);
    if (!item) {
        why = "unsupported item " + id->text;
        return false;
    }
    const Json* count = node->find("count");
    out.item = *item;
    out.count = (count != nullptr && count->type == Json::Type::Number)
        ? std::max(1, static_cast<int>(count->number)) : 1;
    return true;
}

inline bool parseOffer(const std::string& text, const std::string& source, TradeOffer& out,
                       std::string& why) {
    Json root;
    JsonParser parser(text);
    if (!parser.parse(root) || root.type != Json::Type::Object) {
        why = "invalid json";
        return false;
    }
    TradeOffer offer;
    offer.source = source;
    if (!parseStack(root.find("wants"), offer.wants, why)) return false;
    if (const Json* extra = root.find("additional_wants")) {
        if (!parseStack(extra, offer.additionalWants, why)) return false;
    }
    if (!parseStack(root.find("gives"), offer.gives, why)) return false;
    const auto number = [&root](const char* key, double fallback) {
        const Json* node = root.find(key);
        return (node != nullptr && node->type == Json::Type::Number) ? node->number : fallback;
    };
    offer.maxUses = std::max(1, static_cast<int>(number("max_uses", 4.0)));
    offer.xp = std::max(0, static_cast<int>(number("xp", 1.0)));
    offer.reputationDiscount = static_cast<float>(number("reputation_discount", 0.0));
    out = offer;
    return true;
}

// ---- trade library ----------------------------------------------------------------------
struct BuiltinTrade {
    const char* name;
    const char* json;
};

// Copy of the vanilla farmer level-1 files, used when the data folder is not there.
inline const std::vector<BuiltinTrade>& builtinTrades(VillagerModel::Profession profession,
                                                      int level) {
    static const std::vector<BuiltinTrade> farmerLevel1 = {
        {"beetroot_emerald.json",
         R"json({"gives":{"id":"minecraft:emerald"},"max_uses":16,"reputation_discount":0.05,"wants":{"count":15,"id":"minecraft:beetroot"},"xp":2})json"},
        {"carrot_emerald.json",
         R"json({"gives":{"id":"minecraft:emerald"},"max_uses":16,"reputation_discount":0.05,"wants":{"count":22,"id":"minecraft:carrot"},"xp":2})json"},
        {"emerald_bread.json",
         R"json({"gives":{"count":6,"id":"minecraft:bread"},"max_uses":16,"reputation_discount":0.05,"wants":{"id":"minecraft:emerald"}})json"},
        {"potato_emerald.json",
         R"json({"gives":{"id":"minecraft:emerald"},"max_uses":16,"reputation_discount":0.05,"wants":{"count":26,"id":"minecraft:potato"},"xp":2})json"},
        {"wheat_emerald.json",
         R"json({"gives":{"id":"minecraft:emerald"},"max_uses":16,"reputation_discount":0.05,"wants":{"count":20,"id":"minecraft:wheat"},"xp":2})json"},
    };
    static const std::vector<BuiltinTrade> none;
    return (profession == VillagerModel::Profession::Farmer && level == 1) ? farmerLevel1 : none;
}

class TradeLibrary {
public:
    static TradeLibrary& instance() {
        static TradeLibrary library;
        return library;
    }
    // assets/data/minecraft/villager_trade/<profession>/<level>/*.json
    static std::filesystem::path& root() {
        static std::filesystem::path path = "assets/data/minecraft/villager_trade";
        return path;
    }
    // Every usable offer of a profession at a level (parsed once, then cached).
    const std::vector<TradeOffer>& pool(VillagerModel::Profession profession, int level) {
        const auto key = std::make_pair(static_cast<int>(profession), level);
        const auto found = cache.find(key);
        if (found != cache.end()) return found->second;
        return cache.emplace(key, load(profession, level)).first->second;
    }
    void clearCache() { cache.clear(); }

private:
    std::map<std::pair<int, int>, std::vector<TradeOffer>> cache;

    static std::vector<TradeOffer> load(VillagerModel::Profession profession, int level) {
        std::vector<TradeOffer> offers;
        const std::string name = VillagerModel::professionName(profession);
        if (name.empty()) return offers;

        std::vector<std::pair<std::string, std::string>> sources;   // file name, json text
        std::error_code error;
        const std::filesystem::path dir = root() / name / std::to_string(level);
        if (std::filesystem::is_directory(dir, error)) {
            std::vector<std::filesystem::path> files;
            for (const auto& entry : std::filesystem::directory_iterator(dir, error)) {
                if (entry.is_regular_file(error) && entry.path().extension() == ".json") {
                    files.push_back(entry.path());
                }
            }
            std::sort(files.begin(), files.end());
            for (const auto& file : files) {
                std::ifstream input(file);
                std::stringstream buffer;
                buffer << input.rdbuf();
                sources.emplace_back(file.filename().string(), buffer.str());
            }
        } else {
            for (const BuiltinTrade& trade : builtinTrades(profession, level)) {
                sources.emplace_back(trade.name, trade.json);
            }
        }
        for (const auto& [file, text] : sources) {
            TradeOffer offer;
            std::string why;
            if (parseOffer(text, file, offer, why)) {
                offers.push_back(offer);
            } else {
                std::cerr << "Villager trades: skipped " << name << "/" << level << "/" << file
                          << ": " << why << "\n";
            }
        }
        return offers;
    }
};

// ---- one villager's trading state ---------------------------------------------------------
inline std::mt19937& globalRng() {
    static std::mt19937 rng{std::random_device{}()};
    return rng;
}

struct TradeResult {
    enum class Status { Ok, NoSuchOffer, SoldOut, NotEnoughItems, NoRoom };
    Status status{Status::NoSuchOffer};
    bool leveledUp{false};
    int level{1};
    bool ok() const { return status == Status::Ok; }
};

class TraderState {
public:
    static constexpr int MaxLevel = 5;
    static constexpr int OffersPerLevel = 2;
    static constexpr float RestockSeconds = 600.0f;

    int level{1};
    int xp{0};
    std::vector<TradeOffer> offers;

    // XP needed to leave `forLevel` (VillagerData.getMaxXpPerLevel): 10, 70, 150, 250.
    static int xpToLevelUp(int forLevel) {
        static const int thresholds[] = {0, 10, 70, 150, 250};
        return (forLevel >= 1 && forLevel < MaxLevel) ? thresholds[forLevel] : 0;
    }

    // Price after reputation: vanilla subtracts floor(reputation * price multiplier).
    static int priceFor(int baseCount, float reputationDiscount, int reputation) {
        const int discount = static_cast<int>(std::floor(static_cast<float>(reputation)
                                                         * reputationDiscount));
        return std::clamp(baseCount - discount, 1, Inventory::MaximumStackSize);
    }

    // A new job: forget everything and get the level-1 offers.
    void assign(VillagerModel::Profession newProfession, std::mt19937& rng = globalRng()) {
        profession = newProfession;
        level = 1;
        xp = 0;
        restockTimer = 0.0f;
        offers.clear();
        if (profession != VillagerModel::Profession::None) addOffersForLevel(1, rng);
    }

    VillagerModel::Profession job() const { return profession; }
    bool canTrade() const { return !offers.empty(); }

    TradeResult trade(std::size_t index, Inventory& inventory, int reputation = 0,
                      std::mt19937& rng = globalRng()) {
        using Status = TradeResult::Status;
        TradeResult result;
        result.level = level;
        if (index >= offers.size()) return result;
        TradeOffer& offer = offers[index];
        if (offer.soldOut()) {
            result.status = Status::SoldOut;
            return result;
        }
        const int price = priceFor(offer.wants.count, offer.reputationDiscount, reputation);
        const bool hasExtra = offer.additionalWants.item != CraftItem::None;
        if (inventory.count(offer.wants.item) < price
            || (hasExtra && inventory.count(offer.additionalWants.item)
                    < offer.additionalWants.count)) {
            result.status = Status::NotEnoughItems;
            return result;
        }
        // Work on a copy so a failed trade changes nothing.
        Inventory trial = inventory;
        trial.remove(offer.wants.item, price);
        if (hasExtra) trial.remove(offer.additionalWants.item, offer.additionalWants.count);
        if (trial.add(offer.gives.item, offer.gives.count) != 0) {
            result.status = Status::NoRoom;
            return result;
        }
        inventory = trial;

        ++offer.uses;
        xp += offer.xp;
        while (level < MaxLevel && xp >= xpToLevelUp(level)) {
            ++level;
            addOffersForLevel(level, rng);
            result.leveledUp = true;
        }
        result.level = level;
        result.status = Status::Ok;
        return result;
    }

    void restock() {
        for (TradeOffer& offer : offers) offer.uses = 0;
        restockTimer = 0.0f;
    }

    void tick(float deltaTime) {
        if (offers.empty()) return;
        restockTimer += deltaTime;
        if (restockTimer >= RestockSeconds) restock();
    }

private:
    VillagerModel::Profession profession{VillagerModel::Profession::None};
    float restockTimer{0.0f};

    void addOffersForLevel(int forLevel, std::mt19937& rng) {
        const std::vector<TradeOffer>& pool = TradeLibrary::instance().pool(profession, forLevel);
        std::vector<std::size_t> order(pool.size());
        std::iota(order.begin(), order.end(), std::size_t{0});
        std::shuffle(order.begin(), order.end(), rng);
        int added = 0;
        for (const std::size_t index : order) {
            if (added >= OffersPerLevel) break;
            offers.push_back(pool[index]);   // a copy: uses start at 0, the cache stays clean
            ++added;
        }
    }
};

}  // namespace villager_trades
"""


def rep(text: str, old: str, new: str, what: str) -> str:
    if text.count(old) != 1:
        raise SystemExit(f"[{what}] expected text not found exactly once - were the previous "
                         "scripts applied and the files left unchanged?")
    return text.replace(old, new, 1)


def patch_inventory_hpp(t: str) -> str:
    return rep(t, "    EnderPearl = 206,   // REDSTONE_ENDER_PEARL\n    Count = 207\n};",
               "    EnderPearl = 206,   // REDSTONE_ENDER_PEARL\n"
               "    // VILLAGER_TRADES: appended to preserve saved item IDs.\n"
               "    Emerald = 207,\n"
               "    Beetroot = 208,\n"
               "    Count = 209\n};", "Inventory.hpp enum")


def patch_inventory_cpp(t: str) -> str:
    old = '    case CraftItem::EnderPearl: return "Ender Pearl";   // REDSTONE_ENDER_PEARL\n'
    return rep(t, old, old
               + '    case CraftItem::Emerald: return "Emerald";   // VILLAGER_TRADES\n'
               + '    case CraftItem::Beetroot: return "Beetroot";   // VILLAGER_TRADES\n',
               "Inventory.cpp names")


def patch_villager_hpp(t: str) -> str:
    t = rep(t, '#include "entities/mobs/passive/villager/VillagerModel.hpp"\n',
            '#include "entities/mobs/passive/villager/VillagerModel.hpp"\n'
            '#include "entities/mobs/passive/villager/VillagerTrades.hpp"\n', "hpp include")
    t = rep(t, """    void setProfession(VillagerModel::Profession value) {
        if (!isBabyFlag) professionValue = value;
    }
""", """    void setProfession(VillagerModel::Profession value) {
        if (isBabyFlag || value == professionValue) return;
        professionValue = value;
        traderState.assign(value);   // a new job comes with fresh level-1 offers
    }
""", "hpp setProfession")
    t = rep(t, "    const std::array<int, 4>& cropPockets() const { return cropPocketsValue; }\n",
            "    const std::array<int, 4>& cropPockets() const { return cropPocketsValue; }\n"
            "    // Offers, xp and level (see VillagerTrades.hpp).\n"
            "    villager_trades::TraderState& trader() { return traderState; }\n"
            "    const villager_trades::TraderState& trader() const { return traderState; }\n",
            "hpp accessors")
    return rep(t, "    std::array<int, 4> cropPocketsValue{};\n",
               "    std::array<int, 4> cropPocketsValue{};\n"
               "    villager_trades::TraderState traderState;\n", "hpp member")


def patch_villager_cpp(t: str) -> str:
    t = rep(t, "    registerGoals();\n}\n", "    traderState.assign(professionValue);   // spawned with a job: offers from the start\n"
            "    registerGoals();\n}\n", "cpp ctor")
    return rep(t, "void Villager::afterPhysics(float deltaTime) {\n",
               "void Villager::afterPhysics(float deltaTime) {\n"
               "    traderState.tick(deltaTime);   // restock\n", "cpp afterPhysics")


EDITS = (
    (F_INV_HPP, patch_inventory_hpp),
    (F_INV_CPP, patch_inventory_cpp),
    (F_VILLAGER_HPP, patch_villager_hpp),
    (F_VILLAGER_CPP, patch_villager_cpp),
)


def read(path: Path):
    raw = path.read_bytes().decode("utf-8")
    return raw.replace("\r\n", "\n"), "\r\n" in raw


def write(path: Path, text: str, crlf: bool):
    path.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))


def revert():
    for f, _ in EDITS:
        bak = f.with_suffix(f.suffix + BAK)
        if bak.exists():
            shutil.copy2(bak, f)
            print(f"restored {f}")
        else:
            print(f"no backup for {f}")
    if F_TRADES.exists() and MARK in F_TRADES.read_text(encoding="utf-8"):
        F_TRADES.unlink()
        print(f"removed {F_TRADES}")


def main():
    if "--revert" in sys.argv:
        return revert()
    for f, _ in EDITS:
        if not f.exists():
            raise SystemExit(f"{f} not found - run from the project root")
    if "AcquireJobGoal" not in F_VILLAGER_CPP.read_text(encoding="utf-8"):
        raise SystemExit("Run the three previous scripts first (model_fix, profession, farmer).")
    if F_TRADES.exists():
        if MARK in F_TRADES.read_text(encoding="utf-8"):
            return print("already patched")
        raise SystemExit(f"{F_TRADES} already exists and is not ours - not overwriting")

    patched = {}
    for f, fn in EDITS:                       # everything in memory first
        text, crlf = read(f)
        patched[f] = (fn(text), crlf)
    for f, (text, crlf) in patched.items():   # write only if every patch succeeded
        bak = f.with_suffix(f.suffix + BAK)
        if not bak.exists():
            shutil.copy2(f, bak)
        write(f, text, crlf)
        print(f"patched {f}")
    write(F_TRADES, TRADES_HPP, patched[F_VILLAGER_CPP][1])
    print(f"created {F_TRADES}")
    print("""
Next steps (not done by this script):
  * Icons: add assets/textures/items/emerald.png and beetroot.png (vanilla item textures)
    and map CraftItem::Emerald / Beetroot where the other items are mapped to icons
    (src/InventoryUI.cpp and/or the texture atlas). If the build fails on an array size or
    a static_assert about CraftItem::Count, that table is the place.
  * Optional: copy the villager_trade folder to assets/data/minecraft/villager_trade/
    (farmer/1/*.json ...). Without it the built-in farmer level-1 trades are used.
  * The trade screen and right-click on a villager come next.""")


if __name__ == "__main__":
    main()
