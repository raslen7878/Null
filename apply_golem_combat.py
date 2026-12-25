#!/usr/bin/env python3
"""apply_golem_combat.py - golem vs monsters, both ways.

Usage: python3 apply_golem_combat.py [project_root]      (run AFTER apply_iron_golem.py)

  * IronGolem.hpp : the golem now also attacks endermen (and creepers when
                    GolemAttacksCreepers is set to true; vanilla golems leave creepers alone)
  * new header    : entities/ai/goal/AttackGolemGoal.hpp  (header-only)
  * Zombie.cpp    : zombies, husks and drowned fight back (3 damage, melee)
  * Spider.cpp    : spiders and cave spiders fight back (2 damage, melee)
  * Skeleton.cpp  : skeletons and strays shoot at golems from up to 12 blocks (3 damage;
                    the arrow is visual, the damage is applied when it is fired)
A monster that is busy with the player (player target within 12 blocks) ignores the golem.
Backups: <file>.bak_golem_combat.  Nothing is written unless every patch matches.
"""
import os
import re
import shutil
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."


def find(name):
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
        sys.exit(f"ERROR: expected exactly one {name}, found {len(hits)}: {hits}")
    return hits[0]


GOAL_HPP = r'''#pragma once

// GOLEM_COMBAT (MOBAI-FRAMEWORK, header-only): lets a monster fight an iron golem.
// The framework's only built-in target is the player, so this goal does it by itself:
// it looks for the nearest living iron golem (Mob::registry()), walks up to it and hurts it
// straight through Entity::hurt(). Give it a `shoot` callback for ranged mobs (skeletons).
// It stands down while the monster is busy with the player (a player target within 12 blocks).

#include "entities/ai/goal/Goal.hpp"
#include "entities/core/Mob.hpp"

#include <algorithm>
#include <cmath>
#include <functional>
#include <utility>

class AttackGolemGoal : public Goal {
  public:
    // shootRange == 0: melee. shootRange > 0: stops that far away and calls `shoot(golem)`
    // (before the damage is applied) every 40 ticks.
    AttackGolemGoal(Mob& owner, float speed, float damagePerHit, float shootRange = 0.0f,
                    std::function<void(Mob&)> shoot = {})
        : mob(owner), speedModifier(speed), damage(damagePerHit), range(shootRange),
          onShoot(std::move(shoot)) {
        setFlags(Flag::Move | Flag::Look);
    }

    bool canUse() override {
        if (mob.aiTime() < nextSearch)
            return false;
        nextSearch = mob.aiTime() + 10 + AiMath::randomInt(10);
        if (busyWithPlayer())
            return false;
        golem = findGolem();
        return golem != nullptr;
    }
    bool canContinueToUse() override {
        return !busyWithPlayer() && isValid(golem, SearchRange * 1.5f);
    }
    bool requiresUpdateEveryTick() const override {
        return true;
    }
    void start() override {
        mob.setAggressive(true);
        repathIn = 0;
        cooldown = 10;
        mob.navigation.moveTo(golem->position, 1, speedModifier);
    }
    void stop() override {
        mob.setAggressive(false);
        mob.navigation.stop();
        golem = nullptr;
    }
    void tick() override {
        if (!isValid(golem, SearchRange * 1.5f))
            return;
        mob.lookControl.setLookAt(golem->position.x, golem->position.y + golem->height * 0.7f,
                                  golem->position.z, 30.0f, 30.0f);
        const float distanceSqr = AiMath::horizontalDistanceSqr(mob.position, golem->position);
        const bool ranged = range > 0.0f;
        const bool closeEnough = ranged ? distanceSqr <= range * range * 0.64f : inReach(*golem);
        if (ranged && closeEnough) {
            mob.navigation.stop(); // stands still to shoot
        } else if (--repathIn <= 0) {
            repathIn = 6 + AiMath::randomInt(6);
            mob.navigation.moveTo(golem->position, 1, speedModifier);
        }
        cooldown = std::max(cooldown - 1, 0);
        if (cooldown > 0 || !closeEnough)
            return;
        cooldown = ranged ? 40 : std::max(mob.attackIntervalTicks, 10);
        float dx = golem->position.x - mob.position.x;
        float dz = golem->position.z - mob.position.z;
        const float length = std::sqrt(dx * dx + dz * dz);
        if (length > 1.0e-4f) {
            dx /= length;
            dz /= length;
        }
        if (onShoot)
            onShoot(*golem);
        golem->hurt(damage, Vec3{dx * 2.0f, 3.0f, dz * 2.0f}, false);
    }

  private:
    static constexpr float SearchRange = 14.0f;

    Mob& mob;
    float speedModifier;
    float damage;
    float range;
    std::function<void(Mob&)> onShoot;
    Mob* golem{nullptr};
    long nextSearch{0};
    int repathIn{0};
    int cooldown{0};

    bool busyWithPlayer() const {
        return mob.hasTarget() &&
               AiMath::horizontalDistanceSqr(mob.position, mob.playerFeet()) < 12.0f * 12.0f;
    }

    // The registry only holds living Mob objects, so it doubles as a "still exists" check.
    bool isValid(const Mob* other, float maxDistance) const {
        if (other == nullptr || other->mobType() != MobType::IronGolem)
            return false;
        const auto& list = Mob::registry();
        if (std::find(list.begin(), list.end(), other) == list.end())
            return false;
        if (other->dying || other->dead)
            return false;
        return AiMath::horizontalDistanceSqr(mob.position, other->position) <=
                   maxDistance * maxDistance &&
               std::abs(other->position.y - mob.position.y) < 6.0f;
    }

    Mob* findGolem() const {
        Mob* best = nullptr;
        float bestDistance = SearchRange * SearchRange;
        for (Mob* other : Mob::registry()) {
            if (other == &mob || !isValid(other, SearchRange))
                continue;
            const float distance = AiMath::horizontalDistanceSqr(mob.position, other->position);
            if (distance < bestDistance) {
                bestDistance = distance;
                best = other;
            }
        }
        return best;
    }

    bool inReach(const Mob& other) const {
        const float half = mob.width * 0.5f + other.width * 0.5f + mob.attackReach;
        return AiMath::horizontalDistanceSqr(mob.position, other.position) <= half * half &&
               mob.position.y < other.position.y + other.height &&
               mob.position.y + mob.height > other.position.y;
    }
};
'''

