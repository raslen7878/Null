// VILLAGER-TRADES
#pragma once
#include "entities/mobs/passive/villager/VillagerClock.hpp"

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
    std::vector<Json> items;       // array elements, or object values
    std::vector<std::string> keys; // object keys, same order as `items`

    const Json* find(const std::string& key) const {
        if (type != Type::Object)
            return nullptr;
        for (std::size_t i = 0; i < keys.size(); ++i) {
            if (keys[i] == key)
                return &items[i];
        }
        return nullptr;
    }
};

class JsonParser {
  public:
    explicit JsonParser(const std::string& source) : src(source) {}

    bool parse(Json& out) {
        skipSpace();
        if (!value(out, 0))
            return false;
        skipSpace();
        return pos == src.size();
    }

  private:
    const std::string& src;
    std::size_t pos{0};

    void skipSpace() {
        while (pos < src.size() && std::isspace(static_cast<unsigned char>(src[pos])))
            ++pos;
    }
    bool literal(const char* word) {
        const std::size_t length = std::char_traits<char>::length(word);
        if (src.compare(pos, length, word) != 0)
            return false;
        pos += length;
        return true;
    }
    bool value(Json& out, int depth) {
        if (depth > 32 || pos >= src.size())
            return false;
        const char c = src[pos];
        if (c == '{')
            return readObject(out, depth);
        if (c == '[')
            return readArray(out, depth);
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
        if (end == begin)
            return false;
        pos += static_cast<std::size_t>(end - begin);
        out.type = Json::Type::Number;
        out.number = parsed;
        return true;
    }
    bool readString(std::string& out) {
        ++pos; // opening quote
        out.clear();
        while (pos < src.size()) {
            char c = src[pos++];
            if (c == '"')
                return true;
            if (c != '\\') {
                out.push_back(c);
                continue;
            }
            if (pos >= src.size())
                return false;
            c = src[pos++];
            switch (c) {
            case 'n':
                out.push_back('\n');
                break;
            case 't':
                out.push_back('\t');
                break;
            case 'r':
                out.push_back('\r');
                break;
            case 'b':
                out.push_back('\b');
                break;
            case 'f':
                out.push_back('\f');
                break;
            case 'u':
                if (pos + 4 > src.size())
                    return false;
                pos += 4;
                out.push_back('?');
                break;
            default:
                out.push_back(c);
                break; // \" \\ \/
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
            if (!value(item, depth + 1))
                return false;
            out.items.push_back(std::move(item));
            skipSpace();
            if (pos >= src.size())
                return false;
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
            if (pos >= src.size() || src[pos] != '"')
                return false;
            std::string key;
            if (!readString(key))
                return false;
            skipSpace();
            if (pos >= src.size() || src[pos] != ':')
                return false;
            ++pos;
            skipSpace();
            Json item;
            if (!value(item, depth + 1))
                return false;
            out.keys.push_back(std::move(key));
            out.items.push_back(std::move(item));
            skipSpace();
            if (pos >= src.size())
                return false;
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
    if (id.rfind("minecraft:", 0) == 0)
        id.erase(0, 10);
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
        {"oak_boat", CraftItem::OakBoat},
        {"glass_bottle", CraftItem::EmptyGlassBottle},
        {"rabbit_hide", CraftItem::RabbitHide},
        {"pumpkin_pie", CraftItem::PumpkinPie},
        {"rabbit_stew", CraftItem::RabbitStew},
        {"clock", CraftItem::Clock},
        {"enchanted_book", CraftItem::EnchantedBook},
        {"black_wool", CraftItem::BlackWool},
        {"brown_wool", CraftItem::BrownWool},
        {"gray_wool", CraftItem::GrayWool},
        {"white_wool", CraftItem::WhiteWool},
        {"shield", CraftItem::Shield},
        {"lava_bucket", CraftItem::LavaBucket},
        {"nether_wart", CraftItem::NetherWart},
        {"cookie", CraftItem::Cookie},
        {"glistering_melon_slice", CraftItem::GlisteringMelonSlice},
        {"cod_bucket", CraftItem::CodBucket},
        {"leather_horse_armor", CraftItem::HorseArmorLeather},
        {"quartz", CraftItem::Quartz},
        {"white_bed", CraftItem::WhiteBed},
        {"white_dye", CraftItem::WhiteDye},
        {"orange_wool", CraftItem::OrangeWool},
        {"orange_bed", CraftItem::OrangeBed},
        {"orange_dye", CraftItem::OrangeDye},
        {"magenta_wool", CraftItem::MagentaWool},
        {"magenta_bed", CraftItem::MagentaBed},
        {"magenta_dye", CraftItem::MagentaDye},
        {"light_blue_wool", CraftItem::LightBlueWool},
        {"light_blue_bed", CraftItem::LightBlueBed},
        {"light_blue_dye", CraftItem::LightBlueDye},
        {"yellow_wool", CraftItem::YellowWool},
        {"yellow_bed", CraftItem::YellowBed},
        {"yellow_dye", CraftItem::YellowDye},
        {"lime_wool", CraftItem::LimeWool},
        {"lime_bed", CraftItem::LimeBed},
        {"lime_dye", CraftItem::LimeDye},
        {"pink_wool", CraftItem::PinkWool},
        {"pink_bed", CraftItem::PinkBed},
        {"pink_dye", CraftItem::PinkDye},
        {"gray_bed", CraftItem::GrayBed},
        {"gray_dye", CraftItem::GrayDye},
        {"light_gray_wool", CraftItem::LightGrayWool},
        {"light_gray_bed", CraftItem::LightGrayBed},
        {"light_gray_dye", CraftItem::LightGrayDye},
        {"cyan_wool", CraftItem::CyanWool},
        {"cyan_bed", CraftItem::CyanBed},
        {"cyan_dye", CraftItem::CyanDye},
        {"purple_wool", CraftItem::PurpleWool},
        {"purple_bed", CraftItem::PurpleBed},
        {"purple_dye", CraftItem::PurpleDye},
        {"blue_wool", CraftItem::BlueWool},
        {"blue_bed", CraftItem::BlueBed},
        {"blue_dye", CraftItem::BlueDye},
        {"brown_bed", CraftItem::BrownBed},
        {"brown_dye", CraftItem::BrownDye},
        {"green_wool", CraftItem::GreenWool},
        {"green_bed", CraftItem::GreenBed},
        {"green_dye", CraftItem::GreenDye},
        {"red_wool", CraftItem::RedWool},
        {"red_bed", CraftItem::RedBed},
        {"red_dye", CraftItem::RedDye},
        {"black_bed", CraftItem::BlackBed},
        {"black_dye", CraftItem::BlackDye},
    };
    const auto found = table.find(id);
    if (found == table.end())
        return std::nullopt;
    return found->second;
}

struct TradeStack {
    CraftItem item{CraftItem::None};
    int count{1};
    ArmorType armor{ArmorType::None}; // armor pieces: only in "gives"
    ToolType tool{ToolType::None};    // tools: only in "gives"
    int unbreaking{0};
    int efficiency{0};
    bool mending{false};
    EnchantmentLevels enchantments{};
    Block block{Block::Air}; // placeable blocks, on both sides of a trade

    bool present() const {
        return item != CraftItem::None || block != Block::Air || armor != ArmorType::None ||
               tool != ToolType::None;
    }
};

inline std::optional<Block> blockForId(std::string id) {
    if (id.rfind("minecraft:", 0) == 0)
        id.erase(0, 10);
    static const std::map<std::string, Block> table = {
        {"bookshelf", Block::Bookshelf},
        {"glass", Block::Glass},
        {"glass_pane", Block::GlassPane},
        {"glowstone", Block::glowstone},
        {"lantern", Block::Lantern},
        {"stone", Block::Stone},
        {"granite", Block::Granite},
        {"andesite", Block::Andesite},
        {"diorite", Block::Diorite},
        {"polished_andesite", Block::PolishedAndesite},
        {"polished_diorite", Block::PolishedDiorite},
        {"polished_granite", Block::PolishedGranite},
        {"chiseled_stone_bricks", Block::ChiseledStoneBricks},
        {"dripstone_block", Block::DripstoneBlock},
        {"terracotta", Block::Terracotta},
        {"quartz_block", Block::QuartzBlock},
        {"gravel", Block::Gravel},
        {"pumpkin", Block::Pumpkin},
        {"melon", Block::Melon},
        {"dried_kelp_block", Block::DriedKelpBlock},
        {"red_candle", Block::RedCandle},
        {"yellow_candle", Block::YellowCandle},
        {"white_terracotta", Block::WhiteTerracotta},
        {"white_glazed_terracotta", Block::WhiteGlazedTerracotta},
        {"white_carpet", Block::WhiteCarpet},
        {"orange_terracotta", Block::OrangeTerracotta},
        {"orange_glazed_terracotta", Block::OrangeGlazedTerracotta},
        {"orange_carpet", Block::OrangeCarpet},
        {"magenta_terracotta", Block::MagentaTerracotta},
        {"bell", bellBlock(BellFloor, 0)},
        {"white_banner", bannerBlock(0)},
        {"orange_banner", bannerBlock(1)},
        {"magenta_banner", bannerBlock(2)},
        {"light_blue_banner", bannerBlock(3)},
        {"yellow_banner", bannerBlock(4)},
        {"lime_banner", bannerBlock(5)},
        {"pink_banner", bannerBlock(6)},
        {"gray_banner", bannerBlock(7)},
        {"light_gray_banner", bannerBlock(8)},
        {"cyan_banner", bannerBlock(9)},
        {"purple_banner", bannerBlock(10)},
        {"blue_banner", bannerBlock(11)},
        {"brown_banner", bannerBlock(12)},
        {"green_banner", bannerBlock(13)},
        {"red_banner", bannerBlock(14)},
        {"black_banner", bannerBlock(15)},
        {"magenta_glazed_terracotta", Block::MagentaGlazedTerracotta},
        {"magenta_carpet", Block::MagentaCarpet},
        {"light_blue_terracotta", Block::LightBlueTerracotta},
        {"light_blue_glazed_terracotta", Block::LightBlueGlazedTerracotta},
        {"light_blue_carpet", Block::LightBlueCarpet},
        {"yellow_terracotta", Block::YellowTerracotta},
        {"yellow_glazed_terracotta", Block::YellowGlazedTerracotta},
        {"yellow_carpet", Block::YellowCarpet},
        {"lime_terracotta", Block::LimeTerracotta},
        {"lime_glazed_terracotta", Block::LimeGlazedTerracotta},
        {"lime_carpet", Block::LimeCarpet},
        {"pink_terracotta", Block::PinkTerracotta},
        {"pink_glazed_terracotta", Block::PinkGlazedTerracotta},
        {"pink_carpet", Block::PinkCarpet},
        {"gray_terracotta", Block::GrayTerracotta},
        {"gray_glazed_terracotta", Block::GrayGlazedTerracotta},
        {"gray_carpet", Block::GrayCarpet},
        {"light_gray_terracotta", Block::LightGrayTerracotta},
        {"light_gray_glazed_terracotta", Block::LightGrayGlazedTerracotta},
        {"light_gray_carpet", Block::LightGrayCarpet},
        {"cyan_terracotta", Block::CyanTerracotta},
        {"cyan_glazed_terracotta", Block::CyanGlazedTerracotta},
        {"cyan_carpet", Block::CyanCarpet},
        {"purple_terracotta", Block::PurpleTerracotta},
        {"purple_glazed_terracotta", Block::PurpleGlazedTerracotta},
        {"purple_carpet", Block::PurpleCarpet},
        {"blue_terracotta", Block::BlueTerracotta},
        {"blue_glazed_terracotta", Block::BlueGlazedTerracotta},
        {"blue_carpet", Block::BlueCarpet},
        {"brown_terracotta", Block::BrownTerracotta},
        {"brown_glazed_terracotta", Block::BrownGlazedTerracotta},
        {"brown_carpet", Block::BrownCarpet},
        {"green_terracotta", Block::GreenTerracotta},
        {"green_glazed_terracotta", Block::GreenGlazedTerracotta},
        {"green_carpet", Block::GreenCarpet},
        {"red_terracotta", Block::RedTerracotta},
        {"red_glazed_terracotta", Block::RedGlazedTerracotta},
        {"red_carpet", Block::RedCarpet},
        {"black_terracotta", Block::BlackTerracotta},
        {"black_glazed_terracotta", Block::BlackGlazedTerracotta},
        {"black_carpet", Block::BlackCarpet},
    };
    const auto found = table.find(id);
    if (found == table.end())
        return std::nullopt;
    return found->second;
};

inline std::optional<ToolType> toolForId(std::string id) {
    if (id.rfind("minecraft:", 0) == 0)
        id.erase(0, 10);
    static const std::map<std::string, ToolType> table = {
        {"wooden_pickaxe", ToolType::WoodenPickaxe},
        {"wooden_axe", ToolType::WoodenAxe},
        {"wooden_shovel", ToolType::WoodenShovel},
        {"wooden_hoe", ToolType::WoodenHoe},
        {"wooden_sword", ToolType::WoodenSword},
        {"stone_pickaxe", ToolType::StonePickaxe},
        {"stone_axe", ToolType::StoneAxe},
        {"stone_shovel", ToolType::StoneShovel},
        {"stone_hoe", ToolType::StoneHoe},
        {"stone_sword", ToolType::StoneSword},
        {"copper_pickaxe", ToolType::CopperPickaxe},
        {"copper_axe", ToolType::CopperAxe},
        {"copper_shovel", ToolType::CopperShovel},
        {"copper_hoe", ToolType::CopperHoe},
        {"copper_sword", ToolType::CopperSword},
        {"iron_pickaxe", ToolType::IronPickaxe},
        {"iron_axe", ToolType::IronAxe},
        {"iron_shovel", ToolType::IronShovel},
        {"iron_hoe", ToolType::IronHoe},
        {"iron_sword", ToolType::IronSword},
        {"golden_pickaxe", ToolType::GoldPickaxe},
        {"golden_axe", ToolType::GoldAxe},
        {"golden_shovel", ToolType::GoldShovel},
        {"golden_hoe", ToolType::GoldHoe},
        {"golden_sword", ToolType::GoldSword},
        {"diamond_pickaxe", ToolType::DiamondPickaxe},
        {"diamond_axe", ToolType::DiamondAxe},
        {"diamond_shovel", ToolType::DiamondShovel},
        {"diamond_hoe", ToolType::DiamondHoe},
        {"diamond_sword", ToolType::DiamondSword},
        {"netherite_pickaxe", ToolType::NetheritePickaxe},
        {"netherite_axe", ToolType::NetheriteAxe},
        {"netherite_shovel", ToolType::NetheriteShovel},
        {"netherite_hoe", ToolType::NetheriteHoe},
        {"netherite_sword", ToolType::NetheriteSword},
        {"shears", ToolType::Shears},
    };
    const auto found = table.find(id);
    if (found == table.end())
        return std::nullopt;
    return found->second;
}

inline std::optional<ArmorType> armorForId(std::string id) {
    if (id.rfind("minecraft:", 0) == 0)
        id.erase(0, 10);
    static const std::map<std::string, ArmorType> table = {
        {"iron_helmet", ArmorType::IronHelmet},
        {"iron_chestplate", ArmorType::IronChestplate},
        {"iron_leggings", ArmorType::IronLeggings},
        {"iron_boots", ArmorType::IronBoots},
        {"diamond_helmet", ArmorType::DiamondHelmet},
        {"diamond_chestplate", ArmorType::DiamondChestplate},
        {"diamond_leggings", ArmorType::DiamondLeggings},
        {"diamond_boots", ArmorType::DiamondBoots},
        {"leather_helmet", ArmorType::LeatherHelmet},
        {"leather_chestplate", ArmorType::LeatherChestplate},
        {"leather_leggings", ArmorType::LeatherLeggings},
        {"leather_boots", ArmorType::LeatherBoots},
        {"golden_helmet", ArmorType::GoldHelmet},
        {"golden_chestplate", ArmorType::GoldChestplate},
        {"golden_leggings", ArmorType::GoldLeggings},
        {"golden_boots", ArmorType::GoldBoots},
        {"chainmail_helmet", ArmorType::ChainmailHelmet},
        {"chainmail_chestplate", ArmorType::ChainmailChestplate},
        {"chainmail_leggings", ArmorType::ChainmailLeggings},
        {"chainmail_boots", ArmorType::ChainmailBoots},
    };
    const auto found = table.find(id);
    if (found == table.end())
        return std::nullopt;
    return found->second;
}

// The ItemStack a villager hands out.
inline ItemStack toStack(const TradeStack& trade) {
    ItemStack stack;
    if (trade.armor != ArmorType::None) {
        stack.armor = trade.armor;
        stack.durability = armorMaximumDurability(trade.armor);
        stack.count = 1;
    } else if (trade.tool != ToolType::None) {
        stack.tool = trade.tool;
        const ToolDefinition* definition = toolDefinition(trade.tool);
        stack.durability = definition != nullptr ? definition->maximumDurability : 1;
        stack.count = 1;
    } else {
        stack.type = trade.block;
        stack.craftItem = trade.item;
        stack.count = trade.count;
        if (trade.item == CraftItem::Bow)
            stack.durability = 384; // same as Inventory::addBow
    }
    stack.unbreakingLevel = static_cast<std::uint8_t>(trade.unbreaking);
    stack.efficiencyLevel = static_cast<std::uint8_t>(trade.efficiency);
    stack.extraEnchantments = trade.enchantments;
    stack.mending = trade.mending;
    return stack;
}

struct TradeOffer {
    TradeStack wants;
    TradeStack additionalWants; // item == None: not used
    TradeStack gives;
    int maxUses{4};
    int uses{0};
    int xp{1};
    float reputationDiscount{0.0f}; // the price multiplier of the trade file
    int demand{0};                  // grows when the offer is bought a lot
    std::string source; // file name, for messages
    int enchantMin{0};  // enchant_with_levels range, 0 = not enchanted
    int enchantMax{0};

    bool soldOut() const {
        return uses >= maxUses;
    }
};

inline bool parseStack(const Json* node, TradeStack& out, std::string& why,
                       bool allowArmor = false) {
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
    const std::optional<ArmorType> armor =
        allowArmor ? armorForId(id->text) : std::nullopt;
    const std::optional<ToolType> tool = allowArmor ? toolForId(id->text) : std::nullopt;
    const std::optional<Block> block = item ? std::nullopt : blockForId(id->text);
    if (!item && !block && !armor && !tool) {
        why = "unsupported item " + id->text;
        return false;
    }
    const Json* count = node->find("count");
    out.item = item.value_or(CraftItem::None);
    out.block = block.value_or(Block::Air);
    out.armor = armor.value_or(ArmorType::None);
    out.tool = tool.value_or(ToolType::None);
    out.count = (count != nullptr && count->type == Json::Type::Number)
                    ? std::max(1, static_cast<int>(count->number))
                    : 1;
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
    if (!parseStack(root.find("wants"), offer.wants, why))
        return false;
    if (const Json* extra = root.find("additional_wants")) {
        if (!parseStack(extra, offer.additionalWants, why))
            return false;
    }
    // enchantments are not supported yet: never sell the item plain at the enchanted price
    if (!parseStack(root.find("gives"), offer.gives, why, true))
        return false;
    if (offer.gives.item != CraftItem::EnchantedBook &&
        text.find("\"minecraft:enchant_") != std::string::npos) {
        // tools, armor and bows, with enchant_with_levels
        const Json* list = root.find("given_item_modifier");
        if (list != nullptr && (offer.gives.tool != ToolType::None ||
                                offer.gives.armor != ArmorType::None ||
                                offer.gives.item == CraftItem::Bow)) {
            for (const Json& modifier : list->items) {
                const Json* levels = modifier.find("levels");
                if (levels == nullptr)
                    continue;
                const Json* low = levels->find("min");
                const Json* high = levels->find("max");
                if (low == nullptr || high == nullptr)
                    continue;
                offer.enchantMin = std::max(1, static_cast<int>(low->number));
                offer.enchantMax = std::max(offer.enchantMin, static_cast<int>(high->number));
            }
        }
        if (offer.enchantMin == 0) {
            why = "unsupported enchanted result";
            return false;
        }
    }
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

// Rolls the enchantments of one dealt offer. Simpler than vanilla: a higher roll gives
// higher levels, and the roll is added to the price.
inline void rollEnchantments(TradeOffer& offer, std::mt19937& rng) {
    if (offer.gives.item == CraftItem::EnchantedBook) {
        // one random enchantment; the emerald price follows its level, like vanilla
        const auto roll = [&rng](int low, int high) {
            return std::uniform_int_distribution<int>(low, high)(rng);
        };
        TradeStack& book = offer.gives;
        const int extra = static_cast<int>(EnchantmentCount);
        const int pick = roll(0, extra + 2); // + Efficiency, Unbreaking, Mending
        int level = 1;
        if (pick < extra) {
            level = roll(1, EnchantmentMaximumLevels[static_cast<std::size_t>(pick)]);
            book.enchantments[static_cast<std::size_t>(pick)] = static_cast<std::uint8_t>(level);
        } else if (pick == extra) {
            level = book.efficiency = roll(1, 5);
        } else if (pick == extra + 1) {
            level = book.unbreaking = roll(1, 3);
        } else {
            book.mending = true;
        }
        offer.wants.count = std::min(2 + roll(0, 4 + level * 10) + 3 * level,
                                     Inventory::MaximumStackSize);
        return;
    }
    if (offer.enchantMin <= 0)
        return;
    const int power = std::uniform_int_distribution<int>(offer.enchantMin, offer.enchantMax)(rng);
    const auto chance = [&rng](int percent) {
        return std::uniform_int_distribution<int>(1, 100)(rng) <= percent;
    };
    TradeStack& gives = offer.gives;
    const auto set = [&gives](EnchantmentId id, int level) {
        const std::size_t index = enchantmentIndex(id);
        gives.enchantments[index] = static_cast<std::uint8_t>(
            std::min(level, static_cast<int>(EnchantmentMaximumLevels[index])));
    };
    const int main = 1 + power / 7; // 1..3 for levels 5..19
    if (chance(50))
        gives.unbreaking = std::min(3, 1 + power / 10);
    if (gives.armor != ArmorType::None) {
        set(EnchantmentId::Protection, main);
        if (isBoots(gives.armor) && chance(35))
            set(EnchantmentId::FeatherFalling, main);
    } else if (gives.item == CraftItem::Bow) {
        set(EnchantmentId::Power, main);
        if (chance(20))
            set(EnchantmentId::Punch, 1);
        if (chance(15))
            set(EnchantmentId::Flame, 1);
        if (chance(5))
            set(EnchantmentId::Infinity, 1);
    } else {
        const std::string name = toolDisplayName(gives.tool);
        if (name.find("Sword") != std::string::npos) {
            set(EnchantmentId::Sharpness, main);
            if (chance(25))
                set(EnchantmentId::Knockback, 1);
            if (chance(20))
                set(EnchantmentId::FireAspect, 1);
        } else {
            gives.efficiency = std::min(5, main);
            if (chance(20))
                set(EnchantmentId::Fortune, 1);
        }
    }
    offer.wants.count = std::min(offer.wants.count + power, Inventory::MaximumStackSize);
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
    // assets/data//villager_trade/<profession>/<level>/*.json
    static std::filesystem::path& root() {
        static std::filesystem::path path = "assets/data//villager_trade";
        return path;
    }
    // Every usable offer of a profession at a level (parsed once, then cached).
    const std::vector<TradeOffer>& pool(VillagerModel::Profession profession, int level) {
        const auto key = std::make_pair(static_cast<int>(profession), level);
        const auto found = cache.find(key);
        if (found != cache.end())
            return found->second;
        return cache.emplace(key, load(profession, level)).first->second;
    }
    void clearCache() {
        cache.clear();
    }

  private:
    std::map<std::pair<int, int>, std::vector<TradeOffer>> cache;

    static std::vector<TradeOffer> load(VillagerModel::Profession profession, int level) {
        std::vector<TradeOffer> offers;
        const std::string name = VillagerModel::professionName(profession);
        if (name.empty())
            return offers;

        std::vector<std::pair<std::string, std::string>> sources; // file name, json text
        std::error_code error;
        const std::filesystem::path dir = root() / name / std::to_string(level);
        if (std::filesystem::is_directory(dir, error)) {
            std::vector<std::filesystem::path> files;
            for (const auto& entry : std::filesystem::directory_iterator(dir, error)) {
                if (entry.is_regular_file(error) && entry.path().extension() == ".json" &&
                    entry.path().filename().string().front() != '_') { // _list, _all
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
    bool ok() const {
        return status == Status::Ok;
    }
};

class TraderState {
  public:
    static constexpr int MaxLevel = 5;
    static constexpr int OffersPerLevel = 2;
    // true: among the offers a villager is dealt there is always one that gives items
    // for emeralds (when the profession has one). false: purely random, like vanilla.
    static constexpr bool GuaranteeSellOffer = true;
    static constexpr float RestockSeconds = 600.0f;

    int level{1};
    int xp{0};
    std::vector<TradeOffer> offers;

    // XP needed to leave `forLevel` (VillagerData.getMaxXpPerLevel): 10, 70, 150, 250.
    static int xpToLevelUp(int forLevel) {
        static const int thresholds[] = {0, 10, 70, 150, 250};
        return (forLevel >= 1 && forLevel < MaxLevel) ? thresholds[forLevel] : 0;
    }

    // XP at the start of `forLevel` (VillagerData.getMinXpPerLevel): 0, 10, 70, 150.
    static int xpAtLevelStart(int forLevel) {
        static const int thresholds[] = {0, 10, 70, 150, 250};
        return (forLevel >= 1 && forLevel < MaxLevel) ? thresholds[forLevel - 1] : 0;
    }

    // Price after reputation: vanilla subtracts floor(reputation * price multiplier).
    static int priceFor(int baseCount, float reputationDiscount, int reputation, int demand = 0) {
        const int discount =
            static_cast<int>(std::floor(static_cast<float>(reputation) * reputationDiscount));
        const int extra = std::max(
            0, static_cast<int>(std::floor(static_cast<float>(baseCount * demand) *
                                           reputationDiscount)));
        return std::clamp(baseCount + extra - discount, 1, Inventory::MaximumStackSize);
    }

    // A new job: forget everything and get the level-1 offers.
    void assign(VillagerModel::Profession newProfession, std::mt19937& rng = globalRng()) {
        profession = newProfession;
        level = 1;
        xp = 0;
        restockTimer = 0.0f;
        offers.clear();
        if (profession != VillagerModel::Profession::None)
            addOffersForLevel(1, rng);
    }

    VillagerModel::Profession job() const {
        return profession;
    }
    bool canTrade() const {
        return !offers.empty();
    }

    TradeResult trade(std::size_t index, Inventory& inventory, int reputation = 0,
                      std::mt19937& rng = globalRng()) {
        using Status = TradeResult::Status;
        TradeResult result;
        result.level = level;
        if (index >= offers.size())
            return result;
        TradeOffer& offer = offers[index];
        if (offer.soldOut()) {
            result.status = Status::SoldOut;
            return result;
        }
        const int price = priceFor(offer.wants.count, offer.reputationDiscount,
                                   reputation + this->reputation, offer.demand);
        const bool hasExtra = offer.additionalWants.present();
        const auto owned = [&inventory](const TradeStack& stack) {
            return stack.block != Block::Air ? inventory.count(stack.block)
                                             : inventory.count(stack.item);
        };
        if (owned(offer.wants) < price ||
            (hasExtra &&
             owned(offer.additionalWants) < offer.additionalWants.count)) {
            result.status = Status::NotEnoughItems;
            return result;
        }
        // Work on a copy so a failed trade changes nothing.
        Inventory trial = inventory;
        const auto pay = [&trial](const TradeStack& stack, int count) {
            if (stack.block != Block::Air)
                trial.remove(stack.block, count);
            else
                trial.remove(stack.item, count);
        };
        pay(offer.wants, price);
        if (hasExtra)
            pay(offer.additionalWants, offer.additionalWants.count);
        const ItemStack reward = toStack(offer.gives);
        bool added = false;
        ItemStack moving = reward;
        if (reward.isArmor() || reward.isTool() || offer.gives.block != Block::Air ||
            offer.gives.item == CraftItem::Bow ||
            offer.gives.item == CraftItem::EnchantedBook)
            added = insertStack(trial, moving); // keeps the enchantments
        else
            added = trial.add(offer.gives.item, offer.gives.count) == 0;
        if (!added) {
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

    // Bookkeeping of one finished trade whose items the trading screen already moved.
    TradeResult recordTrade(std::size_t index, std::mt19937& rng = globalRng()) {
        TradeResult result;
        result.level = level;
        if (index >= offers.size()) return result;
        ++offers[index].uses;
        reputation = std::min(reputation + 2, 25);
        xp += offers[index].xp;
        while (level < MaxLevel && xp >= xpToLevelUp(level)) {
            ++level;
            addOffersForLevel(level, rng);
            result.leveledUp = true;
        }
        result.level = level;
        result.status = TradeResult::Status::Ok;
        return result;
    }

    // What the villager thinks of the player: trading raises it, hitting lowers it.
    int reputation{0};
    unsigned long lastRestockDay{0};
    int restocksToday{0};

    void restock() {
        // vanilla MerchantOffer.updateDemand
        for (TradeOffer& offer : offers)
            offer.demand = std::max(0, offer.demand + offer.uses - (offer.maxUses - offer.uses));
        for (TradeOffer& offer : offers)
            offer.uses = 0;
        restockTimer = 120.0f; // at least two minutes between restocks
        if (lastRestockDay != villager_clock::day) {
            lastRestockDay = villager_clock::day;
            restocksToday = 0;
        }
        ++restocksToday;
    }

    bool needsRestock() const {
        // twice a day at most, during work hours (vanilla)
        return restockTimer <= 0.0f && villager_clock::workHours() &&
               (lastRestockDay != villager_clock::day || restocksToday < 2) &&
               std::any_of(offers.begin(), offers.end(),
                           [](const TradeOffer& offer) { return offer.uses > 0; });
    }

    void tick(float deltaTime) {
        restockTimer = std::max(0.0f, restockTimer - deltaTime);
    }

  private:
    VillagerModel::Profession profession{VillagerModel::Profession::None};
    float restockTimer{0.0f};

    void addOffersForLevel(int forLevel, std::mt19937& rng) {
        const std::vector<TradeOffer>& pool = TradeLibrary::instance().pool(profession, forLevel);
        std::vector<std::size_t> order(pool.size());
        std::iota(order.begin(), order.end(), std::size_t{0});
        std::shuffle(order.begin(), order.end(), rng);
        std::vector<std::size_t> picked;
        for (const std::size_t index : order) {
            if (static_cast<int>(picked.size()) >= OffersPerLevel) break;
            picked.push_back(index);
        }
        if (GuaranteeSellOffer && !picked.empty()) {
            // at least one offer where the villager gives items for emeralds
            const auto isSell = [&pool](std::size_t index) {
                return pool[index].wants.item == CraftItem::Emerald;
            };
            if (std::none_of(picked.begin(), picked.end(), isSell)) {
                const auto sell = std::find_if(order.begin(), order.end(), isSell);
                if (sell != order.end()) picked.back() = *sell;
            }
        }
        for (const std::size_t index : picked) {
            offers.push_back(pool[index]);   // a copy: uses start at 0, the cache stays clean
            rollEnchantments(offers.back(), rng);
        }
    }
};

} // namespace villager_trades
