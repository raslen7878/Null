#!/usr/bin/env python3
"""Adds the Zombified Piglin to the Nether and makes magma blocks hurt.

Run from the project root, after apply_nether_blocks.py:
    python3 apply_zombified_piglin.py
"""
import re
import sys
from pathlib import Path

MARKER = "ZOMBIFIED_PIGLIN"
HEADER = "nether/entity/hostile/zombifiedpiglin/NetherZombifiedPiglin.hpp"
PIGLIN_H = "nether/entity/hostile/Piglin/NetherPiglin.hpp"
PIGLIN_CPP = "nether/entity/hostile/Piglin/NetherPiglin.cpp"

HEADER_TEXT = r"""#pragma once
// ZOMBIFIED_PIGLIN: a Piglin that leaves you alone until you hit one of its group.

#include "../Piglin/NetherPiglin.hpp"
#include "../../../entities/NetherEntityManager.hpp"

#include <vector>

namespace nether {

class NetherZombifiedPiglin final : public NetherPiglin {
public:
    explicit NetherZombifiedPiglin(Vec3 feetPosition = {}) : NetherPiglin(feetPosition) {
        currentHealth = 20.0f;
    }

    EntityType type() const override { return EntityType::ZombifiedPiglin; }

    void think(float deltaTime, const EntityContext& context) override {
        // Neutral: treated like a player in gold, so only anger makes it attack.
        EntityContext calm = context;
        calm.playerWearsGold = true;
        NetherPiglin::think(deltaTime, calm);
        if (!angered()) calledGroup = false;
    }

    // True once when the player provoked it: the others nearby must be told.
    bool takeCall() {
        if (calledGroup || !wasHitByPlayer() || !angered()) return false;
        calledGroup = true;
        return true;
    }

    void provoke() {
        if (dying()) return;
        angerTimer = 30.0f;
        alertPending = true;
        calledGroup = true;
    }

protected:
    bool keepsHunting() const override { return angered(); }
    float attackDamage() const override { return 8.0f; } // golden sword

private:
    bool calledGroup{false};
};

// Hitting one Zombified Piglin angers all of them within 20 blocks.
inline void alertZombifiedPiglins(NetherEntityManager& entities) {
    std::vector<Vec3> calls;
    for (std::size_t i = 0; i < entities.size(); ++i) {
        NetherEntity* mob = entities.at(i);
        if (mob && mob->type() == EntityType::ZombifiedPiglin
            && static_cast<NetherZombifiedPiglin*>(mob)->takeCall())
            calls.push_back(mob->position());
    }
    for (const Vec3& call : calls) {
        for (std::size_t i = 0; i < entities.size(); ++i) {
            NetherEntity* mob = entities.at(i);
            if (!mob || mob->type() != EntityType::ZombifiedPiglin) continue;
            const float dx = mob->position().x - call.x;
            const float dz = mob->position().z - call.z;
            if (dx * dx + dz * dz <= 400.0f)
                static_cast<NetherZombifiedPiglin*>(mob)->provoke();
        }
    }
}

} // namespace nether
"""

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


if MARKER in load("nether/entities/EntityType.hpp"):
    print("مطبّق من قبل، لا شيء للتغيير.")
    sys.exit(0)
if "MagmaBlock" not in load("src/Chunk.hpp"):
    sys.exit("طبّق apply_nether_blocks.py أولاً - لم يتغير أي ملف.")

# 1) New entity type, last before Count.
before("nether/entities/EntityType.hpp", r"[ \t]*Count\s*\};\s*constexpr std::size_t EntityTypeCount",
       "    ZombifiedPiglin, // ZOMBIFIED_PIGLIN\n", "EntityType")

# 2) Let the Piglin be extended.
edit(PIGLIN_H, r"class NetherPiglin final\b", lambda m: "class NetherPiglin", "final")
after(PIGLIN_H, r"PiglinEvents takeEvents\(\);", "\n\nprotected:\n"
      "    // ZOMBIFIED_PIGLIN: what a subclass may change.\n"
      "    virtual bool keepsHunting() const { return true; }\n"
      "    virtual float attackDamage() const { return AttackDamage; }", "virtuals")
edit(PIGLIN_H, r"[ \t]*float currentHealth\{MaxHealth\};\n", lambda m: "", "health")
edit(PIGLIN_H, r"[ \t]*float angerTimer\{0\.0f\};\n", lambda m: "", "anger")
edit(PIGLIN_H, r"[ \t]*bool alertPending\{false\};\n", lambda m: "", "alert")
after(PIGLIN_H, r"virtual float attackDamage\(\) const \{ return AttackDamage; \}",
      "\n    float currentHealth{MaxHealth};\n    float angerTimer{0.0f};\n"
      "    bool alertPending{false};", "protected members")
