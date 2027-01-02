#!/usr/bin/env python3
"""Piglin bartering: give a Piglin a gold ingot (right click, or drop it next to it).
Run from the project root:   python3 apply_piglin_barter.py
"""
import re
import sys
from pathlib import Path

MARKER = "PIGLIN_BARTER"
H = "nether/entity/hostile/Piglin/NetherPiglin.hpp"
CPP = "nether/entity/hostile/Piglin/NetherPiglin.cpp"
GAME = "nether/NetherGame.cpp"

files = {}


def load(path):
    if path not in files:
        p = Path(path)
        if not p.exists():
            sys.exit(f"الملف غير موجود: {path} (شغّل السكربت من مجلد المشروع)")
        files[path] = [p.read_text(encoding="utf-8")] * 2  # [original, edited]
    return files[path][1]


def edit(path, pattern, make, what):
    text = load(path)
    m = re.search(pattern, text)
    if not m:
        sys.exit(f"لم أجد موضع التعديل ({what}) في {path} - لم يتغير أي ملف.")
    files[path][1] = text[:m.start()] + make(m) + text[m.end():]


def before(path, pattern, code, what):
    edit(path, pattern, lambda m: code + m.group(0), what)


def after(path, pattern, code, what):
    edit(path, pattern, lambda m: m.group(0) + code, what)


if MARKER in load(H):
    print("مطبّق من قبل، لا شيء للتغيير.")
    sys.exit(0)

# 1) The Piglin looks at the gold for a while, then owes a reward.
before(H, r"PiglinEvents takeEvents\(\);", r"""// PIGLIN_BARTER
    bool wantsBarter() const { return !isDying && !angered() && admireTimer <= 0.0f && !rewardDue; }
    void startAdmiring() { admireTimer = 6.0f; }
    bool takeBarterReward() {
        const bool due = rewardDue;
        rewardDue = false;
        return due;
    }
    """, "methods")
after(H, r"PiglinEvents events;", "\n    float admireTimer{0.0f}; // PIGLIN_BARTER\n"
      "    bool rewardDue{false};", "members")
before(CPP, r"[ \t]*// --- decide: hunt the player or wander", r"""    if (admireTimer > 0.0f) { // PIGLIN_BARTER: stand still and look at the ingot
        admireTimer -= dt;
        if (admireTimer <= 0.0f) rewardDue = true;
        velocityVector.x = 0.0f;
        velocityVector.z = 0.0f;
        const float ease = std::min(1.0f, 8.0f * dt);
        headYaw += (0.0f - headYaw) * ease;
        headPitch += (-0.55f - headPitch) * ease;
        attackTimer = 0.0f;
        hitPending = false;
        return;
    }

""", "admire")
after(CPP, r"angerTimer = AngerSeconds;", "\n    admireTimer = 0.0f; // PIGLIN_BARTER: a hit ends the deal",
      "hurt")

# 2) The game: right click with gold, or gold lying next to a Piglin.
before(GAME, r'#include "entities/NetherEntityManager\.hpp"',
       '#include "entity/hostile/Piglin/NetherPiglin.hpp" // PIGLIN_BARTER\n', "include")
before(GAME, r"[ \t]*// --- crimson hoglin spawner begin", r"""        if (link != nullptr && link->takeHeldGold && link->takeThrownGold && link->giveBarter) {
            // --- PIGLIN_BARTER -----------------------------------------------------
            static bool previousBarterButton = false;
            const bool barterButton = !inventoryOpen
                && glfwGetMouseButton(window, GLFW_MOUSE_BUTTON_RIGHT) == GLFW_PRESS;
            const bool clicked = barterButton && !previousBarterButton;
            previousBarterButton = barterButton;
            nether::NetherPiglin* aimed = nullptr;
            float aimedDistance = 3.4f;
            for (std::size_t i = 0; i < entities.size(); ++i) {
                auto* mob = entities.at(i);
                if (mob == nullptr || !mob->isAlive()
                    || mob->type() != nether::EntityType::Piglin) continue;
                auto* piglin = static_cast<nether::NetherPiglin*>(mob);
                const nether::Vec3 at = piglin->position();
                if (piglin->takeBarterReward()) {
                    const float dx = feet.x - at.x;
                    const float dz = feet.z - at.z;
                    const float length = std::max(0.001f, std::sqrt(dx * dx + dz * dz));
                    link->giveBarter(::Vec3{at.x, at.y + 1.3f, at.z},
                                     ::Vec3{dx / length, 0.0f, dz / length});
                }
                if (!piglin->wantsBarter()) continue;
                if (link->takeThrownGold(::Vec3{at.x, at.y, at.z})) {
                    piglin->startAdmiring();
                    continue;
                }
                // The nearest Piglin under the crosshair: walk the view ray to its body.
                for (float t = 0.0f; t < aimedDistance; t += 0.05f) {
                    const float x = eye.x + viewDirection.x * t;
                    const float y = eye.y + viewDirection.y * t;
                    const float z = eye.z + viewDirection.z * t;
                    if (std::abs(x - at.x) <= piglin->width() * 0.5f
                        && std::abs(z - at.z) <= piglin->width() * 0.5f
                        && y >= at.y && y <= at.y + piglin->height()) {
                        aimed = piglin;
                        aimedDistance = t;
                        break;
                    }
                }
            }
            if (clicked && aimed != nullptr && link->takeHeldGold()) aimed->startAdmiring();
        }

""", "barter loop")
after("nether/NetherGame.hpp", r"std::string saveDirectory;[^\n]*", r"""
    // PIGLIN_BARTER
    std::function<bool()> takeHeldGold;            // one gold ingot from the hand
    std::function<bool(::Vec3)> takeThrownGold;    // one gold ingot lying near this point
    std::function<void(::Vec3, ::Vec3)> giveBarter; // (from, towards the player)""", "NetherLink")

