#pragma once

// CAT (MOBAI-FRAMEWORK, header-only). Same ideas as the wolf, with an ocelot-shaped body.
//   priorities: 0 float  1 panic / flee  2 sit  3 follow the fish in your hand (wild cats)
//               5 follow the owner  6 walk to the mate  8 stroll  9 look at the player / around
// Wild cats flee from the player (Cat::customAiStep triggers the PanicGoal) unless he holds raw
// cod or salmon (Ocelot::playerHoldsFish, set every frame by main).

#include "entities/ai/goal/CommonGoals.hpp"
#include "entities/ai/goal/PassiveGoals.hpp"
#include "entities/core/Mob.hpp"
#include "entities/mobs/passive/cat/CatModel.hpp"
#include "entities/mobs/passive/ocelot/Ocelot.hpp"

#include <algorithm>
#include <array>
#include <cmath>

class Cat : public Mob {
  public:
    explicit Cat(Vec3 feetPosition, bool baby = false,
                 CatModel::Variant catVariant = CatModel::Variant::Tabby)
        : Mob(feetPosition, 0.6f, 0.7f, 10.0f), variant(catVariant) {
        if (baby)
            startAsBaby();
        movementSpeed = 4.8f; // the flee speed; strolling is a fraction of it
        followRange = 16.0f;
        eyeHeight = 0.35f;
        jumpSpeed = 7.5f;
        turnSpeed = 300.0f;
        yaw = AiMath::randomRange(-180.0f, 180.0f);
        sayTimer = AiMath::randomRange(8.0f, 20.0f);
        registerGoals();
    }

    MobType mobType() const override {
        return MobType::Cat;
    }
    static CatModel::Variant randomVariant() {
        return static_cast<CatModel::Variant>(
            AiMath::randomInt(static_cast<int>(CatModel::Variant::Count)));
    }

    bool isTamed() const {
        return tamed;
    }
    bool isSitting() const {
        return sitting;
    }
    CatModel::Variant coat() const {
        return variant;
    }
    // A tamed cat (sits by default) wears the red collar.
    void tame(bool sit = true) {
        tamed = true;
        sitting = sit;
        collar = 14;
        heartBurst = 7;
        clearTarget();
        if (panicGoal != nullptr)
            panicGoal->trigger(0.0f, 0.0f, 0);
    }
    // Raw fish on a wild cat: 1 in 3 tames it.
    void tryTame() {
        if (!tamed && AiMath::randomInt(3) == 0)
            tame(true);
        else if (!tamed)
            heartBurst = 0;
    }
    void toggleSit() {
        if (tamed)
            sitting = !sitting;
    }
    int collarColor() const {
        return collar;
    }
    void setCollarColor(int color) {
        if (color >= 0 && color < 16)
            collar = color;
    }
    bool breedingBlocked() const override {
        return !tamed;
    }

    void onHurt(bool died) override {
        pendingSounds.push_back(died ? MobSound::CatDeath : MobSound::CatHurt);
        if (died)
            return;
        if (tamed) {
            sitting = false; // hurt: it stands up
        } else if (panicGoal != nullptr) {
            const Vec3 away = normalize(Vec3{knockback.x, 0.0f, knockback.z});
            panicGoal->trigger(away.x, away.z, 80);
        }
    }

