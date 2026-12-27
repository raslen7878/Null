#!/usr/bin/env python3
"""REDSTONE_NETHER_MOBS: Nether mobs use overworld game features.
 1. Loot + XP: a Nether mob that the player hit and that dies drops real items via DroppedItems
    (Hoglin: raw porkchop 2-4 + leather 0-1; Ghast: gunpowder 0-2; Wither Skeleton: coal 0-1 + bones 0-2)
    and gives XP (Piglin/Hoglin/Ghast/Wither Skeleton 5, Blaze 10).
 2. Weapon enchants: Sharpness and Knockback of the held weapon (and the Weakness effect) now count
    against Nether mobs. (Fire Aspect is skipped on purpose: every Nether mob is fire immune.)
 3. Effects: while you are in the Nether the status effects keep running (they used to freeze):
    regeneration, poison, hunger, absorption and the survival tick.
Edits nether/entities/NetherEntity.hpp, NetherEntityManager.hpp/.cpp, NetherGame.hpp/.cpp, src/main.cpp.
Needs apply_nether_link.py applied. Run from the project root. --dry-run supported."""
import sys, shutil
from pathlib import Path

MARK = "REDSTONE_NETHER_MOBS"
P = {"ent": "nether/entities/NetherEntity.hpp", "mgrh": "nether/entities/NetherEntityManager.hpp",
     "mgrc": "nether/entities/NetherEntityManager.cpp", "hpp": "nether/NetherGame.hpp",
     "cpp": "nether/NetherGame.cpp", "main": "src/main.cpp"}
paths = {k: Path(v) for k, v in P.items()}
for p in paths.values():
    if not p.exists():
        print(f"{MARK}: nothing changed. {p} not found (run from the project root)."); sys.exit(1)
T = {k: p.read_text(encoding="utf-8") for k, p in paths.items()}
if all(MARK in t for t in T.values()):
    print(f"{MARK}: already applied."); sys.exit(0)
if any(MARK in t for t in T.values()):
    print(f"{MARK}: nothing changed. partly applied; restore the .before_nether_mobs backups first."); sys.exit(1)
if "REDSTONE_NETHER_LINK2" not in T["cpp"]:
    print(f"{MARK}: nothing changed. apply apply_nether_link.py first."); sys.exit(1)

def rep(k, old, new):
    c = T[k].count(old)
    if c != 1:
        print(f"{MARK}: nothing changed. anchor {old[:70]!r} found {c} times in {paths[k]} (expected 1)."); sys.exit(1)
    T[k] = T[k].replace(old, new, 1)

# --- engine: who hit the mob, and a hook when it is removed
rep("ent", "protected:\n    void queueSound(MobSound sound) { pendingSounds.push_back(sound); }",
    f"""    // {MARK}: set when the player's hit landed; the game gives loot and XP for such mobs.
    void markHitByPlayer() {{ hitByPlayerFlag = true; }}
    bool wasHitByPlayer() const {{ return hitByPlayerFlag; }}

protected:
    bool hitByPlayerFlag{{false}};   // {MARK}
    void queueSound(MobSound sound) {{ pendingSounds.push_back(sound); }}""")
rep("mgrh", "    std::size_t size() const { return entities.size(); }",
    f"    std::size_t size() const {{ return entities.size(); }}\n\n"
    f"    // {MARK}: called for every entity just before it is removed (dead).\n"
    f"    std::function<void(const NetherEntity&)> onRemoved;")
rep("mgrc", "void NetherEntityManager::removeDead() {\n",
    f"void NetherEntityManager::removeDead() {{\n    if (onRemoved) {{   // {MARK}\n"
    f"        for (const auto& entity : entities)\n            if (!entity->isAlive()) onRemoved(*entity);\n    }}\n")

# --- game: new callbacks
rep("hpp", "            NetherLink* link = nullptr);   // REDSTONE_NETHER_LINK2",
    f"            // {MARK}: (EntityType, overworld position, killed by the player) / per-frame status tick\n"
    f"            const std::function<void(int, ::Vec3, bool)>& onMobKilled = {{}},\n"
    f"            const std::function<void(float)>& sharedStatusTick = {{}},\n"
    f"            NetherLink* link = nullptr);   // REDSTONE_NETHER_LINK2")
rep("cpp", "                    NetherLink* link) {   // NETHER_HAND, REDSTONE_NETHER_LINK2",
    f"                    const std::function<void(int, ::Vec3, bool)>& onMobKilled,   // {MARK}\n"
    f"                    const std::function<void(float)>& sharedStatusTick,\n"
    f"                    NetherLink* link) {{   // NETHER_HAND, REDSTONE_NETHER_LINK2")
rep("cpp", "    nether::NetherEntityManager entities;\n",
    f"""    nether::NetherEntityManager entities;
    entities.onRemoved = [&](const nether::NetherEntity& gone) {{   // {MARK}
        if (!onMobKilled || !gone.wasHitByPlayer()) return;
        const nether::Vec3 where = gone.position();
        onMobKilled(static_cast<int>(gone.type()), {{where.x, where.y, where.z}}, true);
    }};
""")
rep("cpp", "                if (target->hurt(damage, knockback)) {\n",
    f"                if (target->hurt(damage, knockback)) {{\n                    target->markHitByPlayer();   // {MARK}\n")
