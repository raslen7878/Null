#pragma once

#include "entities/core/EndEntity.hpp"
#include "entities/ender_dragon/EnderDragonPhase.hpp"
#include "entities/render/EndSkinModel.hpp"

#include <array>
#include <cstddef>
#include <string>
#include <vector>

namespace end_dim {

// Indices of every named joint inside DragonRig::parts.
struct DragonRig {
    static constexpr std::size_t NeckSegments = 5;
    static constexpr std::size_t TailSegments = 12;
    static constexpr std::size_t Left = 0;   // -X side
    static constexpr std::size_t Right = 1;  // +X side

    std::vector<ModelPart> parts;
    std::size_t body{0};
    std::size_t head{0};
    std::size_t jaw{0};
    std::array<std::size_t, NeckSegments> neck{};
    std::array<std::size_t, TailSegments> tail{};
    std::array<std::size_t, 2> wing{};
    std::array<std::size_t, 2> wingTip{};
    std::array<std::size_t, 2> frontLeg{};
    std::array<std::size_t, 2> frontLegTip{};
    std::array<std::size_t, 2> frontFoot{};
    std::array<std::size_t, 2> rearLeg{};
    std::array<std::size_t, 2> rearLegTip{};
    std::array<std::size_t, 2> rearFoot{};
};

struct DragonFireball {
    Vec3 position{};
    Vec3 velocity{};
    float lifetime{5.0f};
};

// Builds the vanilla Ender Dragon skeleton (256x256 skin layout).
DragonRig buildDragonRig();

// Fills `poses` (one entry per rig part) for the given animation time.
void poseDragon(const DragonRig& rig, float time, std::vector<PartPose>& poses);

class EnderDragon final : public Entity {
public:
    EnderDragon(Vec3 feetPosition, const std::string& texturePath);

    void update(EntityWorldView& world, Vec3 playerPosition, float deltaTime) override;
    void draw(unsigned int shaderProgram) const override;
    EntityType entityType() const override { return EntityType::EnderDragon; }
    void setPreviewTime(float time) { previewTime = time; }
    void updateFlight(Vec3 playerPosition, float deltaTime);
    std::vector<DragonFireball> takeFireballs();
    bool consumeDiveHit();
    void onHurt(bool died) override;
    void setPhase(DragonPhase next);
    DragonPhase currentPhase() const { return phase; }
    // Top of the exit portal (feet position when the dragon lands).
    void setArena(Vec3 portalTop) { arena = portalTop; }
    void setCrystalsAlive(int count) { crystalsAlive = count; }

    bool modelIsValid() const { return model.isValid(); }

private:
    void steer(Vec3 target, float speed, float turnRate, float dt);

    DragonRig rig;
    SkinModel model;
    float previewTime{0.0f};
    float fireballCooldown{1.5f};
    bool diveHitPending{false};
    std::vector<DragonFireball> pendingFireballs;

    DragonPhase phase{DragonPhase::Holding};
    float phaseTimer{0.0f};
    float orbitAngle{0.0f};
    float flightSpeed{0.0f};
    float animSpeed{1.0f};
    int strafeCount{0};
    int holdCount{0};
    int crystalsAlive{10};
    float healTimer{0.0f};
    float maxHealth{200.0f};
    Vec3 arena{0.0f, 65.0f, 0.0f};
};

}