    void draw(GLuint shaderProgram) const override {
        const bool kitten = isBaby();
        const SkinModel* model = CatModel::get(variant, kitten, tamed, collar);
        if (model == nullptr)
            return;
        const bool sit = tamed && sitting && !dying;
        const bool running = panicGoal != nullptr && panicGoal->isPanicking();
        std::array<float, CatModel::PartCount> angles{};
        std::array<float, CatModel::PartCount> yawAngles{};
        std::array<Vec3, CatModel::PartCount> offsets{};
        const float blend = (dying || sit) ? 0.0f : walkBlend;
        const float swing = std::sin(walkPhase) * (running ? 45.0f : 32.0f) * blend;
        const float tailSway = std::sin(walkPhase * 0.5f) * 6.0f * blend;
        angles[CatModel::FrontLeftLeg] = swing;
        angles[CatModel::BackRightLeg] = swing;
        angles[CatModel::FrontRightLeg] = -swing;
        angles[CatModel::BackLeftLeg] = -swing;
        if (!kitten) {
            angles[CatModel::Body] = 90.0f; // the body box is stored upright
            angles[CatModel::Tail1] = 51.6f + tailSway;
            angles[CatModel::Tail2] = 90.0f + std::sin(walkPhase * 0.5f + 1.0f) * 8.0f * blend;
        }
        // The head, nose and ears share one pivot: they turn together.
        const float headPitch = dying ? 0.0f : modelHeadPitch();
        const float headYaw = dying ? 0.0f : relativeHeadYaw();
        const std::array<CatModel::Part, 4> headParts{CatModel::Head, CatModel::Nose,
                                                      CatModel::RightEar, CatModel::LeftEar};
        for (const CatModel::Part part : headParts) {
            angles[part] = headPitch;
            yawAngles[part] = headYaw;
        }
        if (sit) { // sitting pose (tune these numbers if you want it different)
            if (!kitten) {
                angles[CatModel::Body] = 55.0f;
                offsets[CatModel::Body] = Vec3{0.0f, 6.0f, -6.5f};
                for (const CatModel::Part part : headParts)
                    offsets[part] = Vec3{0.0f, 3.5f, -5.0f};
                angles[CatModel::BackRightLeg] = angles[CatModel::BackLeftLeg] = -90.0f;
                offsets[CatModel::BackRightLeg] = offsets[CatModel::BackLeftLeg] =
                    Vec3{0.0f, -2.0f, 0.0f};
                offsets[CatModel::FrontRightLeg] = offsets[CatModel::FrontLeftLeg] =
                    Vec3{0.0f, 0.0f, -2.5f};
                angles[CatModel::FrontRightLeg] = angles[CatModel::FrontLeftLeg] = 0.0f;
                angles[CatModel::Tail1] = 75.0f;
                offsets[CatModel::Tail1] = Vec3{0.0f, -6.0f, 2.0f};
                angles[CatModel::Tail2] = 90.0f;
                offsets[CatModel::Tail2] = Vec3{0.0f, -2.5f, 0.0f};
            } else {
                offsets[CatModel::Body] = Vec3{0.0f, -1.0f, -0.5f};
                for (const CatModel::Part part : headParts)
                    offsets[part] = Vec3{0.0f, -1.0f, -0.5f};
                angles[CatModel::BackRightLeg] = angles[CatModel::BackLeftLeg] = -90.0f;
                offsets[CatModel::BackRightLeg] = offsets[CatModel::BackLeftLeg] =
                    Vec3{0.0f, -0.5f, 0.0f};
                offsets[CatModel::Tail1] = Vec3{0.0f, -1.0f, 0.0f};
            }
        }

        const float progress = deathProgress();
        const float roll = -90.0f * std::sqrt(std::min(1.0f, progress * 1.6f));
        const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
        // Cats are drawn at 80 %; the kitten model is small already and grows to 120 %.
        const float scale =
            0.8f * (kitten ? 1.0f + 0.4f * (modelScale() - 0.5f) : modelScale());
        model->draw(shaderProgram, position, yaw, angles.data(), kitten ? angles.size() - 1 : angles.size(),
                    flash, roll, yawAngles.data(), nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f},
                    Vec3{0.0f, 0.0f, 0.0f}, Vec3{scale, scale, scale}, Vec3{1.0f, 0.1f, 0.1f},
                    offsets.data());
    }

  protected:
    void frameStart(World& world, float deltaTime) override {
        (void)world;
        advanceGrowth(deltaTime);
        if (!tamed && AiMath::horizontalDistanceSqr(position, playerFeet()) > 100.0f * 100.0f)
            dead = true; // far wild cats are removed (tamed ones stay)
    }

    void customAiStep() override {
        Mob::customAiStep();
        if (tamed || dying || panicGoal == nullptr || Ocelot::playerHoldsFish)
            return;
        // A wild cat keeps away from the player.
        const Vec3 player = playerFeet();
        if (AiMath::horizontalDistanceSqr(position, player) < 8.0f * 8.0f &&
            !panicGoal->isPanicking()) {
            const Vec3 away = normalize(Vec3{position.x - player.x, 0.0f, position.z - player.z});
            panicGoal->trigger(away.x, away.z, 40);
            pendingSounds.push_back(MobSound::CatHiss);
        }
    }

    void afterPhysics(float deltaTime) override {
        const bool moving = isMoving();
        walkBlend += ((moving ? 1.0f : 0.0f) - walkBlend) * std::min(1.0f, 8.0f * deltaTime);
        walkPhase += (moving ? moveSpeed : 0.0f) * deltaTime * 2.6f;
        sayTimer -= deltaTime;
        if (sayTimer <= 0.0f) {
            sayTimer = isBaby() ? AiMath::randomRange(6.0f, 14.0f) : AiMath::randomRange(10.0f, 26.0f);
            // a tamed cat that is close to its owner purrs now and then
            const bool purr = tamed && AiMath::randomInt(3) == 0;
            pendingSounds.push_back(purr ? MobSound::CatPurr : MobSound::CatSay);
        }
    }

  private:
    void registerGoals() override; // below, after the goals

    CatModel::Variant variant{CatModel::Variant::Tabby};
    PanicGoal* panicGoal{nullptr};
    bool tamed{false};
    bool sitting{false};
    int collar{14};
    float walkPhase{0.0f};
    float walkBlend{0.0f};
    float sayTimer{10.0f};
};

// ---- goals ----------------------------------------------------------------------------------

// Tamed and sitting: stays where it is.
class CatSitGoal : public Goal {
  public:
    explicit CatSitGoal(Cat& owner) : cat(owner) {
        setFlags(Flag::Move | Flag::Jump);
    }
    bool canUse() override {
        return cat.isTamed() && cat.isSitting() && !cat.dying;
    }
    void start() override {
        cat.navigation.stop();
    }
    void tick() override {
        cat.navigation.stop();
    }
    bool requiresUpdateEveryTick() const override {
        return true;
    }