rep("cpp", "                            nearby->hurt(1.0f, {dx * push, 0.5f, dz * push});",
    f"                            if (nearby->hurt(1.0f, {{dx * push, 0.5f, dz * push}}))\n"
    f"                                nearby->markHitByPlayer();   // {MARK}")
rep("cpp", "        meleeCooldown = std::max(0.0f, meleeCooldown - deltaTime);",
    f"        meleeCooldown = std::max(0.0f, meleeCooldown - deltaTime);\n"
    f"        if (sharedStatusTick) sharedStatusTick(deltaTime);   // {MARK}")

# --- main.cpp
rep("main", '#include "NetherGame.hpp"\n', f'#include "NetherGame.hpp"\n#include "entities/EntityType.hpp" // {MARK}\n')
rep("main", """                    return nether::SharedWeaponStats{toolAttackDamage(tool),
                                                     toolAttackCooldown(tool), toolKnockback(tool),
                                                     sword};""",
"""                    // @@MARK@@: Sharpness / Knockback of the held weapon and Weakness count here too
                    const int sharpness =
                        held.isTool()
                            ? held.extraEnchantments[enchantmentIndex(EnchantmentId::Sharpness)]
                            : 0;
                    const int knockbackLevel =
                        held.isTool()
                            ? held.extraEnchantments[enchantmentIndex(EnchantmentId::Knockback)]
                            : 0;
                    const float damage =
                        std::max(0.0f, toolAttackDamage(tool) - statusEffects.weaknessPenalty()) +
                        (sharpness > 0 ? 0.5f * static_cast<float>(sharpness) + 0.5f : 0.0f);
                    return nether::SharedWeaponStats{damage, toolAttackCooldown(tool),
                                                     toolKnockback(tool) +
                                                         5.0f * static_cast<float>(knockbackLevel),
                                                     sword};""".replace("@@MARK@@", MARK))
LOOT = f'''                // {MARK}: loot and XP of Nether mobs the player killed. (No blaze rod / ghast tear
                // item exists yet: add them to the switch when you create the items.)
                const auto onNetherMobKilled = [&](int type, Vec3 position, bool byPlayer) {{
                    if (!byPlayer)
                        return;
                    static std::mt19937 lootRandom{{std::random_device{{}}()}};
                    const auto between = [&](int low, int high) {{
                        return std::uniform_int_distribution<int>(low, high)(lootRandom);
                    }};
                    const auto give = [&](CraftItem item, int count) {{
                        if (count > 0)
                            (void)droppedItems.spawnNetherCraftStack(item, count, position);
                    }};
                    int experience = 0;
                    switch (static_cast<nether::EntityType>(type)) {{
                    case nether::EntityType::Piglin:
                        experience = 5;
                        break;
                    case nether::EntityType::Hoglin:
                        experience = 5;
                        give(CraftItem::RawPorkchop, between(2, 4));
                        give(CraftItem::Leather, between(0, 1));
                        break;
                    case nether::EntityType::Ghast:
                        experience = 5;
                        give(CraftItem::Gunpowder, between(0, 2));
                        break;
                    case nether::EntityType::Blaze:
                    case nether::EntityType::SpawnerBlaze:
                        experience = 10;
                        break;
                    case nether::EntityType::WitherSkeleton:
                        experience = 5;
                        give(CraftItem::Coal, between(0, 1));
                        give(CraftItem::Bone, between(0, 2));
                        break;
                    default:
                        break;
                    }}
                    if (experience > 0)
                        survival.addExperience(experience, inventory);
                }};
                // {MARK}: the effects used to freeze in the Nether; this runs every Nether frame.
                const auto sharedStatusTick = [&](float delta) {{
                    statusEffects.update(delta);
                    if (!statusEffects.active(EffectType::Absorption))
                        survival.setAbsorption(0.0f);
                    (void)survival.heal(statusEffects.regenerationHealing(delta));
                    survival.addExhaustion(statusEffects.hungerExhaustion(delta));
                    const float poison = statusEffects.poisonDamage(delta);
                    if (poison > 0.0f && survival.health() > 1.0f &&
                        survival.damage(std::min(poison, survival.health() - 1.0f), 0)) {{
                        soundManager.playGlobalSound(MobSound::PlayerHurt);
                    }}
                    (void)survival.update(delta);
                }};
'''
rep("main", "                nether::NetherLink netherLink; // REDSTONE_NETHER_LINK2", LOOT + "                nether::NetherLink netherLink; // REDSTONE_NETHER_LINK2")
rep("main", "                    sharedLavaTick, &netherLink);", "                    sharedLavaTick, onNetherMobKilled, sharedStatusTick, &netherLink);")
if "#include <random>" not in T["main"]:
    rep("main", '#include "NetherGame.hpp"\n', '#include "NetherGame.hpp"\n#include <random> // ' + MARK + "\n")

if "--dry-run" in sys.argv:
    print(f"{MARK}: dry run OK."); sys.exit(0)
for k, p in paths.items():
    shutil.copy2(p, str(p) + ".before_nether_mobs")
    p.write_text(T[k], encoding="utf-8")
print(f"{MARK}: done. Rebuild mini_voxel (cbuild); mini_nether (standalone) also still builds.")