edit(PIGLIN_CPP, r"if\s*\(\s*hostile\s*\|\|\s*chaseActive\s*\)",
     lambda m: "if (hostile || (chaseActive && keepsHunting()))", "hunting")
edit(PIGLIN_CPP, r"context\.damagePlayer\(\s*AttackDamage\s*,",
     lambda m: "context.damagePlayer(\n                    attackDamage(),", "damage")

# 3) Factory and renderer. Without its own skin it borrows the Piglin's.
REG = "nether/entities/NetherEntityRegistration.cpp"
before(REG, r'#include "\.\./entity/hostile/ghast/NetherGhast\.hpp"',
       '#include "../entity/hostile/zombifiedpiglin/NetherZombifiedPiglin.hpp"\n', "include")
before(REG, r"[ \t]*entityRegistry\.registerType\(\s*EntityType::Hoglin", r"""    // ZOMBIFIED_PIGLIN
    entityRegistry.registerType(
        EntityType::ZombifiedPiglin,
        [](Vec3 position) -> std::unique_ptr<NetherEntity> {
            return std::make_unique<NetherZombifiedPiglin>(position);
        }
    );

    {
        std::string skin = entityTexture("zombified_piglin", "zombified_piglin.png");
        if (!std::filesystem::exists(skin)) skin = NETHER_PIGLIN_TEXTURE_PATH;
        renderRegistry.registerRenderer(
            EntityType::ZombifiedPiglin,
            EntityRenderDefinition{
                skin,
                [](const NetherEntity& entity) {
                    return NetherPiglinModel::buildVertices(
                        static_cast<const NetherPiglin&>(entity).pose());
                },
                {}
            }
        );
    }

""", "registration")

# 4) Sounds: its own folder first, else the Piglin's.
rows = "".join(
    f'        {{EntityType::ZombifiedPiglin, MobSound::{s}, "{folder}", "{s.lower()}"}},\n'
    for folder in ("zombified_piglin", "piglin")
    for s in ("Idle", "Angry", "Hurt", "Death", "Step"))
before("nether/NetherSound.cpp", r"[ \t]*\{EntityType::Hoglin,\s*MobSound::Idle", rows, "sounds")

# 5) Spawning, group anger and magma damage in the Nether.
GAME = "nether/NetherGame.cpp"
before(GAME, r'#include "entities/NetherEntityManager\.hpp"',
       '#include "entity/hostile/zombifiedpiglin/NetherZombifiedPiglin.hpp"\n', "include")
after(GAME, r"const int piglins = spawnMobs\([^;]*;",
      "\n            spawnMobs(nether::EntityType::ZombifiedPiglin, 0.6f, 4, 10.0f, 30.0f, false);",
      "first spawn")
after(GAME, r"entities\.update\(deltaTime, entityContext\);",
      "\n            nether::alertZombifiedPiglins(entities); // ZOMBIFIED_PIGLIN", "group anger")
