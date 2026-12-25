#!/usr/bin/env python3
"""apply_projectile_rules.py - arrows shot by MOBS can now hurt the mobs a rules table allows.

Usage: python3 apply_projectile_rules.py [project_root]

Before: a hostile arrow only ever hurt the player. Now every arrow remembers who shot it, and the
table in entities/core/ProjectileRules.hpp says who may hurt whom:
    skeleton / stray arrows  -> iron golem
    pillager arrows          -> iron golem, villager
    drowned tridents         -> iron golem
(edit canHurt() to add pairs; arrowDamage() sets the damage per shooter).
Player arrows are untouched (they still hurt every mob, give experience, and so on).

  * NEW  src/entities/core/ProjectileRules.hpp
  * Arrow.hpp/.cpp      : setShooter(), shooterType(), isMobShot(); an arrow that hit a MOB no longer
                          also hurts the player (impact() marks the hit as taken)
  * main.cpp            : the shooter is recorded when skeletons / pillagers / drowned launch an arrow;
                          the player-arrow loop also handles mob arrows (hurt only allowed victims,
                          no experience, no trident back to the player)
  * AttackGolemGoal.hpp : ranged monsters stop dealing direct damage - the real arrow does it
Backups: <file>.bak_projectile_rules.  Nothing is written unless EVERY patch matches.
"""
import os
import shutil
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."


def find(name, required=True):
    hits = []
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in (".git", "Decompiled", "decompiled", "build")]
        if name in files:
            hits.append(os.path.join(base, name))
    if len(hits) > 1:
        pref = [h for h in hits if os.sep + "src" + os.sep in os.path.abspath(h)
                and os.sep + "end" + os.sep not in os.path.abspath(h)]
        if len(pref) == 1:
            hits = pref
    if len(hits) != 1:
        if not required and not hits:
            return None
        sys.exit(f"ERROR: expected exactly one {name}, found {len(hits)}: {hits}")
    return hits[0]


RULES_HPP = r'''#pragma once

// PROJECTILE_RULES: who may hurt whom with a projectile. Used by main.cpp for arrows shot by
// MOBS (an arrow shot by the player hurts every mob, as before). Add a line to canHurt() to let
// another shooter hit another victim; add a line to arrowDamage() for its damage.

#include "entities/core/Entity.hpp"

namespace ProjectileRules {

// May a projectile shot by `shooter` hurt a `victim`? (The player is handled separately: every
// hostile arrow that reaches the player still hurts him.)
inline bool canHurt(MobType shooter, MobType victim) {
    switch (shooter) {
    case MobType::Skeleton: // skeletons and strays
        return victim == MobType::IronGolem;
    case MobType::Pillager:
        return victim == MobType::IronGolem || victim == MobType::Villager;
    case MobType::Zombie: // a trident thrown by a drowned
        return victim == MobType::IronGolem;
    default:
        return false;
    }
}

inline float arrowDamage(MobType shooter, bool trident) {
    if (trident)
        return 8.0f;
    switch (shooter) {
    case MobType::Pillager:
        return 4.0f;
    default:
        return 3.0f;
    }
}

} // namespace ProjectileRules
'''

ARROW_HPP = find("Arrow.hpp")
ARROW_CPP = find("Arrow.cpp")
MAIN = os.path.join(ROOT, "src", "main.cpp")
if not os.path.exists(MAIN):
    sys.exit(f"ERROR: {MAIN} not found (run this from the project root)")
GOAL = find("AttackGolemGoal.hpp", required=False)
RULES_PATH = os.path.join(os.path.dirname(find("Mob.hpp")), "ProjectileRules.hpp")
if os.path.exists(RULES_PATH):
    sys.exit(f"Already applied ({RULES_PATH} exists). Nothing changed.")


def once(text, old, new, where):
    if text.count(old) != 1:
        sys.exit(f"ERROR in {where}: expected 1 match, found {text.count(old)} for:\n{old}\n"
                 "Nothing was changed.")
    return text.replace(old, new)


