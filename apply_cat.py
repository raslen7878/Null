#!/usr/bin/env python3
"""apply_cat.py - adds the CAT (11 coat variants, kittens, taming, sitting, collar dyes, breeding).

Usage: python3 apply_cat.py [project_root]

Creates (header-only, NO CMake change):
  src/entities/mobs/passive/cat/Cat.hpp       the goal-based cat (like the wolf)
  src/entities/mobs/passive/cat/CatModel.hpp  the ocelot-shaped model + the 11 skins + collars
Patches (backups *.bak_cat): Entity.hpp, MobSound.hpp, SoundManager.cpp, Breeding.cpp,
EntityManager.cpp, main.cpp

Behaviour
  * wild cats run away from you (they hiss), but come to you while you hold raw cod / salmon;
    right click them with the fish: 1 in 3 tames one (it sits, red collar)
  * tamed cat: right click = sit / stand, dye = new collar colour, it follows you (teleports when
    it is 14 blocks behind), and breeds with raw cod / salmon (the kitten is tamed)
  * creepers keep away from cats (like ocelots)
  * cats appear by themselves near villagers (2+ villagers, fewer than 2 cats within 40 blocks);
    the first FREE debug key spawns one (the script prints it)
Skins: assets/textures/entity/cat/cat_<name>.png (64x32), cat_<name>_baby.png (32x32),
cat_collar.png / cat_collar_baby.png.  <name> = tabby black red siamese british_shorthair calico
persian ragdoll white jellie all_black.  A missing coat falls back to black, then tabby.
Sounds (optional): assets/audio/entities/cat/ meow1-4, hitt1-3, hiss1-3, purr1-3.
Nothing is written unless EVERY patch matches.
"""
import os
import re
import shutil
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."


def find(name):
    hits = []
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in (".git", "Decompiled", "decompiled", "build")]
        if name in files:
            hits.append(os.path.join(base, name))
    if len(hits) > 1:
        pref = [h for h in hits if os.sep + "src" + os.sep in os.path.abspath(h)
                and os.sep + "end" + os.sep not in os.path.abspath(h)]
        if len(pref) == 1:
            hits = pref
    if len(hits) != 1:
        sys.exit(f"ERROR: expected exactly one {name}, found {len(hits)}: {hits}")
    return hits[0]


