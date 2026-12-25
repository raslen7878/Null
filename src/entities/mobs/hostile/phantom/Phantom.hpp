#pragma once
// REDSTONE_PHANTOM

#include "entities/core/Entity.hpp"
#include "entities/mobs/hostile/phantom/PhantomModel.hpp"

// The vanilla phantom: no gravity, no pathfinding. It circles around an anchor point high above
// its prey (CIRCLE), then dives at the player (SWOOP), bites once and starts over.
class Phantom : public Entity {
  public:
    // false: no natural phantoms (vanilla gamerule doInsomnia / spawn_phantoms)
    static inline bool Insomnia{true};
    // Seconds since the player last slept; main adds the time and a bed sets it to 0.
    static inline float timeSinceRest{0.0f};
    // 3 day cycles without sleep before they start to come.
    static constexpr float RestSeconds = 1800.0f;

    explicit Phantom(Vec3 feetPosition);

    MobType mobType() const override {
        return MobType::Phantom;
    }

    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    // main calls this every frame: true when it bit the player since the last call.
    bool attackPlayer(Vec3 playerPosition) {
        (void)playerPosition;
        const bool value = pendingHit;
        pendingHit = false;
        return value;
    }

    // main tells every phantom whether it is day (they burn under open sky).
    static void setDaylight(bool value) {
        daylight = value;
    }

  private:
    enum class Phase { Circle, Swoop };

    static inline bool daylight{false};

    World* worldPointer{nullptr};
    Vec3 playerFeet{0.0f, 0.0f, 0.0f};
    Vec3 moveTarget{0.0f, 0.0f, 0.0f};
    Vec3 anchor{0.0f, 0.0f, 0.0f};
    Vec3 flight{0.0f, 0.0f, 0.0f}; // blocks per AI tick
    Phase phase{Phase::Circle};
    float heading{0.0f}; // degrees, direction (cos, sin) in (x, z)
    float speed{0.1f};
    float pitchUp{0.0f}; // degrees, + = climbing
    float renderYaw{0.0f};
    float renderPitch{0.0f};
    float accumulator{0.0f};
    float ageSeconds{0.0f};
    float burnTimer{0.0f};
    int flapOffset{0};
    int tickParity{0};
    bool initialised{false};
    bool pendingHit{false};
    int idleSoundTicks{140}; // REDSTONE_MOB_SOUNDS

    // the goals of vanilla Phantom, written as one small state machine
    bool targeting{false};
    int nextScan{10};
    bool strategyOn{false};
    bool sweepOn{false};
    bool circleOn{false};
    int nextSweepTick{0};
    float circleAngle{0.0f};
    float circleDistance{8.0f};
    float circleHeight{0.0f};
    float circleClockwise{1.0f};

    void aiTick();
    void goalStep();
    void moveControlTick();
    void setAnchorAboveTarget();
    void selectNext();
    bool skyExposed() const;
    bool overlapsPlayer() const;
    bool emptyBlock(int x, int y, int z) const;
};
