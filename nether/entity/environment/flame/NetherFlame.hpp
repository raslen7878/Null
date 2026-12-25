#pragma once

#include "NetherFlameModel.hpp"
#include "../../../entities/NetherEntity.hpp"

namespace nether {

// A fire burning on the ground after an explosion. It burns for a while,
// hurts whoever stands in it and dies down.
class NetherFlame final : public NetherEntity {
public:
    explicit NetherFlame(Vec3 feetPosition = {});

    EntityType type() const override { return EntityType::Flame; }

    void update(float deltaTime, Vec3 playerPosition) override;
    void think(float deltaTime, const EntityContext& context) override;

    bool canBeHit() const override { return false; }
    bool affectedByGravity() const override { return false; }
    bool usesPhysics() const override { return false; }

    FlamePose pose() const;

private:
    float age{0.0f};
    float life{12.0f};
    float burnTimer{0.0f};
};

} // namespace nether