MODEL_HPP = r'''#pragma once

// CAT model (header-only). The cat uses the ocelot shape (same boxes, same 64x32 / 32x32 skin
// layout) with its own 11 coat skins. Tamed cats get the collar painted over the skin (tinted
// with the dye colour); every (coat, kitten, collar colour) combination is built the first time it
// is drawn, so draw only while the OpenGL context is current.

#include "TextureAtlas.hpp" // loadPngRgba, LoadedImage
#include "entities/render/SkinModel.hpp"

#include <array>
#include <cstddef>
#include <filesystem>
#include <map>
#include <memory>
#include <string>
#include <vector>

namespace CatModel {

// Same part order as the ocelot. The cub has no Tail2.
enum Part {
    Body, Head, Nose, RightEar, LeftEar,
    BackRightLeg, BackLeftLeg, FrontRightLeg, FrontLeftLeg,
    Tail1, Tail2, PartCount
};

enum class Variant : std::size_t {
    Tabby, Black, Red, Siamese, BritishShorthair, Calico, Persian, Ragdoll, White, Jellie,
    AllBlack, Count
};

inline constexpr float PixelScale = 1.0f / 16.0f;
inline constexpr const char* Folder = "assets/textures/entity/cat/";
inline constexpr std::array<const char*, static_cast<std::size_t>(Variant::Count)> Names{
    "tabby", "black", "red", "siamese", "british_shorthair", "calico", "persian", "ragdoll",
    "white", "jellie", "all_black"};
// The 16 dye colours (DyeColor order); 14 = red, the default collar.
inline constexpr int DyeRgb[16][3] = {
    {249, 255, 254}, {249, 128, 29}, {199, 78, 189},  {58, 179, 218},
    {254, 216, 61},  {128, 199, 31}, {243, 139, 170}, {71, 79, 82},
    {157, 157, 151}, {22, 156, 156}, {137, 50, 184},  {60, 68, 170},
    {131, 84, 50},   {94, 124, 22},  {176, 46, 38},   {29, 29, 33}};

// Adult (64 x 32), the ocelot layout converted with (x, y, z) -> (x, 24 - y, -z): y up, front =
// +z. The body box is stored upright and turned by 90 degrees when drawn.
inline std::vector<ModelPart> makeAdultParts() {
    const Vec3 head{0.0f, 9.0f, 9.0f};
    const Vec3 tailLo{-0.5f, -8.0f, -1.0f}, tailHi{0.5f, 0.0f, 0.0f};
    std::vector<ModelPart> p(PartCount);
    p[Body] = {{0.0f, 12.0f, 10.0f}, {-2.0f, -19.0f, 2.0f}, {2.0f, -3.0f, 8.0f}, 20, 0};
    p[Head] = {head, {-2.5f, -2.5f, -2.0f}, {2.5f, 2.5f, 3.0f}, 0, 0};
    p[Nose] = {head, {-1.5f, -2.0f, 2.0f}, {1.5f, 0.0f, 4.0f}, 0, 24};
    p[RightEar] = {head, {-2.0f, 2.0f, -2.0f}, {-1.0f, 3.0f, 0.0f}, 0, 10};
    p[LeftEar] = {head, {1.0f, 2.0f, -2.0f}, {2.0f, 3.0f, 0.0f}, 6, 10};
    const Vec3 backLo{-1.0f, -6.0f, -3.0f}, backHi{1.0f, 0.0f, -1.0f};
    p[BackRightLeg] = {{-1.1f, 6.0f, -5.0f}, backLo, backHi, 8, 13};
    p[BackLeftLeg] = {{1.1f, 6.0f, -5.0f}, backLo, backHi, 8, 13};
    const Vec3 frontLo{-1.0f, -10.0f, -2.0f}, frontHi{1.0f, 0.0f, 0.0f};
    p[FrontRightLeg] = {{-1.2f, 9.9f, 5.0f}, frontLo, frontHi, 40, 0};
    p[FrontLeftLeg] = {{1.2f, 9.9f, 5.0f}, frontLo, frontHi, 40, 0};
    p[Tail1] = {{0.0f, 9.0f, -8.0f}, tailLo, tailHi, 0, 15};
    p[Tail2] = {{0.0f, 4.0f, -14.0f}, tailLo, tailHi, 4, 15};
    return p;
}

// Kitten (32 x 32). Same part order as the adult, without the second tail.
inline std::vector<ModelPart> makeKittenParts() {
    const Vec3 head{0.0f, 5.0f, 4.5f};
    std::vector<ModelPart> p(PartCount - 1);
    p[Body] = {{0.0f, 3.5f, 0.0f}, {-2.0f, -1.5f, -3.5f}, {2.0f, 1.5f, 3.5f}, 0, 8};
    p[Head] = {head, {-2.5f, -2.0f, -2.0f}, {2.5f, 2.0f, 2.0f}, 0, 0};
    p[Nose] = {head, {-1.5f, -1.5f, 2.0f}, {1.5f, 0.5f, 3.0f}, 18, 3};
    p[RightEar] = {head, {-2.0f, 2.0f, -1.0f}, {-1.0f, 3.0f, 1.0f}, 18, 0};
    p[LeftEar] = {head, {1.0f, 2.0f, -1.0f}, {2.0f, 3.0f, 1.0f}, 24, 0};
    const Vec3 lo{-0.5f, -2.0f, -1.0f}, hi{0.5f, 0.0f, 1.0f};
    p[BackRightLeg] = {{-1.5f, 2.0f, -2.5f}, lo, hi, 12, 18};
    p[BackLeftLeg] = {{1.5f, 2.0f, -2.5f}, lo, hi, 18, 18};
    p[FrontRightLeg] = {{-1.5f, 2.0f, 2.5f}, lo, hi, 12, 22};
    p[FrontLeftLeg] = {{1.5f, 2.0f, 2.5f}, lo, hi, 18, 22};
    p[Tail1] = {{0.0f, 4.5f, -3.5f}, {-0.5f, -0.5f, -5.0f}, {0.5f, 0.5f, 0.0f}, 0, 18};
    return p;
}

// key = ((coat * 2 + kitten) * 17) + (tamed ? 1 + collar colour : 0); nullptr = could not build
inline std::map<int, std::unique_ptr<SkinModel>> cache;

inline bool readImage(const std::string& path, LoadedImage& out) {
    return std::filesystem::exists(path) && loadPngRgba(path, out);
}

inline std::unique_ptr<SkinModel> build(Variant variant, bool kitten, bool tamed, int color) {
    const std::string base = std::string(Folder) + "cat_" +
                             Names[static_cast<std::size_t>(variant)] + (kitten ? "_baby" : "") +
                             ".png";
    LoadedImage image;
    if (!readImage(base, image))
        return nullptr;
    if (tamed) { // the collar (white shading) multiplied by the dye colour, painted over the skin
        LoadedImage collar;
        const std::string collarPath =
            std::string(Folder) + (kitten ? "cat_collar_baby.png" : "cat_collar.png");
        if (readImage(collarPath, collar) && collar.width == image.width &&
            collar.height == image.height && collar.rgba.size() == image.rgba.size()) {
            for (std::size_t i = 0; i + 3 < image.rgba.size(); i += 4) {
                if (collar.rgba[i + 3] < 128)
                    continue;
                for (int c = 0; c < 3; ++c) {
                    image.rgba[i + c] =
                        static_cast<unsigned char>(collar.rgba[i + c] * DyeRgb[color][c] / 255);
                }
                image.rgba[i + 3] = 255;
            }
        }
    }
    auto model = std::make_unique<SkinModel>(image, kitten ? makeKittenParts() : makeAdultParts(),
                                             PixelScale);
    return model->isValid() ? std::move(model) : nullptr;
}

inline const SkinModel* getExact(Variant variant, bool kitten, bool tamed, int color) {
    const int key = ((static_cast<int>(variant) * 2 + (kitten ? 1 : 0)) * 17) +
                    (tamed ? 1 + color : 0);
    auto found = cache.find(key);
    if (found == cache.end())
        found = cache.emplace(key, build(variant, kitten, tamed, color)).first;
    return found->second.get();
}

// A missing coat falls back to black, then tabby.
inline const SkinModel* get(Variant variant, bool kitten, bool tamed, int collarColor) {
    const int color = collarColor >= 0 && collarColor < 16 ? collarColor : 14;
    for (const Variant candidate : {variant, Variant::Black, Variant::Tabby}) {
        if (const SkinModel* model = getExact(candidate, kitten, tamed, color))
            return model;
    }
    return nullptr;
}

inline void shutdown() {
    cache.clear();
}

inline bool initialize() {
    shutdown();
    return std::filesystem::exists(Folder);
}

} // namespace CatModel
'''

