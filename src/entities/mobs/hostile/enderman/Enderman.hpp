#pragma once
// REDSTONE_ENDERMAN_VANILLA

#include "entities/core/Mob.hpp"
#include "entities/mobs/hostile/enderman/EndermanModel.hpp"

// Enderman after the real game (Enderman.java): see apply_enderman_vanilla.py for the rules.
class Enderman : public Mob {
  public:
    explicit Enderman(Vec3 feetPosition);

    MobType mobType() const override {
        return MobType::Enderman;
    }

    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    // main calls this every frame: true when it landed a hit since the last call.
    bool attackPlayer(Vec3 playerPosition) {
        (void)playerPosition;
        return takeAttack();
    }

    // main tells every enderman where the player's eyes are and where they look, and if it is day.
    static void setViewer(Vec3 eye, Vec3 forward) {
        viewerEye = eye;
        viewerForward = forward;
        viewerSet = true;
    }
    static void setDaylight(bool day) {
        daylight = day;
    }

    // Vanilla isBeingStaredBy: the crosshair is on its head (tolerance 0.025 / distance) and it can
    // see the player.
    bool isPlayerStaring();
    bool isCreepy() const {
        return hasTarget();
    } // the "angry" look

    // The block in its hands (Air = none) and where to draw it.
    Block carriedBlock() const {
        return carried;
    }
    Vec3 carriedPosition() const;

    // true once after each teleport (main spawns the portal particles).
    bool takeTeleport(Vec3& from, Vec3& to) {
        if (!teleported)
            return false;
        teleported = false;
        from = lastTeleportFrom;
        to = position;
        return true;
    }

    // Arrows, snowballs and pearls do not hurt it: it blinks away instead (64 tries).
    void dodgeProjectile();
    bool teleportRandom();        // one try, within 64 x 64 blocks (y +-32)
    bool teleportTowardsPlayer(); // 16 blocks toward the player (+-8 random)

  protected:
    void frameStart(World& world, float deltaTime) override;
    void customAiStep() override;
    void afterPhysics(float deltaTime) override;

  private:
    void registerGoals() override;
    bool teleportTo(float x, float y, float z);
    bool skyExposed() const;
    void tryPickUp();
    void tryPlace();

    static inline Vec3 viewerEye{0.0f, 0.0f, 0.0f};
    static inline Vec3 viewerForward{0.0f, 0.0f, 1.0f};
    static inline bool viewerSet{false};
    static inline bool daylight{false};

    float walkPhase{0.0f};
    float walkBlend{0.0f};
    float ageSeconds{0.0f};
    float ambientSoundTimer{4.0f};
    int waterTicks{0};
    bool wantTeleport{false};
    bool hadTarget{false};
    bool wasStaredAt{false};
    long targetSince{0};
    unsigned lastHurtStamp{0};
    bool teleported{false};
    Vec3 lastTeleportFrom{0.0f, 0.0f, 0.0f};
    Block carried{Block::Air};
};
