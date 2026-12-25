#pragma once

#include "EndChunk.hpp"
#include "EndPlayer.hpp"

#include <cstdint>
#include <vector>

namespace end_dim {

class EntityWorldView;

enum class EntityType : std::uint8_t {
    EnderDragon,
    Enderman,
    Shulker,
    Unknown
};

enum class EntitySound : std::uint8_t {
    DragonGrowl,
    DragonHit,
    DragonDeath,
    DragonWings,
    EndermanIdle,
    EndermanStare,
    EndermanHurt,
    EndermanDeath,
    EndermanTeleport,
    ShulkerOpen,
    ShulkerClose,
    ShulkerShoot,
    ShulkerHurt,
    ShulkerDeath
};

struct EntityDrop {
    Block block{Block::Air};
    int count{0};
};

class Entity {
public:
    static constexpr float HurtDuration = 0.4f;
    static constexpr float DeathDuration = 1.0f;

    Entity(Vec3 feetPosition, float width, float height, float maxHealth);
    virtual ~Entity() = default;

    virtual void update(EntityWorldView& world, Vec3 playerPosition, float deltaTime) = 0;
    virtual void draw(unsigned int shaderProgram) const { (void)shaderProgram; }
    virtual void onHurt(bool died) { (void)died; }
    virtual EntityType entityType() const { return EntityType::Unknown; }

    void hurt(float damage, Vec3 impulse);
    void tickTimers(float deltaTime);
    float deathProgress() const {
        return dying ? 1.0f - deathTimer / DeathDuration : 0.0f;
    }

    Vec3 position;
    Vec3 velocity{};
    Vec3 knockback{};
    float yaw{0.0f};
    float width;
    float height;
    float health;
    float hurtTimer{0.0f};
    float deathTimer{0.0f};
    bool grounded{false};
    bool collidedHorizontally{false};
    bool dying{false};
    bool dead{false};
    std::vector<EntitySound> pendingSounds;
    std::vector<EntityDrop> pendingDrops;
};

}
