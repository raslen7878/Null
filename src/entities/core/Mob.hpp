// MOBAI-FRAMEWORK
#pragma once

#include "entities/ai/AiMath.hpp"
#include "entities/ai/control/MobControls.hpp"
#include "entities/ai/goal/GoalSelector.hpp"
#include "entities/ai/navigation/PathNavigation.hpp"
#include "entities/core/Entity.hpp"

#include <vector>

// Base class for mobs driven by goals (Minecraft style):
//
//   targetSelector  -> decides WHO the mob is after (HurtByTargetGoal, NearestAttackable...)
//   goalSelector    -> decides WHAT it does (attack, stroll, look around...)
//   navigation      -> A* path + path following
//   move/look/jump  -> turn requests into speed, direction, head rotation and jumps
//
// The AI runs on a fixed 20 Hz clock (like Minecraft ticks) no matter the frame rate;
// physics, turning and animation run every frame. The only target a mob can have is the
// player (position given to update()).
//
// Subclass checklist: set the attributes in the constructor, add goals in registerGoals()
// (call it at the END of the derived constructor), override the hooks you need.
class Mob : public Entity {
  public:
    static constexpr float AiTickSeconds = 0.05f;
    static constexpr float MaxUpStep = 0.6f;
    static constexpr float MaxHeadYawFromBody = 75.0f;
    static constexpr float MaxHeadPitch = 40.0f;
    // main can flip this to false while the player is in creative mode (no targeting).
    static inline bool PlayerTargetable = true;
    // INVISIBILITY: 1 = normal. Multiplies the distance at which a mob notices the player
    // when it picks a new target (a mob already chasing you keeps going). main sets it.
    static inline float PlayerDetectionScale = 1.0f;

    Mob(Vec3 feetPosition, float entityWidth, float entityHeight, float maxHealth);
    ~Mob() override;
    Mob(const Mob&) = delete;
    Mob& operator=(const Mob&) = delete;

    void update(World& world, Vec3 playerPosition, float deltaTime) final;

    // ---- attributes (set in the derived constructor) ----
    float movementSpeed{3.0f}; // blocks/second at speed modifier 1.0
    float followRange{16.0f};  // how far the target goals look for the player
    float eyeHeight{1.5f};
    float jumpSpeed{8.5f};
    float turnSpeed{360.0f};   // body turning, degrees per second
    float attackReach{0.828f}; // melee reach added around the hitbox (vanilla value)
    int attackIntervalTicks{20};
    bool wideBody{false};           // paths keep away from walls (spider)
    bool autoJumpOnCollision{true}; // jump when walking into a wall (1-block steps)

    // ---- the AI parts ----
    GoalSelector goalSelector;
    GoalSelector targetSelector;
    MoveControl moveControl;
    LookControl lookControl;
    JumpControl jumpControl;
    PathNavigation navigation;

    // ---- outputs of the controls (read by locomotion) ----
    float moveSpeed{0.0f}; // blocks/second, 0 = no movement wanted
    float moveDirX{0.0f};
    float moveDirZ{1.0f};
    bool jumping{false};
    bool leaping{false};   // set by LeapAtTargetGoal while it is in the air
    float headYaw{0.0f};   // world yaw of the head, degrees
    float headPitch{0.0f}; // + = looking down
    float wantedHeadYaw{0.0f};
    float wantedHeadPitch{0.0f};
    float headYawSpeed{200.0f}; // degrees per second
    float headPitchSpeed{200.0f};

    // ---- target (always the player) ----
    bool hasTarget() const {
        return targeting;
    }
    void setTarget(bool on) {
        targeting = on;
    }
    void clearTarget() {
        targeting = false;
    }
    Vec3 targetFeet() const {
        return playerFeetPosition;
    }

    // ---- queries ----
    World& world() const {
        return *worldPointer;
    }
    Vec3 playerFeet() const {
        return playerFeetPosition;
    }
    Vec3 eyePosition() const {
        return {position.x, position.y + eyeHeight, position.z};
    }
    long aiTime() const {
        return aiTickCount;
    }
    // 0..1: how far the 20 Hz clock is into the next tick (for smooth animations).
    float aiPartial() const {
        return aiAccumulator / AiTickSeconds;
    }
    bool isInWater() const {
        return inWaterCached;
    }
    bool isMoving() const {
        return moveSpeed > 0.0001f;
    }
    bool isAggressive() const {
        return aggressive;
    }
    void setAggressive(bool value) {
        aggressive = value;
    }
    bool hasLineOfSightToPlayer();
    bool isWithinMeleeAttackRange() const;

    // A goal calls queueAttack(); main applies the damage by calling the mob's attackPlayer().
    void queueAttack() {
        pendingAttack = true;
    }
    bool takeAttack() {
        const bool value = pendingAttack;
        pendingAttack = false;
        return value;
    }

    // Head rotation relative to the body, ready for the model (+ yaw turns toward +X).
    float relativeHeadYaw() const;
    float modelHeadPitch() const;

    // All living mobs (used by HurtByTargetGoal to alert neighbours of the same kind).
    static std::vector<Mob*>& registry() {
        // Never destroyed on purpose: mobs owned by a static/global manager may be deleted
        // after this function's statics would otherwise be gone at program exit.
        static std::vector<Mob*>& list = *new std::vector<Mob*>();
        return list;
    }

  protected:
    virtual void registerGoals() {}
    // Per frame, before the AI ticks (environment checks, skin selection...).
    virtual void frameStart(World& world, float deltaTime) {
        (void)world;
        (void)deltaTime;
    }
    // Per AI tick (20 Hz), after navigation and before the controls run.
    virtual void customAiStep();
    // Per frame, after locomotion and just before physics (climbing, special velocity).
    virtual void beforePhysics(float deltaTime) {
        (void)deltaTime;
    }
    // Per frame, after physics (walk animation, footsteps, ambient sounds).
    virtual void afterPhysics(float deltaTime) {
        (void)deltaTime;
    }
    virtual void whileDying(float deltaTime) {
        (void)deltaTime;
    }
    // true: skip everything (an exploded creeper waiting to be removed).
    virtual bool isAiFrozen() const {
        return false;
    }

  private:
    World* worldPointer{nullptr};
    Vec3 playerFeetPosition{0.0f, 0.0f, 0.0f};
    bool targeting{false};
    bool aggressive{false};
    bool pendingAttack{false};
    bool inWaterCached{false};
    bool rotationsInitialised{false};
    float aiAccumulator{0.0f};
    long aiTickCount{0};
    int aiOffset{0};
    long losCacheTick{-1};
    bool losCache{false};

    void serverAiStep();
    void updateRotations(float deltaTime);
    void applyLocomotion(float deltaTime);
    bool computeInWater() const;
};

#include "entities/core/MobImpl.hpp"