# ---- files
goal_dir = os.path.dirname(find("CommonGoals.hpp"))
goal_path = os.path.join(goal_dir, "AttackGolemGoal.hpp")
if os.path.exists(goal_path):
    sys.exit(f"Already applied ({goal_path} exists). Nothing changed.")

golem_hpp = find("IronGolem.hpp")
entity_text = open(find("Entity.hpp"), encoding="utf-8").read()
cave_clause = " || kind == MobType::CaveSpider" if "CaveSpider" in entity_text else ""

NEW_ENEMY_FN = (
    "// Set to true to make golems attack creepers too (vanilla golems leave them alone).\n"
    "inline constexpr bool GolemAttacksCreepers = false;\n\n"
    "inline bool isGolemEnemy(MobType kind) {\n"
    "    return kind == MobType::Zombie || kind == MobType::Skeleton || kind == MobType::Spider ||\n"
    "           kind == MobType::Slime || kind == MobType::Witch || kind == MobType::Enderman" +
    cave_clause + " ||\n"
    "           (GolemAttacksCreepers && kind == MobType::Creeper);\n}\n")

edits = {}  # path -> new text

golem_text = open(golem_hpp, encoding="utf-8").read()
pattern = re.compile(r"inline bool isGolemEnemy\(MobType kind\) \{.*?\n\}\n", re.DOTALL)
if len(pattern.findall(golem_text)) != 1 or "GolemAttacksCreepers" in golem_text:
    sys.exit("ERROR: IronGolem.hpp does not look like the version made by apply_iron_golem.py "
             "(isGolemEnemy not found once). Nothing changed.")
edits[golem_hpp] = pattern.sub(lambda m: NEW_ENEMY_FN, golem_text)

INCLUDE_OLD = '#include "entities/ai/goal/CommonGoals.hpp"\n'
INCLUDE_NEW = INCLUDE_OLD + '#include "entities/ai/goal/AttackGolemGoal.hpp" // GOLEM_COMBAT\n'
MOB_PATCHES = {
    "Zombie.cpp": ("    goalSelector.add<MeleeAttackGoal>(3, *this, 1.0f, false);\n",
                   "    goalSelector.add<AttackGolemGoal>(4, *this, 1.0f, 3.0f); // GOLEM_COMBAT\n"),
    "Spider.cpp": ("    goalSelector.add<SpiderAttackGoal>(4, *this);\n",
                   "    goalSelector.add<AttackGolemGoal>(4, *this, 1.0f, 2.0f); // GOLEM_COMBAT\n"),
    "Skeleton.cpp": ("    goalSelector.add<BowAttackGoal>(4, *this);\n",
                     "    goalSelector.add<AttackGolemGoal>( // GOLEM_COMBAT: shoots at golems\n"
                     "        4, *this, 1.0f, 3.0f, 12.0f, [this](Mob& golem) { shootAt(golem.position); });\n"),
}
for name, (anchor, extra) in MOB_PATCHES.items():
    path = find(name)
    text = open(path, encoding="utf-8").read()
    for old, new in ((INCLUDE_OLD, INCLUDE_NEW), (anchor, anchor + extra)):
        if text.count(old) != 1:
            sys.exit(f"ERROR in {path}: expected 1 match, found {text.count(old)} for:\n{old}\n"
                     "Nothing was changed.")
        text = text.replace(old, new)
    edits[path] = text

for path, text in edits.items():
    shutil.copy2(path, path + ".bak_golem_combat")
    open(path, "w", encoding="utf-8", newline="\n").write(text)
    print("patched", path)
open(goal_path, "w", encoding="utf-8", newline="\n").write(GOAL_HPP)
print("created", goal_path)
print("\nDone. Zombies, spiders and skeletons now fight golems, and golems also hit endermen.")
