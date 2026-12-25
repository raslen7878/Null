#pragma once

#include "Entity.hpp"
#include "EntityPhysics.hpp"

#include <cstdint>
#include <random>

namespace end_dim {

enum class EndermanState {
    Wandering,   // strolling about, minding its own business
    Staring,     // the player looked at it: stares back for a moment
    Angry,       // chases the player and teleports around them
    Dying
};

// The Enderman's brain: strolls around, turns on whoever looks it in the eye,
// then hunts them, teleporting when hurt, stuck or far away.
class EndermanBrain {
public:
    explicit EndermanBrain(std::uint64_t seed);

    // Decides what to do and walks/falls the body for deltaTime seconds.
    void update(WalkBody& body, float deltaTime, const EntityContext& context);
    // It was hit: it gets angry and may teleport away from the blow.
    void hurt() { hurtPending = true; }
    void die() { currentState = EndermanState::Dying; }

    EndermanState state() const { return currentState; }
    bool mouthOpen() const {
        return currentState == EndermanState::Staring || currentState == EndermanState::Angry;
    }

    // One-shot events, for sounds and particles.
    bool takeStare() { return take(stareEvent); }
    bool takeScream() { return take(screamEvent); }
    bool takeIdle() { return take(idleEvent); }
    bool takeTeleport(Vec3& from, Vec3& to);

    // True when the player's eyes look straight at the creature's head with a
    // clear line of sight (the original game's rule: within a hair of dead centre).
    static bool isStaredAt(Vec3 playerEye, Vec3 playerLook, Vec3 head, const SolidQuery& isSolid);

private:
    EndermanState currentState{EndermanState::Wandering};
    float stateTime{0.0f};
    float wanderTimer{0.0f};
    bool walking{false};
    float heading{0.0f};
    float idleTimer{0.0f};
    float teleportTimer{0.0f};
    float screamTimer{0.0f};
    float stuckTime{0.0f};
    float farTime{0.0f};
    bool hurtPending{false};
    bool stareEvent{false};
    bool screamEvent{false};
    bool idleEvent{false};
    bool teleportEvent{false};
    Vec3 teleportFrom{};
    Vec3 teleportTo{};
    std::mt19937 random;

    static bool take(bool& flag) {
        const bool value = flag;
        flag = false;
        return value;
    }
    float uniform(float low, float high);
    void enter(EndermanState state);
    bool teleportNear(WalkBody& body, Vec3 around, float minRadius, float maxRadius,
                      const EntityContext& context);
    bool groundAhead(const WalkBody& body, float dirX, float dirZ, const SolidQuery& isSolid) const;
    void face(WalkBody& body, float targetYaw, float rate, float deltaTime) const;
};

}
