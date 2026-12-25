#pragma once

// IRON_GOLEM (MOBAI-FRAMEWORK, header-only).
//   * neutral toward the player; if you hit it, it hunts you (HurtByTargetGoal) and each punch
//     hurts 7.5-22.5 and flings you up (main applies that: see IronGolem::attackPlayer)
//   * attacks nearby monsters by itself (AttackNearbyMonstersGoal): zombies, skeletons, spiders,
//     slimes, witches - NOT creepers (like vanilla)
//   * 100 health, no knockback, 3-5 iron ingots and 0-2 poppies when it dies
// The framework's only built-in target is the player, so the golem's attacks on monsters are done
// by the goal below, straight through Entity::hurt().

#include "entities/ai/goal/CommonGoals.hpp"
#include "entities/ai/goal/target/TargetGoals.hpp"
#include "entities/core/Mob.hpp"
#include "entities/mobs/passive/irongolem/IronGolemModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <functional>
#include <utility>

namespace IronGolemTuning {
constexpr float Width = 1.4f;
constexpr float Height = 2.7f;
constexpr float Health = 100.0f;
constexpr float ChaseSpeed = 3.8f; // blocks/second
constexpr float WanderSpeed = 2.0f;
constexpr float StrollModifier = WanderSpeed / ChaseSpeed;
constexpr float FollowRange = 16.0f;
constexpr float EyeHeight = 2.4f;
constexpr float JumpSpeed = 8.5f;
constexpr float TurnSpeed = 180.0f;
constexpr float AttackReach = 1.2f;    // added around both hitboxes
constexpr float AttackSeconds = 0.6f;  // length of the arms-up animation
constexpr float VictimLiftSpeed = 7.5f; // upward launch of a monster it punches
constexpr float VictimPushSpeed = 3.0f;
constexpr float Pi = 3.14159265f;
// Sounds (assets/audio/entities/irongolem, registered in SoundManager.cpp).
constexpr MobSound HurtSound = MobSound::IronGolemHurt;
constexpr MobSound DamageSound = MobSound::IronGolemDamage; // a worse crack stage
constexpr MobSound DeathSound = MobSound::IronGolemDeath;
constexpr MobSound StepSound = MobSound::IronGolemStep;
constexpr MobSound AttackSound = MobSound::IronGolemAttack;
} // namespace IronGolemTuning

// Set to true to make golems attack creepers too (vanilla golems leave them alone).
inline constexpr bool GolemAttacksCreepers = false;

inline bool isGolemEnemy(MobType kind) {
    return kind == MobType::Zombie || kind == MobType::Skeleton || kind == MobType::Spider ||
           kind == MobType::Slime || kind == MobType::Witch || kind == MobType::Enderman || kind == MobType::CaveSpider ||
           (GolemAttacksCreepers && kind == MobType::Creeper);
}

// ---- AttackNearbyMonstersGoal -------------------------------------------------------------
class AttackNearbyMonstersGoal : public Goal {
  public:
    AttackNearbyMonstersGoal(Mob& owner, float speed, float range, std::function<float()> damage,
                             std::function<void()> struck)
        : mob(owner), speedModifier(speed), searchRange(range), rollDamage(std::move(damage)),
          onStrike(std::move(struck)) {
        setFlags(Flag::Move | Flag::Look);
    }

    bool canUse() override {
        if (mob.aiTime() < nextSearch)
            return false;
        nextSearch = mob.aiTime() + 10 + AiMath::randomInt(10);
        victim = findVictim();
        return victim != nullptr;
    }
    bool canContinueToUse() override {
        return isValid(victim, searchRange * 1.5f);
    }
    bool requiresUpdateEveryTick() const override {
        return true;
    }
    void start() override {
        mob.navigation.moveTo(victim->position, 1, speedModifier);
        mob.setAggressive(true);
        repathIn = 0;
        cooldown = 0;
    }
    void stop() override {
        mob.navigation.stop();
        mob.setAggressive(false);
        victim = nullptr;
    }
    void tick() override {
        if (!isValid(victim, searchRange * 1.5f))
            return;
        mob.lookControl.setLookAt(victim->position.x, victim->position.y + victim->height * 0.8f,
                                  victim->position.z, 30.0f, 30.0f);
        if (--repathIn <= 0) {
            repathIn = 6 + AiMath::randomInt(6);
            mob.navigation.moveTo(victim->position, 1, speedModifier);
        }
        cooldown = std::max(cooldown - 1, 0);
        if (cooldown > 0 || !inReach(*victim))
            return;
        cooldown = mob.attackIntervalTicks;
        float dx = victim->position.x - mob.position.x;
        float dz = victim->position.z - mob.position.z;
        const float length = std::sqrt(dx * dx + dz * dz);
        if (length > 1.0e-4f) {
            dx /= length;
            dz /= length;
        }
        victim->hurt(rollDamage(),
                     Vec3{dx * IronGolemTuning::VictimPushSpeed, IronGolemTuning::VictimLiftSpeed,
                          dz * IronGolemTuning::VictimPushSpeed},
                     false);
        onStrike();
    }

