// MOBAI-FRAMEWORK
#pragma once

#include <cstdint>

// A behaviour a mob can run (walk around, attack, look at the player ...).
// Same contract as Minecraft: the GoalSelector asks canUse() to start it, canContinueToUse()
// to keep it, and lets goals that use the same control flag (move/look/jump/target)
// replace each other by priority.
class Goal {
  public:
    enum Flag : std::uint8_t { Move = 1, Look = 2, Jump = 4, Target = 8 };

    virtual ~Goal() = default;

    virtual bool canUse() = 0;
    virtual bool canContinueToUse() {
        return canUse();
    }
    virtual bool isInterruptable() const {
        return true;
    }
    virtual void start() {}
    virtual void stop() {}
    // false: only ticked on the "full" selector ticks (every 2nd AI tick, like vanilla).
    virtual bool requiresUpdateEveryTick() const {
        return false;
    }
    virtual void tick() {}

    std::uint8_t flags() const {
        return flagMask;
    }

  protected:
    void setFlags(std::uint8_t flags) {
        flagMask = flags;
    }

    // The selector runs every 2nd AI tick, so delays are halved (rounded up).
    static int reducedTickDelay(int ticks) {
        return (ticks + 1) / 2;
    }
    int adjustedTickDelay(int ticks) const {
        return requiresUpdateEveryTick() ? ticks : reducedTickDelay(ticks);
    }

  private:
    std::uint8_t flagMask{0};
};
