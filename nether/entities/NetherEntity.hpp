#pragma once

#include "../NetherPlayer.hpp"
#include "EntityType.hpp"

#include <functional>
#include <memory>
#include <vector>

namespace nether {

class NetherEntity;

using BlockQuery = std::function<bool(int, int, int)>;

// What an entity may know about the world and the player while it thinks.
// Built once per frame by the game. Unloaded chunks must read as solid.
struct EntityContext {
    Vec3 playerPosition{};          // feet
    Vec3 playerEye{};
    bool playerWearsGold{false};    // piglins ignore such a player
    BlockQuery solidAt;
    BlockQuery liquidAt;            // lava; may be empty
    // amount, horizontal direction from the attacker to the player. May be empty.
    std::function<void(float, Vec3)> damagePlayer;
    // Filled in by the entity manager. spawn: add an entity (it joins next frame).
    std::function<void(std::unique_ptr<NetherEntity>)> spawn;
    // Hurts every mob whose body is within `radius` of a point (blast, direct hit),
    // knocking it away from the point. skipType: an EntityType to leave out, or -1.
    // Returns how many were hurt.
    std::function<int(Vec3 at, float radius, float damage, int skipType)> damageMobsNear;
    // Provided by the game: an explosion at a point breaks the blocks around it.
    // Returns where fire can burn (the broken blocks that have ground below).
    std::function<std::vector<Vec3>(Vec3 at, float radius)> explodeBlocks;
};

class NetherEntity {
public:
    explicit NetherEntity(Vec3 feetPosition = {})
        : feetPosition(feetPosition) {}

    virtual ~NetherEntity() = default;

    NetherEntity(const NetherEntity&) = default;
    NetherEntity& operator=(const NetherEntity&) = default;

    virtual EntityType type() const = 0;

    // Old, world-less update (kept for tests and simple entities).
    virtual void update(float deltaTime, Vec3 playerPosition) = 0;

    // Full update with world access. Defaults to the old update.
    virtual void think(float deltaTime, const EntityContext& context) {
        update(deltaTime, context.playerPosition);
    }

    // Returns true when the hit landed. impulse is the knockback velocity.
    virtual bool hurt(float damage, Vec3 impulse) {
        (void)damage;
        (void)impulse;
        return false;
    }

    virtual float animationPhase() const {
        return 0.0f;
    }

    // Flying mobs return false. Projectiles that move themselves return false
    // from usesPhysics().
    // False for things a click must pass through (flames).
    virtual bool canBeHit() const { return true; }

    virtual bool affectedByGravity() const { return true; }
    virtual bool usesPhysics() const { return true; }

    Vec3 position() const { return feetPosition; }
    void setPosition(Vec3 position) { feetPosition = position; }

    float yaw() const { return yawDegrees; }
    void setYaw(float degrees) { yawDegrees = degrees; }

    float width() const { return entityWidth; }
    float height() const { return entityHeight; }

    bool isAlive() const { return alive; }
    void kill() { alive = false; }

    Vec3 velocity() const { return velocityVector; }
    void setVelocity(Vec3 value) { velocityVector = value; }

    bool isGrounded() const { return grounded; }
    void setGrounded(bool value) { grounded = value; }

    // True when the last physics step stopped it against a wall.
    bool isBlocked() const { return blockedHorizontally; }
    void setBlocked(bool value) { blockedHorizontally = value; }

    // Sounds queued since the last call; the game plays them.
    std::vector<MobSound> takeSounds() {
        std::vector<MobSound> result;
        result.swap(pendingSounds);
        return result;
    }

    // REDSTONE_NETHER_MOBS: set when the player's hit landed; the game gives loot and XP for such mobs.
    void markHitByPlayer() { hitByPlayerFlag = true; }
    bool wasHitByPlayer() const { return hitByPlayerFlag; }

protected:
    bool hitByPlayerFlag{false};   // REDSTONE_NETHER_MOBS
    void queueSound(MobSound sound) { pendingSounds.push_back(sound); }

    std::vector<MobSound> pendingSounds;
    Vec3 feetPosition{};
    Vec3 velocityVector{};
    bool grounded{false};
    bool blockedHorizontally{false};
    float yawDegrees{0.0f};
    float entityWidth{0.6f};
    float entityHeight{1.8f};
    bool alive{true};
};

} // namespace nether