CAT_HPP = r'''#pragma once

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
'''

DIR = os.path.join(ROOT, "src", "entities", "mobs", "passive", "cat")
NEW_FILES = {os.path.join(DIR, "Cat.hpp"): CAT_HPP, os.path.join(DIR, "CatModel.hpp"): MODEL_HPP}
for path in NEW_FILES:
    if os.path.exists(path):
        sys.exit(f"Already applied ({path} exists). Nothing changed.")

ENTITY = find("Entity.hpp")
MOB_SOUND = find("MobSound.hpp")
SOUND_MANAGER = find("SoundManager.cpp")
BREEDING = find("Breeding.cpp")
ENTITY_MANAGER = find("EntityManager.cpp")
def pick_key_anchor(text):
    """Where the debug spawn keys are: after the first of these key blocks that exists once."""
    for name in ("Wolf", "Endermite", "Silverfish", "Cat", "IronGolem", "Mule", "CaveSpider"):
        anchor = f"        spawn{name}KeyWasDown = spawn{name}KeyDown;\n"
        if text.count(anchor) == 1:
            return anchor
    return "        spawnWolfKeyWasDown = spawnWolfKeyDown;\n"


MAIN = os.path.join(ROOT, "src", "main.cpp")
if not os.path.exists(MAIN):
    sys.exit(f"ERROR: {MAIN} not found (run this from the project root)")
main_text = open(MAIN, encoding="utf-8").read()

CANDIDATES = ["I", "J", "SEMICOLON", "LEFT_BRACKET", "GRAVE_ACCENT", "HOME", "END", "INSERT", "DELETE",
              "PAGE_UP", "PAGE_DOWN"]
