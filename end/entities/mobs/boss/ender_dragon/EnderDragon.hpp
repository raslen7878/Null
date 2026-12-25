#pragma once

#include "DragonFlight.hpp"
#include "Entity.hpp"
#include "Pose.hpp"

#include <algorithm>
#include <array>
#include <cstdint>

namespace end_dim {

struct DragonSegment {
    Vec3 position;
    float yaw{0.0f};
    float pitch{0.0f};
};

// Where every moving piece currently is. The model draws from it and the
// hit tests read it, so the two always agree.
struct DragonSkeleton {
    static constexpr int NeckSegments = 5;
    static constexpr int TailSegments = 12;

    Pose model;                                       // body frame (y down, like the model)
    std::array<DragonSegment, NeckSegments> neck;
    DragonSegment head;
    std::array<DragonSegment, TailSegments> tail;
};

class EnderDragon : public Entity {
public:
    static constexpr float MaxHealth = 200.0f;

    EnderDragon(Vec3 start, std::uint64_t seed = 1);

    void update(float deltaTime, const EntityContext& context) override;
    bool removable() const override { return flight.finished(); }

    // --- combat --------------------------------------------------------
    // False while it is still invulnerable from the last hit, or dying.
    bool damage(float amount, bool headshot);
    // It lost the crystal that was healing it.
    void crystalBlast();
    bool raycast(Vec3 origin, Vec3 direction, float maxDistance, float& hitDistance,
                 bool& headHit) const;

    float health() const { return currentHealth; }
    // For demos and tests: set the health directly / make the dragon land now.
    void debugSetHealth(float value) { currentHealth = std::clamp(value, 0.0f, MaxHealth); }
    void debugLandNow() { flight.requestLanding(); }
    bool dying() const { return flight.phase() == DragonPhase::Dying; }
    // True once each time it shot a fireball (to play a sound).
    bool takeFireEvent() {
        const bool fired = fireEvent;
        fireEvent = false;
        return fired;
    }
    bool deathAnimating() const { return flight.deathAnimating(); }
    DragonPhase phase() const { return flight.phase(); }
    // Index into EntityContext::crystalPositions of the crystal healing it, or -1.
    int healingCrystal() const { return healingIndex; }

    // --- for drawing ---------------------------------------------------
    const DragonBody& body() const { return flightBody; }
    DragonSkeleton skeleton() const;
    float flapPhase() const { return flap; }
    float jawOpen() const { return jaw; }
    float legsDown() const { return legs; }
    float hurtFlash() const { return hurtTimer > 0.0f ? hurtTimer / HurtDuration : 0.0f; }
    // Animation state (all 0..1 unless noted).
    float animationTime() const { return animClock; }                       // seconds
    float roar() const;       // head thrown back, jaw wide: peaks mid-roar
    float recoil() const;     // the head kicks back after shooting a fireball
    float wingFold() const { return wingFoldAmount; }   // 1 = wings folded down (perched)
    float dyingProgress() const { return flight.dyingTime() / DragonFlight::DyingDuration; }
    Vec3 beamTarget() const;   // where the healing beam ends: the middle of the body

private:
    struct HistorySample {
        float yaw;
        float pitch;
    };

    static constexpr float HurtDuration = 0.5f;
    static constexpr float RoarDuration = 1.2f;
    static constexpr float RecoilDuration = 0.35f;
    static constexpr float HistoryInterval = 0.05f;
    static constexpr int HistorySize = 96;

    DragonFlight flight;
    DragonBody flightBody;
    float currentHealth{MaxHealth};
    float hurtTimer{0.0f};
    float healTimer{0.0f};
    int healingIndex{-1};
    bool fireEvent{false};
    float animClock{0.0f};
    float roarTimer{0.0f};
    float recoilTimer{0.0f};
    float wingFoldAmount{0.0f};
    DragonPhase previousPhase{DragonPhase::Circling};
    float flap{0.0f};
    float jaw{0.05f};
    float legs{0.0f};
    float headYaw{0.0f};     // relative to the body
    float headPitch{0.0f};
    std::array<HistorySample, HistorySize> history{};
    int historyHead{0};
    float historyTimer{0.0f};

    HistorySample sampleHistory(float secondsAgo) const;
};

}
