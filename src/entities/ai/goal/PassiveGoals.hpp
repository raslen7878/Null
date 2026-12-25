// MOBAI-FRAMEWORK (passive animals)
#pragma once

#include "World.hpp"
#include "entities/ai/goal/Goal.hpp"
#include "entities/core/Mob.hpp"

#include <cmath>

// ---- PanicGoal ------------------------------------------------------------------------
// Run away when hurt. The animal calls trigger() from onHurt(): it then runs along paths
// leading away from the attacker (with a little wobble) until the panic time is over.
class PanicGoal : public Goal {
  public:
    PanicGoal(Mob& owner, float speed) : mob(owner), speedModifier(speed) {
        setFlags(Flag::Move);
    }

    // awayX/awayZ: direction to run in (0, 0 = a random direction); ticks = AI ticks (20/s).
    void trigger(float awayX, float awayZ, int ticks) {
        baseAngle = (awayX != 0.0f || awayZ != 0.0f) ? std::atan2(awayX, awayZ)
                                                     : AiMath::randomRange(0.0f, 6.2831853f);
        remaining = ticks;
        repickIn = 0;
    }
    bool isPanicking() const {
        return remaining > 0;
    }

    bool canUse() override {
        return remaining > 0;
    }
    bool canContinueToUse() override {
        return remaining > 0;
    }
    bool requiresUpdateEveryTick() const override {
        return true;
    }
    void start() override {
        repickIn = 0;
    }
    void stop() override {
        mob.navigation.stop();
    }

    void tick() override {
        if (--remaining <= 0)
            return;
        if (--repickIn <= 0 || mob.navigation.isDone()) {
            repickIn = 10;
            runSomewhere();
        }
    }

  private:
    Mob& mob;
    float speedModifier;
    float baseAngle{0.0f};
    int remaining{0};
    int repickIn{0};

    void runSomewhere() {
        const World& world = mob.world();
        const int baseY = static_cast<int>(std::floor(mob.position.y + 0.1f));
        for (int attempt = 0; attempt < 8; ++attempt) {
            const float angle = baseAngle + AiMath::randomRange(-0.7f, 0.7f);
            const float distance = AiMath::randomRange(5.0f, 9.0f);
            const int x = static_cast<int>(std::floor(mob.position.x + std::sin(angle) * distance));
            const int z = static_cast<int>(std::floor(mob.position.z + std::cos(angle) * distance));
            if (!world.isChunkLoadedAt(x, z))
                continue;
            for (int y = baseY + 3; y >= baseY - 7; --y) {
                if (world.isSolidAtBlock(x, y, z) || world.isSolidAtBlock(x, y + 1, z) ||
                    !world.isSolidAtBlock(x, y - 1, z)) {
                    continue;
                }
                Block block = Block::Air;
                if (world.tryGetBlockAtWorld(x, y, z, block) && isWaterBlock(block))
                    break;
                const Vec3 spot{static_cast<float>(x) + 0.5f, static_cast<float>(y),
                                static_cast<float>(z) + 0.5f};
                if (mob.navigation.moveTo(spot, 0, speedModifier))
                    return;
                break;
            }
        }
        // No path (in the air, boxed in ...): just run straight away from the attacker.
        mob.moveControl.setWantedPosition(
            mob.position.x + std::sin(baseAngle) * 3.0f, mob.position.y,
            mob.position.z + std::cos(baseAngle) * 3.0f, speedModifier);
    }
};

// ---- GrazeGoal ------------------------------------------------------------------------
// Stand still with the head down for 2-4 s, then wait 6-16 s before the next time.
// The animal owns the GrazeState (its cooldown is counted down in PassiveMob::customAiStep).
struct GrazeState {
    int cooldownTicks{100};
    int remainingTicks{0};
    bool grazing{false};
};

class GrazeGoal : public Goal {
  public:
    GrazeGoal(Mob& owner, GrazeState& graze) : mob(owner), state(graze) {
        setFlags(Flag::Move | Flag::Look);
    }
    bool canUse() override {
        return state.cooldownTicks <= 0 && mob.grounded;
    }
    bool canContinueToUse() override {
        return state.remainingTicks > 0;
    }
    bool requiresUpdateEveryTick() const override {
        return true;
    }
    void start() override {
        state.grazing = true;
        state.remainingTicks = 40 + AiMath::randomInt(41);
        mob.navigation.stop();
    }
    void tick() override {
        --state.remainingTicks;
    }
    void stop() override {
        state.grazing = false;
        state.remainingTicks = 0;
        state.cooldownTicks = 120 + AiMath::randomInt(201);
    }

  private:
    Mob& mob;
    GrazeState& state;
};