  private:
    Cat& cat;
};

// A wild cat comes to a player who holds raw cod or salmon (and stops 2.5 blocks from him).
class CatTemptGoal : public Goal {
  public:
    explicit CatTemptGoal(Cat& owner) : cat(owner) {
        setFlags(Flag::Move | Flag::Look);
    }
    bool canUse() override {
        return interested();
    }
    bool canContinueToUse() override {
        return interested();
    }
    void start() override {
        recalc = 0;
    }
    void stop() override {
        cat.navigation.stop();
    }
    bool requiresUpdateEveryTick() const override {
        return true;
    }
    void tick() override {
        const Vec3 player = cat.playerFeet();
        cat.lookControl.setLookAt(player.x, player.y + 1.0f, player.z, 10.0f, 30.0f);
        if (AiMath::horizontalDistanceSqr(cat.position, player) < 2.5f * 2.5f) {
            cat.navigation.stop();
            return;
        }
        if (--recalc > 0)
            return;
        recalc = 10;
        cat.navigation.moveTo(player, 2, 0.7f);
    }

  private:
    Cat& cat;
    int recalc{0};

    bool interested() const {
        return !cat.isTamed() && !cat.dying && Ocelot::playerHoldsFish &&
               AiMath::horizontalDistanceSqr(cat.position, cat.playerFeet()) < 10.0f * 10.0f;
    }
};

// Standing tamed cat: walks to the player when he is 10 blocks away, stops at 4 and appears next to
// him at 14 or more.
class CatFollowOwnerGoal : public Goal {
  public:
    explicit CatFollowOwnerGoal(Cat& owner) : cat(owner) {
        setFlags(Flag::Move | Flag::Look);
    }
    bool canUse() override {
        return cat.isTamed() && !cat.isSitting() && !cat.dying &&
               AiMath::distanceSqr(cat.position, cat.playerFeet()) > StartDistance * StartDistance;
    }
    bool canContinueToUse() override {
        return cat.isTamed() && !cat.isSitting() && !cat.dying &&
               AiMath::distanceSqr(cat.position, cat.playerFeet()) > StopDistance * StopDistance;
    }
    void start() override {
        recalc = 0;
    }
    void stop() override {
        cat.navigation.stop();
    }
    bool requiresUpdateEveryTick() const override {
        return true;
    }
    void tick() override {
        const Vec3 player = cat.playerFeet();
        cat.lookControl.setLookAt(player.x, player.y + 1.0f, player.z, 10.0f, 30.0f);
        if (--recalc > 0)
            return;
        recalc = 10;
        if (AiMath::distanceSqr(cat.position, player) >= TeleportDistance * TeleportDistance) {
            cat.position = player; // the player's own spot is always free to stand on
            cat.velocity = Vec3{0.0f, 0.0f, 0.0f};
            cat.navigation.stop();
            return;
        }
        cat.navigation.moveTo(player, 2, 1.0f);
    }

  private:
    static constexpr float StartDistance = 10.0f;
    static constexpr float StopDistance = 4.0f;
    static constexpr float TeleportDistance = 14.0f;
    Cat& cat;
    int recalc{0};
};

// In love: walks to its partner (Breeding fills hasMate / matePosition).
class CatMateGoal : public Goal {
  public:
    explicit CatMateGoal(Cat& owner) : cat(owner) {
        setFlags(Flag::Move | Flag::Look);
    }
    bool canUse() override {
        return cat.isTamed() && !cat.isSitting() && cat.hasMate && cat.loveTimer > 0.0f &&
               !cat.dying;
    }
    void stop() override {
        cat.navigation.stop();
    }
    bool requiresUpdateEveryTick() const override {
        return true;
    }
    void tick() override {
        if (--recalc > 0)
            return;
        recalc = 6;
        if (AiMath::distanceSqr(cat.position, cat.matePosition) > 1.2f * 1.2f)
            cat.navigation.moveTo(cat.matePosition, 1, 1.0f);
        else
            cat.navigation.stop();
    }

  private:
    Cat& cat;
    int recalc{0};
};

inline void Cat::registerGoals() {
    constexpr float StrollModifier = 1.8f / 4.8f;
    goalSelector.add<FloatGoal>(0, *this);
    panicGoal = goalSelector.add<PanicGoal>(1, *this, 1.0f);
    goalSelector.add<CatSitGoal>(2, *this);
    goalSelector.add<CatTemptGoal>(3, *this);
    goalSelector.add<CatFollowOwnerGoal>(5, *this);
    goalSelector.add<CatMateGoal>(6, *this);
    goalSelector.add<RandomStrollGoal>(8, *this, StrollModifier);
    goalSelector.add<LookAtPlayerGoal>(9, *this, 6.0f);
    goalSelector.add<RandomLookAroundGoal>(9, *this);
}