edits = {}

# ---- Arrow.hpp
text = open(ARROW_HPP, encoding="utf-8").read()
text = once(text, "    bool isTrident() const {\n        return trident;\n    }\n",
            "    bool isTrident() const {\n        return trident;\n    }\n"
            "    // PROJECTILE_RULES: who shot it (MobType::Unknown = nobody) and how hard it hits a mob.\n"
            "    void setShooter(MobType type, float damageToMobs = 0.0f) {\n"
            "        shooter = type;\n"
            "        if (damageToMobs > 0.0f)\n"
            "            shotDamage = damageToMobs;\n"
            "    }\n"
            "    MobType shooterType() const {\n        return shooter;\n    }\n"
            "    // Shot by a mob (not the player): main hurts the mobs ProjectileRules allows.\n"
            "    bool isMobShot() const {\n        return !playerShot && shooter != MobType::Unknown;\n    }\n",
            ARROW_HPP)
text = once(text, "    bool trident{false}; // REDSTONE_DROWNED_TRIDENT\n};",
            "    bool trident{false}; // REDSTONE_DROWNED_TRIDENT\n    MobType shooter{MobType::Unknown}; // PROJECTILE_RULES\n};",
            ARROW_HPP)
edits[ARROW_HPP] = text

# ---- Arrow.cpp: hitting a mob must not also count as hitting the player
text = open(ARROW_CPP, encoding="utf-8").read()
text = once(text, "    hit = true;\n    endAge = age;\n    pendingSounds.push_back(MobSound::BowHit);\n}\n\nvoid Arrow::update",
            "    hit = true;\n    if (!playerShot)\n        hitTaken = true; // PROJECTILE_RULES: it hit a mob, takeHit() must not hurt the player\n"
            "    endAge = age;\n    pendingSounds.push_back(MobSound::BowHit);\n}\n\nvoid Arrow::update",
            ARROW_CPP)
edits[ARROW_CPP] = text

# ---- AttackGolemGoal.hpp: the arrow deals the damage of ranged monsters
if GOAL is not None:
    text = open(GOAL, encoding="utf-8").read()
    text = once(text,
                "        if (onShoot)\n            onShoot(*golem);\n"
                "        golem->hurt(damage, Vec3{dx * 2.0f, 3.0f, dz * 2.0f}, false);\n",
                "        if (onShoot) // ranged mobs shoot a real arrow: ProjectileRules + main hurt the golem\n"
                "            onShoot(*golem);\n"
                "        else\n"
                "            golem->hurt(damage, Vec3{dx * 2.0f, 3.0f, dz * 2.0f}, false);\n",
                GOAL)
    edits[GOAL] = text

# ---- main.cpp
text = open(MAIN, encoding="utf-8").read()
text = once(text, '#include "entities/mobs/hostile/skeleton/Arrow.hpp"    // SKELETON\n',
            '#include "entities/mobs/hostile/skeleton/Arrow.hpp"    // SKELETON\n'
            '#include "entities/core/ProjectileRules.hpp"           // PROJECTILE_RULES\n', "main.cpp")
text = once(text, "                bool trident{false}; // REDSTONE_DROWNED_TRIDENT\n            };\n",
            "                bool trident{false}; // REDSTONE_DROWNED_TRIDENT\n"
            "                MobType shooter{MobType::Unknown}; // PROJECTILE_RULES\n            };\n", "main.cpp")
text = once(text,
            "                        arrowLaunches.push_back(\n"
            "                            {origin, velocity, static_cast<Skeleton*>(entity.get())->isStray()});\n",
            "                        arrowLaunches.push_back(\n"
            "                            {origin, velocity, static_cast<Skeleton*>(entity.get())->isStray(),\n"
            "                             false, MobType::Skeleton});\n", "main.cpp")