before(GAME, r"[ \t]*// --- crimson hoglin spawner begin", r"""        // --- zombified piglin spawner begin -------------------------------------
        {
            // Small groups keep appearing around the player, outside the Warped Forest.
            static float timer = 5.0f;
            timer -= deltaTime;
            if (timer <= 0.0f) {
                timer = 6.0f;
                int near = 0;
                for (std::size_t i = 0; i < entities.size(); ++i) {
                    auto* mob = entities.at(i);
                    if (mob == nullptr || !mob->isAlive()
                        || mob->type() != nether::EntityType::ZombifiedPiglin) continue;
                    const float dx = mob->position().x - feet.x;
                    const float dz = mob->position().z - feet.z;
                    if (dx * dx + dz * dz < 64.0f * 64.0f) ++near;
                }
                const auto random01 = [&]() {
                    mobSpawnRandom = mobSpawnRandom * 1664525u + 1013904223u;
                    return static_cast<float>(mobSpawnRandom >> 8) / 16777216.0f;
                };
                for (int attempt = 0; attempt < 24 && near < 6; ++attempt) {
                    const float angle = random01() * 6.2831853f;
                    const float radius = 24.0f + random01() * 24.0f;
                    const int x = static_cast<int>(std::floor(feet.x + std::cos(angle) * radius));
                    const int z = static_cast<int>(std::floor(feet.z + std::sin(angle) * radius));
                    if (nether::World::biomeAt(x, z, Seed) == nether::Biome::WarpedForest) continue;
                    const int floorY = nether::World::floorHeightAt(x, z, Seed);
                    if (floorY <= nether::World::LavaSeaLevel) continue;
                    for (int y = floorY + 3; y >= std::max(1, floorY - 3); --y) {
                        if (!nether::isSolidBlock(blockAt(chunks, x, y - 1, z))
                            || nether::isSolidBlock(blockAt(chunks, x, y, z))
                            || nether::isSolidBlock(blockAt(chunks, x, y + 1, z))
                            || nether::isLiquid(blockAt(chunks, x, y, z))) continue;
                        auto mob = entityRegistry.create(
                            nether::EntityType::ZombifiedPiglin,
                            nether::Vec3{static_cast<float>(x) + 0.5f,
                                         static_cast<float>(y) + 0.02f,
                                         static_cast<float>(z) + 0.5f});
                        if (mob) {
                            entities.add(std::move(mob));
                            ++near;
                        }
                        break;
                    }
                }
            }
        }
        // --- zombified piglin spawner end ---------------------------------------

""", "spawner")
before(GAME, r"[ \t]*if \(sharedLavaTick\)\s*\{\s*// NETHER_LAVA",
       r"""        if (link != nullptr && link->standOnMagma && player.grounded()) { // MAGMA_DAMAGE
            const nether::Vec3 at = player.position();
            bool onMagma = false;
            for (const float dx : {-0.29f, 0.29f})
                for (const float dz : {-0.29f, 0.29f})
                    onMagma = onMagma || blockAt(chunks,
                        static_cast<int>(std::floor(at.x + dx)),
                        static_cast<int>(std::floor(at.y - 0.1f)),
                        static_cast<int>(std::floor(at.z + dz))) == nether::Block::MagmaBlock;
            if (onMagma) link->standOnMagma();
        }
""", "magma")
after("nether/NetherGame.hpp", r"std::string saveDirectory;[^\n]*",
      "\n    std::function<void()> standOnMagma; // MAGMA_DAMAGE", "NetherLink")

# 6) main.cpp: Nether damage and loot, and magma in the overworld.
after("src/main.cpp", r"netherLink\.saveDirectory\s*=\s*worldDirectory\.string\(\);[^\n]*", r"""
                netherLink.standOnMagma = [&]() { // MAGMA_DAMAGE
                    static double nextMagmaHit = 0.0;
                    if (glfwGetTime() < nextMagmaHit || statusEffects.fireImmune())
                        return;
                    nextMagmaHit = glfwGetTime() + 0.5;
                    if (survival.damage(1.0f, inventory))
                        soundManager.playGlobalSound(MobSound::PlayerHurt);
                };""", "standOnMagma")
before("src/main.cpp", r"[ \t]*case nether::EntityType::Hoglin:\s*experience",
       r"""                    case nether::EntityType::ZombifiedPiglin:
                        experience = 5;
                        give(CraftItem::RottenFlesh, between(0, 1));
                        give(CraftItem::GoldNugget, between(0, 1));
                        give(CraftItem::GoldIngot, between(0, 39) == 0 ? 1 : 0);
                        break;
""", "loot")
before("src/main.cpp", r"[ \t]*if \(player\.inWater\(\)\)\s*fireBurnTimer = 0\.0f;",
       r"""        { // MAGMA_DAMAGE: sneaking or fire resistance protects
            static float magmaCooldown = 0.0f;
            magmaCooldown = std::max(0.0f, magmaCooldown - deltaTime);
            const Vec3 at = player.position();
            Block below = Block::Air;
            if (magmaCooldown <= 0.0f && player.isGrounded() && !player.isSneaking() &&
                !statusEffects.fireImmune() &&
                world.tryGetBlockAtWorld(static_cast<int>(std::floor(at.x)),
                                         static_cast<int>(std::floor(at.y - 0.1f)),
                                         static_cast<int>(std::floor(at.z)), below) &&
                below == Block::MagmaBlock) {
                magmaCooldown = 0.5f;
                if (survival.damage(1.0f, inventory))
                    soundManager.playGlobalSound(MobSound::PlayerHurt);
            }
        }
""", "overworld magma")

header = Path(HEADER)
header.parent.mkdir(parents=True, exist_ok=True)
header.write_text(HEADER_TEXT, encoding="utf-8")
print("أُنشئ:", HEADER)
for path, (original, edited) in files.items():
    if original != edited:
        Path(path + ".bak_zpiglin").write_text(original, encoding="utf-8")
        Path(path).write_text(edited, encoding="utf-8")
        print("عُدّل:", path)

print("\nصورة الوحش (اختياري، وإلا استعمل صورة Piglin):\n"
      "  nether/assets/textures/entity/zombified_piglin/zombified_piglin.png\nثم نفّذ: cbuild")
