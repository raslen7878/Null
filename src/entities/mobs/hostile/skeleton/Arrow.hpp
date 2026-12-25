#pragma once
#include <cstdint> // REDSTONE_TRIDENT_ENCHANTS

#include "entities/core/Entity.hpp"

// SKELETON: shared by the skeleton (it aims) and the arrow (it flies), so they always agree.
namespace ArrowPhysics {
constexpr float Speed = 26.0f;       // blocks per second
constexpr float Gravity = 14.0f;     // blocks per second squared (a gentle arc)
constexpr float Lifetime = 8.0f;     // seconds in the air
constexpr float StuckSeconds = 3.0f; // how long an arrow stays in a wall
} // namespace ArrowPhysics

// The projectile a skeleton shoots. `position` is its centre. It hurts only the player.
class Arrow : public Entity {
  public:
    // PLAYER_BOW: shotByPlayer arrows ignore the player and are checked against mobs by main.
    Arrow(Vec3 center, Vec3 launchVelocity, bool shotByPlayer = false, float hitDamage = 0.0f);

    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    MobType mobType() const override {
        return MobType::Arrow;
    }

    // True once, when the arrow reached the player (the caller applies the damage).
    bool takeHit();

    // PLAYER_BOW
    bool isPlayerShot() const {
        return playerShot;
    }
    bool inFlight() const {
        return !hit && !stuck && !dead;
    }
    float damage() const {
        return shotDamage;
    }
    void impact(); // the arrow reached a mob: it disappears
    // BOW_PICKUP_DURABILITY: a player's arrow stuck in a block can be picked up again
    bool pickable() const {
        return playerShot && stuck && !dead && age - endAge > 0.3f;
    }
    void collect() {
        dead = true;
    }
    // REDSTONE_STRAY_ARROWS: an arrow shot by a stray slows the player it hits
    void setSlowing(bool on) {
        slowing = on;
    }
    bool slows() const {
        return slowing;
    }
    // REDSTONE_DROWNED_TRIDENT: a trident thrown by a drowned hits harder
    static void releaseTridentModel(); // REDSTONE_TRIDENT_MODEL
    void setTrident(bool on) {
        trident = on;
    }
    bool isTrident() const {
        return trident;
    }
    // REDSTONE_TRIDENT_ENCHANTS
    void setTridentEnchants(int loyalty, int impaling) {
        loyalty_ = static_cast<std::uint8_t>(loyalty);
        impaling_ = static_cast<std::uint8_t>(impaling);
    }
    int loyaltyLevel() const {
        return loyalty_;
    }
    int impalingLevel() const {
        return impaling_;
    }
    float stuckSeconds{0.0f}; // seconds a Loyalty trident has been lying still
    // PROJECTILE_RULES: who shot it (MobType::Unknown = nobody) and how hard it hits a mob.
    void setShooter(MobType type, float damageToMobs = 0.0f) {
        shooter = type;
        if (damageToMobs > 0.0f)
            shotDamage = damageToMobs;
    }
    MobType shooterType() const {
        return shooter;
    }
    // SNOWMAN: a snowball flies like an arrow but ignores the player, melts on blocks, no bow sound.
    void setSnowball(bool on) {
        snowball = on;
    }
    bool isSnowball() const {
        return snowball;
    }
    // Shot by a mob (not the player): main hurts the mobs ProjectileRules allows.
    bool isMobShot() const {
        return !playerShot && shooter != MobType::Unknown;
    }
    Vec3 previousPosition{0.0f, 0.0f, 0.0f}; // where it was at the start of the last update

  private:
    void updateFlight(World& world, Vec3 playerPosition, float deltaTime); // SNOWMAN
    bool snowball{false};
    bool playerShot{false};
    float shotDamage{0.0f};
    float age{0.0f};
    float endAge{0.0f};
    bool stuck{false};
    bool hit{false};
    bool hitTaken{false};
    bool slowing{false}; // REDSTONE_STRAY_ARROWS
    bool trident{false}; // REDSTONE_DROWNED_TRIDENT
    std::uint8_t loyalty_{0}; // REDSTONE_TRIDENT_ENCHANTS
    std::uint8_t impaling_{0};
    MobType shooter{MobType::Unknown}; // PROJECTILE_RULES
};