text = once(text, "arrowLaunches.push_back({pillagerOrigin, pillagerVelocity, false});",
            "arrowLaunches.push_back(\n"
            "                            {pillagerOrigin, pillagerVelocity, false, false, MobType::Pillager});",
            "main.cpp")
text = once(text, "arrowLaunches.push_back({throwOrigin, throwVelocity, false, true});",
            "arrowLaunches.push_back({throwOrigin, throwVelocity, false, true, MobType::Zombie});",
            "main.cpp")
text = once(text, "                strayArrow->setTrident(launch.trident); // REDSTONE_DROWNED_TRIDENT\n",
            "                strayArrow->setTrident(launch.trident); // REDSTONE_DROWNED_TRIDENT\n"
            "                strayArrow->setShooter( // PROJECTILE_RULES\n"
            "                    launch.shooter, ProjectileRules::arrowDamage(launch.shooter, launch.trident));\n",
            "main.cpp")
text = once(text, "            if (!shot->isPlayerShot() || !shot->inFlight())\n                continue;\n",
            "            if ((!shot->isPlayerShot() && !shot->isMobShot()) || !shot->inFlight())\n"
            "                continue; // PROJECTILE_RULES: arrows shot by mobs are checked too\n", "main.cpp")
text = once(text,
            "                    victim->mobType() == MobType::LlamaSpit ||\n"
            "                    victim->mobType() == MobType::Frogspawn) {\n"
            "                    continue;\n                }\n",
            "                    victim->mobType() == MobType::LlamaSpit ||\n"
            "                    victim->mobType() == MobType::Frogspawn ||\n"
            "                    (shot->isMobShot() &&\n"
            "                     !ProjectileRules::canHurt(shot->shooterType(), victim->mobType()))) {\n"
            "                    continue;\n                }\n", "main.cpp")
# the damage / reward block of the player-arrow loop
start_mark = "            if (struck->mobType() == MobType::Enderman) { // REDSTONE_ENDERMAN_VANILLA: it dodges\n"
end_mark = "            lastHitTime = glfwGetTime();\n"
start = text.find(start_mark)
if start < 0 or text.count(start_mark) != 1:
    sys.exit("ERROR in main.cpp: the player-arrow damage block was not found once. Nothing changed.")
end = text.index(end_mark, start) + len(end_mark)
chunk = text[start:end]
chunk = once(chunk, "pushZ * 3.0f}, true);", "pushZ * 3.0f}, shot->isPlayerShot());", "arrow damage block")
chunk = once(chunk, "            if (shot->isTrident()) // REDSTONE_TRIDENT_ITEM",
             "            if (shot->isTrident() && shot->isPlayerShot()) // REDSTONE_TRIDENT_ITEM", "arrow damage block")
chunk = once(chunk, "            lastHitMob = struck; // kill experience, like a melee hit\n",
             "            if (shot->isPlayerShot()) { // PROJECTILE_RULES: only the player's shots give experience\n"
             "            lastHitMob = struck; // kill experience, like a melee hit\n", "arrow damage block")
chunk = chunk + "            }\n"
text = text[:start] + chunk + text[end:]
edits[MAIN] = text

for path in list(edits) + [RULES_PATH]:
    if os.path.exists(path + ".bak_projectile_rules"):
        sys.exit(f"Already applied ({path}.bak_projectile_rules exists). Nothing changed.")
for path, content in edits.items():
    shutil.copy2(path, path + ".bak_projectile_rules")
    open(path, "w", encoding="utf-8", newline="\n").write(content)
    print("patched", path)
open(RULES_PATH, "w", encoding="utf-8", newline="\n").write(RULES_HPP)
print("created", RULES_PATH)
if GOAL is None:
    print("NOTE: AttackGolemGoal.hpp not found (golem combat not installed): nothing to change there.")
print("\nDone. Skeletons / pillagers now shoot real arrows at golems. Rebuild the project.")
