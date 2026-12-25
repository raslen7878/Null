#pragma once

#include "NetherBlazeModel.hpp"
#include "../../../entities/NetherEntity.hpp"

namespace nether {

// The little blaze that spins inside a blaze spawner's cage. It is only for show:
// it cannot be hit and does not move. The game creates one for every spawner near
// the player and removes it when the spawner is broken or far away.
class NetherSpawnerBlaze final : public NetherEntity {
public:
    static constexpr float Scale = 0.3f;
    // Feet are this far above the floor of the spawner's cell, so its head is in the middle of it.
    static constexpr float FeetAboveCell = 0.5f - 1.5f * Scale;

    explicit NetherSpawnerBlaze(Vec3 feetPosition = {});

    EntityType type() const override { return EntityType::SpawnerBlaze; }

    void update(float deltaTime, Vec3 playerPosition) override;
    void think(float deltaTime, const EntityContext& context) override;

    bool canBeHit() const override { return false; }
    bool affectedByGravity() const override { return false; }
    bool usesPhysics() const override { return false; }

    BlazePose pose() const;

private:
    float lifeTime{0.0f};
};

} // namespace nether