free = [k for k in CANDIDATES if not re.search(r"GLFW_KEY_" + k + r"\b", main_text)]
if not free:
    sys.exit("ERROR: no free debug key found in main.cpp. Nothing changed.")
KEY = free[0]

mob_sound_text = open(MOB_SOUND, encoding="utf-8").read()
mob_sound_pairs = [("    Count\n};",
                    "    // CAT_SOUNDS\n    CatSay,\n    CatHurt,\n    CatDeath,\n    CatHiss,\n"
                    "    CatPurr,\n    Count\n};")]
if "enum class MobSound : std::uint8_t {" in mob_sound_text:
    mob_sound_pairs.insert(0, ("enum class MobSound : std::uint8_t {",
                               "enum class MobSound : std::uint16_t {"))

SIT_ANCHOR = ("            static_cast<Wolf*>(meleeTarget)->toggleSit();\n"
              "            fedWolf = true; // the click is used up (no eating, no placing)\n"
              "            shearedSheep = true;\n        }\n")
CAT_CLICK = SIT_ANCHOR + r'''        // CAT: a dye on a tamed cat changes its collar; any other right click (nothing else used
        // it) makes it sit / stand up.
        if (mobInFront && rightClicked && !inventoryOpen && !craftingOpen && !signEditorOpen &&
            !worldMouseBlockedUntilRelease && meleeTarget != nullptr &&
            meleeTarget->mobType() == MobType::Cat && !meleeTarget->dying && !fedWolf &&
            !fedAnimal && !threwSnowball && !shearedSheep &&
            static_cast<Cat*>(meleeTarget)->isTamed()) {
            Cat* tamedCat = static_cast<Cat*>(meleeTarget);
            const std::size_t catSlot = Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack& catHeld = inventory.slot(catSlot);
            if (catHeld.isCraftItem() && catHeld.count > 0 && isDyeItem(catHeld.craftItem)) {
                const int newCollar = static_cast<int>(dyeColorOf(catHeld.craftItem));
                if (newCollar != tamedCat->collarColor() && inventory.remove(catSlot, 1))
                    tamedCat->setCollarColor(newCollar);
            } else {
                tamedCat->toggleSit();
            }
            fedWolf = true; // the click is used up (no eating, no placing)
            shearedSheep = true;
        }
'''
KEY_ANCHOR = pick_key_anchor(main_text)
KEY_NEW = KEY_ANCHOR + f'''        // CAT: {KEY} spawns a cat where you aim (debug key).
        static bool spawnCatKeyWasDown = false;
        const bool spawnCatKeyDown = glfwGetKey(window, GLFW_KEY_{KEY}) == GLFW_PRESS;
        if (spawnCatKeyDown && !spawnCatKeyWasDown && hasTarget && !inventoryOpen &&
            !craftingOpen && !signEditorOpen) {{
            entityManager.spawn(std::make_unique<Cat>(spawnPoint(), false, Cat::randomVariant()));
        }}
        spawnCatKeyWasDown = spawnCatKeyDown;
'''
SPAWN_ANCHOR = "        // ---- creepers: natural spawn at night, and the explosion when a fuse ends\n"
SPAWN_NEW = r'''        // CAT: a group of 2 or more villagers (within 24 blocks of each other) with fewer than 2 cats
        // within 40 blocks gets a stray cat. At most 6 cats near the player at a time.
        {
            static float catSpawnTimer = 25.0f;
            catSpawnTimer -= deltaTime;
            if (catSpawnTimer <= 0.0f) {
                catSpawnTimer = 40.0f;
                int catCount = 0;
                for (const auto& entity : entityManager.entities()) {
                    if (entity->mobType() == MobType::Cat && !entity->dying && !entity->dead)
                        ++catCount;
                }
                bool spawnedCat = false;
                for (const auto& villager : entityManager.entities()) {
                    if (spawnedCat || catCount >= 6)
                        break;
                    if (villager->mobType() != MobType::Villager || villager->dying || villager->dead)
                        continue;
                    int neighbours = 0;
                    int catsNearby = 0;
                    for (const auto& other : entityManager.entities()) {
                        if (other->dying || other->dead)
                            continue;
                        const float dx = other->position.x - villager->position.x;
                        const float dz = other->position.z - villager->position.z;
                        const float distanceSquared = dx * dx + dz * dz;
                        if (other->mobType() == MobType::Villager && distanceSquared <= 24.0f * 24.0f)
                            ++neighbours;
                        if (other->mobType() == MobType::Cat && distanceSquared <= 40.0f * 40.0f)
                            ++catsNearby;
                    }
                    if (neighbours < 2 || catsNearby >= 2)
                        continue;
                    std::uniform_int_distribution<int> catOffset(-6, 6);
                    for (int attempt = 0; attempt < 16 && !spawnedCat; ++attempt) {
                        const int x = static_cast<int>(std::floor(villager->position.x)) +
                                      catOffset(naturalMobSpawnRandom);
                        const int z = static_cast<int>(std::floor(villager->position.z)) +
                                      catOffset(naturalMobSpawnRandom);
                        if (!world.isChunkLoadedAt(x, z))
                            continue;
                        const int baseY = static_cast<int>(std::floor(villager->position.y));
                        for (int y = baseY + 2; y >= baseY - 3; --y) {
                            if (world.isSolidAtBlock(x, y, z) || world.isSolidAtBlock(x, y + 1, z) ||
                                !world.isSolidAtBlock(x, y - 1, z))
                                continue;
                            Block here = Block::Air;
                            if (!world.tryGetBlockAtWorld(x, y, z, here) || isWaterBlock(here))
                                break;
                            entityManager.spawn(std::make_unique<Cat>(
                                Vec3{static_cast<float>(x) + 0.5f, static_cast<float>(y),
                                     static_cast<float>(z) + 0.5f},
                                false, Cat::randomVariant()));
                            spawnedCat = true;
                            ++catCount;
                            break;
                        }
                    }
                }
            }
        }
''' + SPAWN_ANCHOR

