#!/usr/bin/env python3
"""WOLF_DEFEND: a tamed, standing wolf attacks zombies, spiders and skeletons that are
hunting the player (like vanilla's owner-protection goals). Creepers are left alone.
Run from the project root.  Usage: python3 apply_wolf_defend.py [--dry-run]"""
import sys, shutil
from pathlib import Path

MARK = "WOLF_DEFEND"
dry = "--dry-run" in sys.argv

def die(msg):
    sys.exit(f"{MARK}: {msg} Nothing changed.")

cands = [p for p in Path("src").rglob("Wolf.cpp")]
if len(cands) != 1:
    die(f"expected exactly one src/**/Wolf.cpp, found {len(cands)}.")
p = cands[0]
t = p.read_text()
if MARK in t:
    die("already applied.")
if "WolfFollowOwnerGoal" not in t:
    die("WOLF_TAME is not applied (run apply_wolf_tame.py first).")

GOAL = r'''
// WOLF_DEFEND: a standing tamed wolf attacks the hostile mobs that are hunting the player
// (zombie, spider, skeleton; never a creeper). It runs to them and bites for 4 damage.
class WolfDefendOwnerGoal : public Goal {
public:
    explicit WolfDefendOwnerGoal(Wolf& owner) : wolf(owner) {
        setFlags(Flag::Move | Flag::Look);
    }
    bool canUse() override {
        if (!wolf.isTamed() || wolf.isSitting() || wolf.isBaby() || wolf.dying) return false;
        if (--searchDelay > 0) return false;
        searchDelay = 5;
        current = findThreat();
        return current != nullptr;
    }
    bool canContinueToUse() override {
        if (!wolf.isTamed() || wolf.isSitting() || wolf.dying) return false;
        if (!stillValid(current)) return false;
        if (!current->hasTarget()) return false;
        return AiMath::distanceSqr(current->position, wolf.playerFeet()) <= 16.0f * 16.0f;
    }
    void start() override { recalc = 0; cooldown = 0; }
    void stop() override {
        current = nullptr;
        wolf.navigation.stop();
    }
    bool requiresUpdateEveryTick() const override { return true; }
    void tick() override {
        if (current == nullptr) return;
        wolf.lookControl.setLookAt(current->position.x, current->position.y + 0.6f,
                                   current->position.z, 30.0f, 30.0f);
        if (cooldown > 0) --cooldown;
        const float dx = current->position.x - wolf.position.x;
        const float dz = current->position.z - wolf.position.z;
        const float reach = (wolf.width + current->width) * 0.5f + 0.9f;
        const bool close = dx * dx + dz * dz <= reach * reach
            && std::abs(current->position.y - wolf.position.y) < 1.6f;
        if (close) {
            wolf.navigation.stop();
            if (cooldown <= 0) {
                cooldown = 20;
                const float length = std::sqrt(dx * dx + dz * dz);
                const float nx = length > 0.001f ? dx / length : 0.0f;
                const float nz = length > 0.001f ? dz / length : 0.0f;
                current->hurt(4.0f, Vec3{nx * 3.0f, 2.0f, nz * 3.0f});
            }
            return;
        }
        if (--recalc > 0) return;
        recalc = 5;
        wolf.navigation.moveTo(current->position, 1, 1.0f);
    }

private:
    static bool isDefendTarget(const Mob* mob) {
        const MobType type = mob->mobType();
        return type == MobType::Zombie || type == MobType::Spider || type == MobType::Skeleton;
    }
    // The pointer may belong to a mob that was removed: only trust it while it is registered.
    static bool stillValid(const Mob* mob) {
        if (mob == nullptr) return false;
        for (const Mob* other : Mob::registry()) {
            if (other == mob) return !mob->dying && !mob->dead;
        }
        return false;
    }
    Mob* findThreat() const {
        Mob* best = nullptr;
        float bestDistance = 20.0f * 20.0f;
        for (Mob* mob : Mob::registry()) {
            if (mob == &wolf || mob->dying || mob->dead || !mob->hasTarget()
                || !isDefendTarget(mob)) {
                continue;
            }
            if (AiMath::distanceSqr(mob->position, wolf.playerFeet()) > 14.0f * 14.0f) continue;
            if (std::abs(mob->position.y - wolf.position.y) > 8.0f) continue;
            const float distance = AiMath::distanceSqr(mob->position, wolf.position);
            if (distance < bestDistance) {
                bestDistance = distance;
                best = mob;
            }
        }
        return best;
    }

    Wolf& wolf;
    Mob* current{nullptr};
    int searchDelay{0};
    int recalc{0};
    int cooldown{0};
};
'''

a1 = "\n}\n\nbool Wolf::isFood"
if t.count(a1) != 1:
    die("anchor (end of the tamed-goals namespace) not found exactly once.")
a2 = "    goalSelector.add<WolfFollowOwnerGoal>(6, *this);   // WOLF_TAME\n"
if t.count(a2) != 1:
    die("anchor (WolfFollowOwnerGoal registration) not found exactly once.")

t2 = t.replace(a1, "\n" + GOAL + "\n}\n\nbool Wolf::isFood", 1)
t2 = t2.replace(a2, "    goalSelector.add<WolfDefendOwnerGoal>(3, *this);   // WOLF_DEFEND\n" + a2, 1)

if dry:
    print(f"{MARK}: dry-run OK, would patch {p}"); sys.exit(0)
shutil.copy(p, str(p) + ".before_wolf_defend")
p.write_text(t2)
print(f"{MARK}: applied to {p}. Backup: {p}.before_wolf_defend")
