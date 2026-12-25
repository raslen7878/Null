// VILLAGER-TRADES-UI
#pragma once

#include "entities/ai/goal/Goal.hpp"
#include "entities/core/Mob.hpp"
#include "entities/mobs/passive/villager/Villager.hpp"

// While a player has the trading screen open the villager stands still and looks at them.
class TradeWithPlayerGoal : public Goal {
public:
    explicit TradeWithPlayerGoal(Villager& owner) : villager(owner) {
        setFlags(Flag::Move | Flag::Look);
    }

    bool canUse() override { return villager.isTrading(); }
    bool canContinueToUse() override { return villager.isTrading(); }
    bool requiresUpdateEveryTick() const override { return true; }
    void start() override { villager.navigation.stop(); }
    void tick() override {
        const Vec3 player = villager.playerFeet();
        villager.lookControl.setLookAt(player.x, player.y + 1.62f, player.z);
    }

private:
    Villager& villager;
};
