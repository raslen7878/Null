#!/usr/bin/env python3
"""REDSTONE_MOB_POTIONS: splash Poison and Slowness now work on mobs too.

 * Splash Potion of Poison: 1 damage every 1.25 s (never kills: stops at 1 HP). Undead and
   witches are immune (vanilla).
 * Splash Potion of Slowness: movement speed -15 % while the effect lasts.
 * Duration = potion seconds * 0.75 * strength (same strength rule as for the player).
 * Everything lives in main.cpp (no other file is touched): a small table keyed by entity,
   ticked right after entityManager.update(). Instant potions (Harming/Healing) already worked.
Run from the project root:  python3 apply_mob_potions.py [--dry-run]
Backup: main.cpp.before_mobpotions. Writes nothing unless every anchor is found.
"""
import re
import sys
from pathlib import Path

MARK = "REDSTONE_MOB_POTIONS"
DRY = "--dry-run" in sys.argv
ROOT = Path.cwd()


def die(msg):
    print(f"{MARK}: nothing changed. {msg}")
    sys.exit(1)


hits = [p for p in (ROOT / "src").rglob("main.cpp") if ".before" not in p.name]
if len(hits) != 1:
    die(f"main.cpp found {len(hits)} times under src/ (expected 1). Run from the project root.")
main_p = hits[0]
text = main_p.read_text(encoding="utf-8")
if MARK in text:
    print(f"{MARK}: already applied.")
    sys.exit(0)
if "REDSTONE_POISON_POTION" not in text:
    die("run apply_poison_potion.py first.")


def sub1(pattern, repl, label, flags=re.M):
    global text
    found = list(re.finditer(pattern, text, flags))
    if len(found) != 1:
        die(f"anchor '{label}' found {len(found)} times in main.cpp (expected 1).")
    m = found[0]
    text = text[:m.start()] + repl(m) + text[m.end():]


# 1) includes
sub1(r'^#include "entities/core/EntityManager\.hpp"[^\n]*\n',
     lambda m: m.group(0) + f'#include "entities/core/Mob.hpp" // {MARK}\n', "EntityManager include")

# 2) state table, before main()
STATE = f'''// {MARK}: poison / slowness splashed onto mobs.
struct MobPotionState {{
    float poison{{0.0f}};
    float poisonTick{{0.0f}};
    float slow{{0.0f}};
    float baseSpeed{{-1.0f}};
    bool seen{{false}};
}};
static std::unordered_map<const Entity*, MobPotionState> g_mobPotion;

'''
sub1(r"^int main\(", lambda m: STATE + m.group(0), "int main")

# 3) splash impact: apply to mobs (after the instant-potion loop)
IMPACT = f'''
                if (splashTimed && (splashEffect == EffectType::Poison ||
                                    splashEffect == EffectType::Slowness)) {{ // {MARK}
                    for (const auto& entity : entityManager.entities()) {{
                        if (entity->dead || entity->dying)
                            continue;
                        const MobType kind = entity->mobType();
                        if (kind == MobType::Arrow || kind == MobType::LlamaSpit ||
                            kind == MobType::Minecart || kind == MobType::Frogspawn ||
                            kind == MobType::Witch) {{
                            continue;
                        }}
                        const bool undead = kind == MobType::Zombie || kind == MobType::Skeleton ||
                                            kind == MobType::Phantom;
                        if (undead && splashEffect == EffectType::Poison)
                            continue;
                        const float strength =
                            splashStrength(entity->position, entity->width, entity->height);
                        const float seconds = splashSeconds * 0.75f * strength;
                        if (strength <= 0.0f || seconds < 1.0f)
                            continue;
                        MobPotionState& state = g_mobPotion[entity.get()];
                        if (splashEffect == EffectType::Poison)
                            state.poison = std::max(state.poison, seconds);
                        else
                            state.slow = std::max(state.slow, seconds);
                    }}
                }}
'''
sub1(r"(entity->hurt\(6\.0f \* strength, Vec3\{pushX \* 2\.0f, 2\.0f, pushZ \* 2\.0f\}, true\);\n[ \t]*\}\n[ \t]*\}\n)",
     lambda m: m.group(1) + IMPACT, "splash mob loop")

# 4) per-frame tick
TICK = f'''
        {{ // {MARK}: tick poison / slowness on mobs
            if (!g_mobPotion.empty()) {{
                for (auto& entry : g_mobPotion)
                    entry.second.seen = false;
                for (const auto& entity : entityManager.entities()) {{
                    const auto it = g_mobPotion.find(entity.get());
                    if (it == g_mobPotion.end())
                        continue;
                    MobPotionState& state = it->second;
                    if (entity->dead || entity->dying)
                        continue;
                    if (state.poison > 0.0f) {{
                        state.poison -= deltaTime;
                        state.poisonTick -= deltaTime;
                        if (state.poisonTick <= 0.0f) {{
                            state.poisonTick += 1.25f;
                            if (entity->health > 1.0f) {{ // poison never kills
                                entity->health -= 1.0f;
                                entity->hurtTimer = Entity::HurtDuration;
                                entity->onHurt(false);
                            }}
                        }}
                    }}
                    if (state.slow > 0.0f) {{
                        if (Mob* mob = dynamic_cast<Mob*>(entity.get())) {{
                            if (state.baseSpeed < 0.0f)
                                state.baseSpeed = mob->movementSpeed;
                            mob->movementSpeed = state.baseSpeed * 0.85f;
                            state.slow -= deltaTime;
                            if (state.slow <= 0.0f) {{
                                mob->movementSpeed = state.baseSpeed;
                                state.baseSpeed = -1.0f;
                            }}
                        }} else {{
                            state.slow = 0.0f;
                        }}
                    }}
                    state.seen = state.poison > 0.0f || state.slow > 0.0f;
                }}
                for (auto it = g_mobPotion.begin(); it != g_mobPotion.end();)
                    it = it->second.seen ? std::next(it) : g_mobPotion.erase(it);
            }}
        }}
'''
sub1(r"^([ \t]*entityManager\.update\(world, player\.position\(\), deltaTime\);[^\n]*\n)",
     lambda m: m.group(1) + TICK, "entityManager.update")

if DRY:
    print(f"{MARK}: dry-run OK, would patch main.cpp.")
    sys.exit(0)
(main_p.parent / (main_p.name + ".before_mobpotions")).write_text(
    main_p.read_text(encoding="utf-8"), encoding="utf-8")
main_p.write_text(text, encoding="utf-8")
print(f"{MARK}: done.")
print("  Splash Poison/Slowness now affect mobs. Next: cbuild")