  private:
    Mob& mob;
    float speedModifier;
    float searchRange;
    std::function<float()> rollDamage;
    std::function<void()> onStrike;
    Mob* victim{nullptr};
    long nextSearch{0};
    int repathIn{0};
    int cooldown{0};

    // The registry only holds living Mob objects, so it doubles as a "still exists" check.
    bool isValid(const Mob* other, float range) const {
        if (other == nullptr)
            return false;
        const auto& list = Mob::registry();
        if (std::find(list.begin(), list.end(), other) == list.end())
            return false;
        if (other->dying || other->dead)
            return false;
        return AiMath::horizontalDistanceSqr(mob.position, other->position) <= range * range &&
               std::abs(other->position.y - mob.position.y) < 8.0f;
    }

    Mob* findVictim() const {
        Mob* best = nullptr;
        float bestDistance = searchRange * searchRange;
        for (Mob* other : Mob::registry()) {
            if (other == &mob || !isGolemEnemy(other->mobType()) || !isValid(other, searchRange))
                continue;
            const float distance = AiMath::horizontalDistanceSqr(mob.position, other->position);
            if (distance < bestDistance) {
                bestDistance = distance;
                best = other;
            }
        }
        return best;
    }

    bool inReach(const Mob& other) const {
        const float half = mob.width * 0.5f + other.width * 0.5f + IronGolemTuning::AttackReach;
        return AiMath::horizontalDistanceSqr(mob.position, other.position) <= half * half &&
               mob.position.y < other.position.y + other.height &&
               mob.position.y + mob.height > other.position.y;
    }
};

// ---- IronGolem ------------------------------------------------------------------------------
class IronGolem : public Mob {
  public:
    explicit IronGolem(Vec3 feetPosition)
        : Mob(feetPosition, IronGolemTuning::Width, IronGolemTuning::Height,
              IronGolemTuning::Health) {
        movementSpeed = IronGolemTuning::ChaseSpeed;
        followRange = IronGolemTuning::FollowRange;
        eyeHeight = IronGolemTuning::EyeHeight;
        jumpSpeed = IronGolemTuning::JumpSpeed;
        turnSpeed = IronGolemTuning::TurnSpeed;
        attackReach = 1.2f;
        wideBody = true; // 1.4 blocks wide: keep its paths off the walls
        yaw = AiMath::randomRange(-180.0f, 180.0f);
        registerGoals();
    }

    MobType mobType() const override {
        return MobType::IronGolem;
    }

    // main calls this every frame: true when the golem punched the player since the last call.
    bool attackPlayer(Vec3 playerPosition) {
        (void)playerPosition;
        if (!takeAttack())
            return false;
        startAttackAnimation();
        return true;
    }
    // Vanilla: 7.5 + 0..15 damage per punch.
    float rollAttackDamage() const {
        return 7.5f + AiMath::randomFloat() * 15.0f;
    }

