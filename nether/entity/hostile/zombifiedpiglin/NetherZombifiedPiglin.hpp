#pragma once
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
