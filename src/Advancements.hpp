#pragma once
// ADVANCEMENTS: "first time" goals, checked from the inventory and kept in
// advancements.dat of the world (one unlocked id per line).
#include "Inventory.hpp"

#include <array>
#include <cstddef>
#include <deque>
#include <filesystem>
#include <fstream>
#include <set>
#include <string>

class Advancements {
  public:
    void load(const std::filesystem::path& world) {
        path = world / "advancements.dat";
        std::ifstream in(path);
        for (std::string id; in >> id;)
            unlocked.insert(id);
    }

    // Call every frame; the inventory is looked at twice a second.
    void update(const Inventory& inventory, float deltaTime) {
        if (showTime > 0.0f)
            showTime -= deltaTime;
        if (showTime <= 0.0f && !waiting.empty()) {
            current = waiting.front();
            waiting.pop_front();
            showTime = 4.0f;
        }
        checkTime -= deltaTime;
        if (checkTime > 0.0f)
            return;
        checkTime = 0.5f;

        const auto has = [&](CraftItem item) { return inventory.count(item) > 0; };
        bool stonePickaxe = false;
        for (std::size_t slot = 0; slot < Inventory::MainSlotCount + Inventory::HotbarSlotCount;
             ++slot) {
            const ItemStack& stack = inventory.slot(slot);
            stonePickaxe = stonePickaxe || (!stack.empty() && stack.tool == ToolType::StonePickaxe);
        }
        const auto wears = [&](ArmorSlot slot, ArmorType type) {
            return inventory.equippedArmor(slot).armor == type;
        };
        if (has(CraftItem::CraftingTable))
            unlock("crafting_table", "Benchmarking");
        if (stonePickaxe)
            unlock("stone_pickaxe", "Stone Age");
        if (has(CraftItem::IronIngot))
            unlock("iron", "Acquire Hardware");
        if (has(CraftItem::Diamond))
            unlock("diamond", "Diamonds!");
        if (has(CraftItem::AncientDebris))
            unlock("ancient_debris", "Hidden in the Depths");
        if (has(CraftItem::NetheriteIngot))
            unlock("netherite_ingot", "Serious Dedication");
        if (has(CraftItem::GlowInkSac))
            unlock("glow_ink", "Glow and Behold");
        if (wears(ArmorSlot::Helmet, ArmorType::NetheriteHelmet) &&
            wears(ArmorSlot::Chestplate, ArmorType::NetheriteChestplate) &&
            wears(ArmorSlot::Leggings, ArmorType::NetheriteLeggings) &&
            wears(ArmorSlot::Boots, ArmorType::NetheriteBoots))
            unlock("netherite_armor", "Cover Me in Debris");
    }

    // The name to show now, or nullptr.
    const char* toast() const {
        return showTime > 0.0f ? current.c_str() : nullptr;
    }

  private:
    void unlock(const char* id, const char* name) {
        if (!unlocked.insert(id).second)
            return;
        waiting.emplace_back(name);
        std::ofstream out(path, std::ios::app);
        out << id << '\n';
    }

    std::filesystem::path path;
    std::set<std::string> unlocked;
    std::deque<std::string> waiting;
    std::string current;
    float showTime{0.0f};
    float checkTime{1.0f};
};
