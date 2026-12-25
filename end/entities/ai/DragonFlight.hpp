#pragma once

#include "Entity.hpp"

#include <cstdint>
#include <random>

namespace end_dim {

enum class DragonPhase {
    Circling,   // flying laps around the island
    Charging,   // diving at the player
    Strafing,   // flying at the player and shooting a fireball
    Landing,    // gliding down to the exit podium
    Perched,    // sitting on the podium (easy to hit)
    TakingOff,  // climbing back into the sky
    Dying
};

// Where the dragon is and how it moves.
struct DragonBody {
    Vec3 position;
    float yaw{0.0f};            // direction of travel, radians
    float pitch{0.0f};          // nose up > 0
    float roll{0.0f};           // banking in turns
    float speed{0.0f};          // horizontal blocks per second
    float verticalSpeed{0.0f};
};

// The dragon's brain: decides where to fly and moves the body there.
class DragonFlight {
public:
    explicit DragonFlight(std::uint64_t seed);

    void update(DragonBody& body, float deltaTime, const EntityContext& context);
    void beginDying();
    // Debug / scripted use: land now, whatever the crystals say.
    void requestLanding();

    // True once each time the dragon wants to shoot a fireball.
    bool takeFireRequest() {
        const bool requested = fireRequested;
        fireRequested = false;
        return requested;
    }

    DragonPhase phase() const { return currentPhase; }
    float timeInPhase() const { return phaseTime; }
    float dyingTime() const { return dyingElapsed; }
    bool finished() const { return currentPhase == DragonPhase::Dying && dyingElapsed >= DyingDuration; }

    // The death animation itself (after the dragon reached the podium).
    static constexpr float DyingDuration = 10.0f;
    // True from the moment the dragon starts to rise and break apart.
    bool deathAnimating() const { return currentPhase == DragonPhase::Dying && animating; }

private:
    DragonPhase currentPhase{DragonPhase::Circling};
    float phaseTime{0.0f};
    float totalTime{0.0f};
    float chargeTimer{0.0f};
    float landingCooldown{0.0f};
    float dyingElapsed{0.0f};
    bool passedTarget{false};
    bool animating{false};
    bool fireRequested{false};
    bool fired{false};
    std::mt19937 random;

    float uniform(float low, float high);
    void enter(DragonPhase phase);
    void steer(DragonBody& body, Vec3 target, float deltaTime, float targetSpeed,
               float turnRate, float climbRate) const;
};

}
