#pragma once

#include "Entity.hpp"
#include "Pose.hpp"

#include <cstdint>
#include <functional>

namespace end_dim {

// What happened to a shulker since the last look (for sounds).
struct ShulkerEvents {
    bool open{false};
    bool close{false};
    bool shoot{false};
    bool ambient{false};
    bool hurt{false};         // hit while the lid is open
    bool hurtClosed{false};   // hit while it is shut (a dull sound)
    bool death{false};
    bool teleport{false};     // it hopped to another wall
};

// Where the shell is stuck: 0 floor, 1 ceiling, 2 wall at -z, 3 wall at +z, 4 wall at -x, 5 wall at +x.
// Puts the model (drawn like the Enderman's: y down, flipped upright) with its feet on that face of the cell.
Pose shulkerRootPose(int attach, Vec3 cellCentre);
// The way the lid opens: a unit vector pointing away from the wall.
Vec3 shulkerLidDirection(int attach);

class Shulker : public Entity {
public:
    static constexpr float MaxHealth = 30.0f;
    static constexpr float DeathDuration = 0.9f;
    static constexpr float SightRange = 18.0f;

    Shulker(int cellX, int cellY, int cellZ, int attach, std::uint64_t seed);

    // The wall a shulker in this cell sticks to (the floor when there is a choice).
    static int chooseAttach(const std::function<bool(int, int, int)>& isSolid, int x, int y, int z);

    void update(float deltaTime, const EntityContext& context) override;
    bool removable() const override { return dyingTime >= DeathDuration; }

    // False while it is still invulnerable from the last hit, or dying. A shut shell takes much less.
    bool damage(float amount);
    bool raycast(Vec3 origin, Vec3 direction, float maxDistance, float& hitDistance) const;

    ShulkerEvents takeEvents();
    bool dying() const { return currentHealth <= 0.0f; }
    float health() const { return currentHealth; }

    // --- for drawing ---------------------------------------------------
    int attach() const { return stuck; }
    float peek() const { return peekAmount; }                       // 0 shut .. 1 wide open
    float hurtFlash() const { return hurtTimer > 0.0f ? hurtTimer / HurtDuration : 0.0f; }
    float headYaw() const { return headYawValue; }
    float headPitch() const { return headPitchValue; }
    float animationTime() const { return clock; }
    float dyingProgress() const { return std::min(1.0f, dyingTime / DeathDuration); }
    // The cell it was placed in by the city (it keeps this when it hops to another wall).
    int homeX() const { return hx; }
    int homeY() const { return hy; }
    int homeZ() const { return hz; }

private:
    static constexpr float HurtDuration = 0.5f;

    int cx;
    int cy;
    int cz;
    int stuck;
    int hx;
    int hy;
    int hz;
    float currentHealth{MaxHealth};
    float hurtTimer{0.0f};
    float dyingTime{0.0f};
    float peekAmount{0.0f};
    float clock{0.0f};
    float lostTime{9.0f};
    float shootTimer{0.8f};
    float flinchTime{0.0f};
    float ambientTimer{4.0f};
    float headYawValue{0.0f};
    float headPitchValue{0.0f};
    bool wantOpen{false};
    bool teleportPending{false};
    std::uint32_t randomState;
    ShulkerEvents events;

    float random01();
    bool tryTeleport(const EntityContext& context);
    Vec3 centre() const {
        return Vec3{static_cast<float>(cx) + 0.5f, static_cast<float>(cy) + 0.5f,
                    static_cast<float>(cz) + 0.5f};
    }
};

}