PATCHES = {
    ENTITY: [("    Unknown\n};", "    Cat, // CAT\n    Unknown\n};")],
    MOB_SOUND: mob_sound_pairs,
    SOUND_MANAGER: [
        ("    case MobSound::Count:\n        break;\n",
         "    // CAT_SOUNDS\n"
         "    case MobSound::CatSay: return 0.9f;\n"
         "    case MobSound::CatHurt: return 1.0f;\n"
         "    case MobSound::CatDeath: return 1.0f;\n"
         "    case MobSound::CatHiss: return 0.9f;\n"
         "    case MobSound::CatPurr: return 0.7f;\n"
         "    case MobSound::Count:\n        break;\n"),
        ("    };\n    for (const Source& source : sources) {\n",
         "        // CAT_SOUNDS (every file is optional)\n"
         '        {MobSound::CatSay, "entities/cat", numberedNames("meow", 4)},\n'
         '        {MobSound::CatHurt, "entities/cat", numberedNames("hitt", 3)},\n'
         '        {MobSound::CatDeath, "entities/cat", numberedNames("hitt", 3)},\n'
         '        {MobSound::CatHiss, "entities/cat", numberedNames("hiss", 3)},\n'
         '        {MobSound::CatPurr, "entities/cat", numberedNames("purr", 3)},\n'
         "    };\n    for (const Source& source : sources) {\n"),
    ],
    BREEDING: [
        ('#include "entities/mobs/passive/ocelot/Ocelot.hpp" // OCELOT_V1\n',
         '#include "entities/mobs/passive/ocelot/Ocelot.hpp" // OCELOT_V1\n'
         '#include "entities/mobs/passive/cat/Cat.hpp"       // CAT\n'),
        ("    case MobType::Wolf:      // WOLF_TAME (only tamed ones: Wolf::breedingBlocked)\n",
         "    case MobType::Cat:       // CAT (only tamed ones: Cat::breedingBlocked)\n"
         "    case MobType::Wolf:      // WOLF_TAME (only tamed ones: Wolf::breedingBlocked)\n"),
        ("    case MobType::Wolf:\n        return Wolf::isFood(item); // WOLF_TAME\n",
         "    case MobType::Cat: // CAT\n"
         "        return item == CraftItem::RawCod || item == CraftItem::RawSalmon;\n"
         "    case MobType::Wolf:\n        return Wolf::isFood(item); // WOLF_TAME\n"),
        ("    if (animal.dying || animal.dead || animal.breedingBlocked() // WOLF_TAME\n"
         "        || !isBreedingFood(animal.mobType(), item)) {\n",
         "    // CAT: raw cod or salmon offered to a wild adult cat: 1 in 3 tames it.\n"
         "    if (animal.mobType() == MobType::Cat && !animal.dying && !animal.dead &&\n"
         "        !animal.isBaby() && isBreedingFood(MobType::Cat, item) &&\n"
         "        !static_cast<Cat&>(animal).isTamed()) {\n"
         "        static_cast<Cat&>(animal).tryTame();\n"
         "        return true;\n"
         "    }\n"
         "    if (animal.dying || animal.dead || animal.breedingBlocked() // WOLF_TAME\n"
         "        || !isBreedingFood(animal.mobType(), item)) {\n"),
    ],
    ENTITY_MANAGER: [
        ("                if (other->mobType() != MobType::Ocelot || other->dying || other->dead) continue;\n",
         "                if ((other->mobType() != MobType::Ocelot && other->mobType() != MobType::Cat) ||\n"
         "                    other->dying || other->dead) // CAT: creepers fear cats too\n"
         "                    continue;\n"),
    ],
    MAIN: [
        ('#include "entities/mobs/passive/donkey/DonkeyModel.hpp"\n',
         '#include "entities/mobs/passive/donkey/DonkeyModel.hpp"\n'
         '#include "entities/mobs/passive/cat/Cat.hpp"      // CAT\n'
         '#include "entities/mobs/passive/cat/CatModel.hpp" // CAT\n'),
        ('    if (!DonkeyModel::initialize())\n        std::cerr << "Donkey model unavailable\\n";\n',
         '    if (!DonkeyModel::initialize())\n        std::cerr << "Donkey model unavailable\\n";\n'
         '    if (!CatModel::initialize()) // CAT\n'
         '        std::cerr << "Cat skins unavailable\\n";\n'),
        ("    DonkeyModel::shutdown();\n", "    DonkeyModel::shutdown();\n    CatModel::shutdown(); // CAT\n"),
        ("        case MobType::Ocelot:\n            return std::make_unique<Ocelot>(position, true); // OCELOT_V1\n",
         "        case MobType::Ocelot:\n            return std::make_unique<Ocelot>(position, true); // OCELOT_V1\n"
         "        case MobType::Cat: { // CAT: the kitten of two tamed cats is tamed and stands\n"
         "            auto kitten = std::make_unique<Cat>(position, true, Cat::randomVariant());\n"
         "            kitten->tame(false);\n"
         "            return kitten;\n"
         "        }\n"),
        (SIT_ANCHOR, CAT_CLICK),
        (KEY_ANCHOR, KEY_NEW),
        (SPAWN_ANCHOR, SPAWN_NEW),
    ],
}

