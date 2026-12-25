#pragma once

#include "entities/core/Entity.hpp"

class Bee : public Entity {
  public:
    explicit Bee(Vec3 position);
    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    bool attackPlayer(Vec3 playerPosition);
    // BEE_ANGER: the bee chases and stings the player for `seconds` (never shortens an anger it
    // already has)
    void anger(float seconds);
    MobType mobType() const override {
        return MobType::Bee;
    }

  private:
    Vec3 flightDirection{};
    float directionTimer{0.0f};
    float soundTimer{0.0f};
    float wingPhase{0.0f};
    float angryTimer{0.0f};
    float stingCooldown{0.0f};
    // BEE_ALARM: shared by all bees. Hurting a bee raises the alarm (a new serial number and the
    // place); every bee reacts once to each serial it has not seen yet.
    static inline int alarmSerial{0};
    static inline Vec3 alarmPosition{};
    int seenAlarm{0};
    // BEE_STING_DEATH: a bee that stung dies when stungTimer runs out (its own death is no alarm)
    bool hasStung{false};
    float stungTimer{0.0f};
    bool stingDeath{false};
};