# 3) main.cpp: take the gold, throw the reward.
after("src/main.cpp", r"netherLink\.saveDirectory\s*=\s*worldDirectory\.string\(\);[^\n]*", r"""
                netherLink.takeHeldGold = [&]() { // PIGLIN_BARTER
                    const ItemStack& held = inventory.selectedStack();
                    if (!held.isCraftItem() || held.craftItem != CraftItem::GoldIngot)
                        return false;
                    return inventory.remove(
                        Inventory::MainSlotCount + inventory.selectedHotbar(), 1);
                };
                netherLink.takeThrownGold = [&](Vec3 at) {
                    return droppedItems.takeOneWith(
                        {at.x - 2.5f, at.y - 1.0f, at.z - 2.5f},
                        {at.x + 2.5f, at.y + 2.0f, at.z + 2.5f}, [](const ItemStack& item) {
                            return item.craftItem == CraftItem::GoldIngot;
                        });
                };
                netherLink.giveBarter = [&](Vec3 from, Vec3 towards) {
                    static std::mt19937 barterRandom{std::random_device{}()};
                    struct Barter {
                        CraftItem item; // None = the block
                        Block block;
                        int low, high, weight;
                    };
                    static const Barter table[] = {
                        {CraftItem::Quartz, Block::Air, 5, 12, 20},
                        {CraftItem::Leather, Block::Air, 2, 4, 40},
                        {CraftItem::String, Block::Air, 3, 9, 20},
                        {CraftItem::IronNugget, Block::Air, 10, 36, 10},
                        {CraftItem::Arrow, Block::Air, 6, 12, 40},
                        {CraftItem::EnderPearl, Block::Air, 2, 4, 10},
                        {CraftItem::FireResistancePotion, Block::Air, 1, 1, 8},
                        {CraftItem::SplashFireResistancePotion, Block::Air, 1, 1, 8},
                        {CraftItem::None, Block::Gravel, 8, 16, 40},
                        {CraftItem::None, Block::Blackstone, 8, 16, 40},
                        {CraftItem::None, Block::SouldSand, 2, 8, 40},
                        {CraftItem::None, Block::Obsidian, 1, 1, 40},
                        {CraftItem::None, Block::CryingObsidian, 1, 3, 40}};
                    int total = 0;
                    for (const Barter& barter : table)
                        total += barter.weight;
                    int roll = std::uniform_int_distribution<int>(0, total - 1)(barterRandom);
                    const Barter* chosen = &table[0];
                    for (const Barter& barter : table) {
                        if (roll < barter.weight) {
                            chosen = &barter;
                            break;
                        }
                        roll -= barter.weight;
                    }
                    const int count = std::uniform_int_distribution<int>(chosen->low,
                                                                         chosen->high)(barterRandom);
                    const Vec3 velocity{towards.x * 3.0f, 2.0f, towards.z * 3.0f};
                    const bool spawned =
                        chosen->item != CraftItem::None
                            ? droppedItems.spawnCraftStack(chosen->item, count, from, velocity,
                                                           false, 0.0f, 0.6f)
                            : droppedItems.spawnStack(chosen->block, count, from, velocity, false,
                                                      0.0f, 0.6f);
                    if (spawned)
                        droppedItems.markLastAsNether(true);
                };""", "barter callbacks")

for path, (original, edited) in files.items():
    if original != edited:
        Path(path + ".bak_barter").write_text(original, encoding="utf-8")
        Path(path).write_text(edited, encoding="utf-8")
        print("عُدّل:", path)
print("\nثم نفّذ: cbuild")