    void onHurt(bool died) override {
        // Knockback resistance 1: hits never push it.
        knockback = Vec3{0.0f, 0.0f, 0.0f};
        velocity.y = 0.0f;
        pendingSounds.push_back(died ? IronGolemTuning::DeathSound : IronGolemTuning::HurtSound);
        if (!died) {
            const int level = crackLevel();
            if (level > lastCrackLevel) // more cracked than before: the metal groans
                pendingSounds.push_back(IronGolemTuning::DamageSound);
            lastCrackLevel = level;
            return;
        }
        const int ingots = 3 + AiMath::randomInt(3); // 3-5
        pendingDrops.push_back({Block::Air, ingots, ToolType::None, 0, CraftItem::IronIngot});
        const int poppies = AiMath::randomInt(3); // 0-2
        if (poppies > 0)
            pendingDrops.push_back({Block::Poppy, poppies, ToolType::None, 0});
    }

    void draw(GLuint shaderProgram) const override {
        const float fraction = health / IronGolemTuning::Health;
        const int crackLevel = fraction < 0.25f ? 3 : fraction < 0.5f ? 2 : fraction < 0.75f ? 1 : 0;
        const SkinModel* model = IronGolemModel::get(crackLevel);
        if (model == nullptr)
            return;

        std::array<float, IronGolemModel::PartCount> angles{};
        std::array<float, IronGolemModel::PartCount> yawAngles{};
        const float blend = dying ? 0.0f : walkBlend;
        const float swing = std::sin(walkPhase) * 38.0f * blend;
        angles[IronGolemModel::RightLeg] = swing;
        angles[IronGolemModel::LeftLeg] = -swing;
        // Arms swing against the legs and hang a little forward while walking.
        angles[IronGolemModel::RightArm] = -swing * 0.8f - 6.0f * blend;
        angles[IronGolemModel::LeftArm] = swing * 0.8f - 6.0f * blend;
        if (attackAnim > 0.0f) {
            // Both arms fly up at the moment of the punch, then come back down.
            const float progress = attackAnim / IronGolemTuning::AttackSeconds; // 1 -> 0
            const float raised = -110.0f * progress * progress;
            angles[IronGolemModel::RightArm] = raised;
            angles[IronGolemModel::LeftArm] = raised;
        }
        angles[IronGolemModel::Head] = dying ? 0.0f : modelHeadPitch();
        yawAngles[IronGolemModel::Head] = dying ? 0.0f : relativeHeadYaw();

        const float progress = deathProgress();
        const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
        const float roll = -90.0f * fall;
        const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
        model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                    yawAngles.data(), nullptr);
    }

  protected:
    void afterPhysics(float deltaTime) override {
        const bool moving = isMoving();
        walkBlend += ((moving ? 1.0f : 0.0f) - walkBlend) * std::min(1.0f, 8.0f * deltaTime);
        walkPhase += (moving ? moveSpeed : 0.0f) * deltaTime * 2.2f;
        attackAnim = std::max(0.0f, attackAnim - deltaTime);
        const int stepIndex = static_cast<int>(walkPhase / IronGolemTuning::Pi);
        if (stepIndex != lastStepIndex) {
            lastStepIndex = stepIndex;
            if (grounded && moving)
                pendingSounds.push_back(IronGolemTuning::StepSound);
        }
    }

  private:
    void registerGoals() override {
        // priority: 1 punch the player that hit it, 2 hunt monsters, then stroll / look around
        goalSelector.add<MeleeAttackGoal>(1, *this, 1.0f, true);
        goalSelector.add<AttackNearbyMonstersGoal>(
            2, *this, 1.0f, 16.0f, [this]() { return rollAttackDamage(); },
            [this]() { startAttackAnimation(); });
        goalSelector.add<RandomStrollGoal>(5, *this, IronGolemTuning::StrollModifier);
        goalSelector.add<LookAtPlayerGoal>(7, *this, 6.0f);
        goalSelector.add<RandomLookAroundGoal>(8, *this);

        targetSelector.add<HurtByTargetGoal>(1, *this);
    }

    int crackLevel() const {
        const float fraction = health / IronGolemTuning::Health;
        return fraction < 0.25f ? 3 : fraction < 0.5f ? 2 : fraction < 0.75f ? 1 : 0;
    }

    void startAttackAnimation() {
        attackAnim = IronGolemTuning::AttackSeconds;
        pendingSounds.push_back(IronGolemTuning::AttackSound);
    }

    float walkPhase{0.0f};
    float walkBlend{0.0f};
    float attackAnim{0.0f};
    int lastStepIndex{0};
    int lastCrackLevel{0};
};