results = {}
for path, pairs in PATCHES.items():
    if os.path.exists(path + ".bak_cat"):
        sys.exit(f"Already applied ({path}.bak_cat exists). Nothing changed.")
    text = open(path, encoding="utf-8").read()
    for old, new in pairs:
        if text.count(old) != 1:
            sys.exit(f"ERROR in {path}: expected 1 match, found {text.count(old)} for:\n{old}\n"
                     "Nothing was changed.")
        text = text.replace(old, new)
    results[path] = text

os.makedirs(DIR, exist_ok=True)
for path, text in results.items():
    shutil.copy2(path, path + ".bak_cat")
    open(path, "w", encoding="utf-8", newline="\n").write(text)
    print("patched", path)
for path, content in NEW_FILES.items():
    open(path, "w", encoding="utf-8", newline="\n").write(content)
    print("created", path)

tex = os.path.join(ROOT, "assets", "textures", "entity", "cat")
missing = [f"cat_{n}{b}.png" for n in ("tabby", "black", "red", "siamese", "british_shorthair", "calico",
                                        "persian", "ragdoll", "white", "jellie", "all_black")
           for b in ("", "_baby") if not os.path.exists(os.path.join(tex, f"cat_{n}{b}.png"))]
missing += [n for n in ("cat_collar.png", "cat_collar_baby.png") if not os.path.exists(os.path.join(tex, n))]
if missing:
    print(f"\nNOTE: missing in {tex}: {', '.join(missing)}")
print(f"\nDone. Debug key: {KEY} spawns a cat. Rebuild the whole project (MobSound.hpp changed).")
