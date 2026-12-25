#!/usr/bin/env python3
"""POLAR_BEAR: adds the polar bear (adult + cub) to the game.

New files  : src/entities/mobs/passive/polarbear/{PolarBear,PolarBearModel}.{hpp,cpp}
             (CMake picks them up by itself: src/entities/*.cpp is a GLOB_RECURSE)
Patched    : Entity.hpp (MobType::PolarBear), MobSound.hpp + SoundManager.cpp (6 sounds),
             EntityManager.cpp (cubs follow an adult, adults guard their cub), main.cpp
             (model load/unload, bite damage 6, natural spawn in Snowy Plains / Ice Spikes).

Behaviour : wanders; if you hit an adult it chases and bites you for ~20 s; an adult also
            attacks when you come within 10 blocks of its cub (cub within 8 blocks of the adult);
            hurting a cub angers the adults near it (18 blocks); cubs follow the nearest adult
            and flee when hurt, never attack. Cubs grow up after 5 minutes. No drops yet.
Spawn     : every 30-45 s, up to 5 bears, 20-40 blocks from you, on snow in Snowy Plains and
            Ice Spikes, 30% of the time with a cub next to the adult.
Sounds    : assets/audio/entities/polarbear (+ polarbear_baby/idle*) as in your folders.

Idempotent (marker POLAR_BEAR). Backups: <file>.before_polar_bear. Run from the project root,
then rebuild (cmake re-globs by itself: run `cmake --build build`).
Knobs: constants at the top of PolarBear.cpp (speed, anger time, reach), and the spawn block in main.cpp.
"""
import sys
from pathlib import Path

MARK = "POLAR_BEAR"
BACKUP = ".before_polar_bear"

NEW_FILES = {
    'PolarBearModel.hpp': '#pragma once\n\n#include "entities/render/SkinModel.hpp"\n\n// POLAR_BEAR: models for the adult polar bear (polarbear.png, 128 x 64) and the cub\n// (polarbear_baby.png, 64 x 64, its own box layout).\nnamespace PolarBearModel {\n\nenum Part {\n    BodyRear,      // 14 x 14 x 11 box, turned 90 degrees when drawn (see BodyRotation)\n    BodyFront,     // 12 x 12 x 10 box, turned 90 degrees when drawn\n    Head,\n    Mouth,\n    LeftEar,\n    RightEar,\n    LeftHindLeg,\n    RightHindLeg,\n    LeftFrontLeg,\n    RightFrontLeg,\n    PartCount\n};\n\nenum CubPart {\n    CubBody,\n    CubHead,\n    CubMuzzle,\n    CubLeftEar,\n    CubRightEar,\n    CubLeftHindLeg,\n    CubRightHindLeg,\n    CubLeftFrontLeg,\n    CubRightFrontLeg,\n    CubPartCount\n};\n\nconstexpr float BodyRotation = 90.0f;\n\nbool initialize();\nvoid shutdown();\nconst SkinModel* get();\nconst SkinModel* getCub();   // nullptr when the cub skin could not be loaded\n\n}\n',
    'PolarBearModel.cpp': '#include "entities/mobs/passive/polarbear/PolarBearModel.hpp"\n\n#include <iostream>\n#include <memory>\n#include <vector>\n\nnamespace {\n\nconstexpr float PixelScale = 1.0f / 16.0f;\nstd::unique_ptr<SkinModel> adultModel;\nstd::unique_ptr<SkinModel> cubModel;\n\n// Adult (128 x 64), converted from the vanilla model like the llama: y up with the feet on\n// y = 0, front of the mob = +z (y\' = 24 - y, z\' = -z). Boxes are relative to their pivot.\n//   head 7x7x7 at (0,0)   mouth 5x3x3 at (0,44)   ears 2x2x1 at (26,0)\n//   body 14x14x11 at (0,19) + 12x12x10 at (39,0), both stored upright and turned by 90\n//   degrees when drawn (like the llama body)\n//   hind legs 4x10x8 at (50,22)   front legs 4x10x6 at (50,40)\nstd::vector<ModelPart> makeParts() {\n    using namespace PolarBearModel;\n    const Vec3 headPivot{0.0f, 14.0f, 16.0f};\n    std::vector<ModelPart> parts(PartCount);\n    parts[BodyRear] = {{0.0f, 13.5f, -6.0f}, {-7.0f, -7.0f, -5.5f}, {7.0f, 7.0f, 5.5f}, 0, 19};\n    parts[BodyFront] = {{0.0f, 13.0f, 7.0f}, {-6.0f, -6.0f, -5.0f}, {6.0f, 6.0f, 5.0f}, 39, 0};\n    parts[Head] = {headPivot, {-3.5f, -4.0f, -4.0f}, {3.5f, 3.0f, 3.0f}, 0, 0};\n    parts[Mouth] = {headPivot, {-2.5f, -4.0f, 3.0f}, {2.5f, -1.0f, 6.0f}, 0, 44};\n    parts[LeftEar] = {headPivot, {2.5f, 2.0f, 0.0f}, {4.5f, 4.0f, 1.0f}, 26, 0};\n    parts[RightEar] = {headPivot, {-4.5f, 2.0f, 0.0f}, {-2.5f, 4.0f, 1.0f}, 26, 0};\n    parts[LeftHindLeg] = {{3.5f, 10.0f, -6.0f}, {-2.0f, -10.0f, -6.0f}, {2.0f, 0.0f, 2.0f}, 50, 22};\n    parts[RightHindLeg] = {{-3.5f, 10.0f, -6.0f}, {-2.0f, -10.0f, -6.0f}, {2.0f, 0.0f, 2.0f}, 50, 22};\n    parts[LeftFrontLeg] = {{2.5f, 10.0f, 7.0f}, {-2.0f, -10.0f, -4.0f}, {2.0f, 0.0f, 2.0f}, 50, 40};\n    parts[RightFrontLeg] = {{-2.5f, 10.0f, 7.0f}, {-2.0f, -10.0f, -4.0f}, {2.0f, 0.0f, 2.0f}, 50, 40};\n    return parts;\n}\n\n// Cub skin layout (64 x 64), read from polarbear_baby.png:\n//   head 6x5x4 at (0,0)   ears 2x2x1 at (20,0) and (26,0)   muzzle 4x2x2 at (20,3)\n//   body 8x7x12 at (0,9) (not turned)   legs 3x3x3 at (0,28), (12,28), (0,34), (12,34)\n// Sizes and UVs come from the skin; where each box sits is my own design.\nstd::vector<ModelPart> makeCubParts() {\n    using namespace PolarBearModel;\n    const Vec3 headPivot{0.0f, 7.0f, 6.0f};\n    std::vector<ModelPart> parts(CubPartCount);\n    parts[CubBody] = {{0.0f, 6.5f, 0.0f}, {-4.0f, -3.5f, -6.0f}, {4.0f, 3.5f, 6.0f}, 0, 9};\n    parts[CubHead] = {headPivot, {-3.0f, -2.5f, -1.0f}, {3.0f, 2.5f, 3.0f}, 0, 0};\n    parts[CubMuzzle] = {headPivot, {-2.0f, -2.0f, 3.0f}, {2.0f, 0.0f, 5.0f}, 20, 3};\n    parts[CubLeftEar] = {headPivot, {1.5f, 2.0f, 0.0f}, {3.5f, 4.0f, 1.0f}, 20, 0};\n    parts[CubRightEar] = {headPivot, {-3.5f, 2.0f, 0.0f}, {-1.5f, 4.0f, 1.0f}, 26, 0};\n    parts[CubLeftHindLeg] = {{2.5f, 3.0f, -4.5f}, {-1.5f, -3.0f, -1.5f}, {1.5f, 0.0f, 1.5f}, 0, 28};\n    parts[CubRightHindLeg] = {{-2.5f, 3.0f, -4.5f}, {-1.5f, -3.0f, -1.5f}, {1.5f, 0.0f, 1.5f}, 12, 28};\n    parts[CubLeftFrontLeg] = {{2.5f, 3.0f, 4.5f}, {-1.5f, -3.0f, -1.5f}, {1.5f, 0.0f, 1.5f}, 0, 34};\n    parts[CubRightFrontLeg] = {{-2.5f, 3.0f, 4.5f}, {-1.5f, -3.0f, -1.5f}, {1.5f, 0.0f, 1.5f}, 12, 34};\n    return parts;\n}\n\n}\n\nnamespace PolarBearModel {\n\nbool initialize() {\n    shutdown();\n    const char* adultPath = "assets/textures/entity/bear/polarbear.png";\n    const char* cubPath = "assets/textures/entity/bear/polarbear_baby.png";\n    adultModel = std::make_unique<SkinModel>(adultPath, makeParts(), PixelScale);\n    if (!adultModel->isValid()) {\n        std::cerr << "Could not load polar bear skin \'" << adultPath << "\'\\n";\n        adultModel.reset();\n    }\n    cubModel = std::make_unique<SkinModel>(cubPath, makeCubParts(), PixelScale);\n    if (!cubModel->isValid()) {\n        std::cerr << "Could not load polar bear cub skin \'" << cubPath << "\'\\n";\n        cubModel.reset();\n    }\n    return adultModel != nullptr;\n}\n\nvoid shutdown() {\n    adultModel.reset();\n    cubModel.reset();\n}\n\nconst SkinModel* get() { return adultModel.get(); }\nconst SkinModel* getCub() { return cubModel.get(); }\n\n}\n',
    'PolarBear.hpp': '#pragma once\n\n#include "entities/ai/Flee.hpp"\n#include "entities/ai/Wander.hpp"\n#include "entities/core/Entity.hpp"\n#include "entities/mobs/passive/polarbear/PolarBearModel.hpp"\n\n// POLAR_BEAR: a neutral mob. It wanders until it is hurt, then the adult chases and bites\n// the player for a while. An adult also attacks a player who comes close to its cub, and\n// a hurt cub makes the adults around it angry. Cubs follow the nearest adult and run away\n// when hurt; they never attack.\nclass PolarBear : public Entity {\npublic:\n    explicit PolarBear(Vec3 feetPosition, bool baby = false);\n\n    MobType mobType() const override { return MobType::PolarBear; }\n    void update(World& world, Vec3 playerPosition, float deltaTime) override;\n    void draw(GLuint shaderProgram) const override;\n    void onHurt(bool died) override;\n    void onHerdAlarm(Vec3 awayDirection) override;\n\n    // True once when an angry adult is within reach of the player (then main.cpp hurts\n    // the player). Restarts a cooldown.\n    bool attackPlayer(Vec3 playerPosition);\n\n    // Set by EntityManager every frame.\n    void setProtectingCub(bool value) { protectingCub = value; }\n    void setMother(bool has, Vec3 position) { hasMother = has; motherPosition = position; }\n    bool isAngry() const { return angerTimer > 0.0f; }\n\nprivate:\n    void makeAngry(float seconds);\n\n    Wander wander;\n    Flee flee;\n    float walkPhase{0.0f};\n    float walkBlend{0.0f};\n    float stateTimer{0.0f};\n    float sayTimer{10.0f};\n    float angerTimer{0.0f};\n    float attackCooldown{0.0f};\n    int lastStepIndex{0};\n    bool protectingCub{false};\n    bool hasMother{false};\n    Vec3 motherPosition{0.0f, 0.0f, 0.0f};\n};\n',
    'PolarBear.cpp': '#include "entities/mobs/passive/polarbear/PolarBear.hpp"\n\n#include "entities/core/EntityPhysics.hpp"\n#include "Player.hpp"\n\n#include <algorithm>\n#include <array>\n#include <cmath>\n#include <random>\n\nnamespace {\n\nconstexpr float Width = 1.4f;\nconstexpr float Height = 1.4f;\nconstexpr float WanderSpeed = 1.0f;\nconstexpr float ChaseSpeed = 4.6f;\nconstexpr float FleeSpeed = 3.6f;\nconstexpr float FollowSpeed = 2.0f;       // a cub catching up with its mother\nconstexpr float FollowDistance = 4.0f;    // ...when it is farther away than this\nconstexpr float FleeSeconds = 4.0f;\nconstexpr float AngrySeconds = 20.0f;     // how long a hit adult keeps hunting\nconstexpr float ProtectSeconds = 5.0f;    // anger kept up while the player is near a cub\nconstexpr float GiveUpDistance = 28.0f;   // an angry bear loses the player beyond this\nconstexpr float HoldDistance = 1.1f;      // stops here (centre to centre) and bites\nconstexpr float AttackReach = 0.6f;       // gap between the two hit boxes\nconstexpr float AttackCooldownSeconds = 1.6f;\nconstexpr float TurnSpeed = 240.0f;\nconstexpr float JumpSpeed = 8.5f;\nconstexpr float Pi = 3.14159265f;\n\nfloat randomRange(float low, float high) {\n    static std::mt19937 generator{std::random_device{}()};\n    return std::uniform_real_distribution<float>(low, high)(generator);\n}\n\nfloat wrapDegrees(float angle) {\n    while (angle > 180.0f) angle -= 360.0f;\n    while (angle < -180.0f) angle += 360.0f;\n    return angle;\n}\n\nVec3 awayDirection(Vec3 knockback) {\n    const float length = std::sqrt(knockback.x * knockback.x + knockback.z * knockback.z);\n    if (length < 0.01f) {\n        const float angle = randomRange(0.0f, 6.28318530718f);\n        return {std::cos(angle), 0.0f, std::sin(angle)};\n    }\n    return {knockback.x / length, 0.0f, knockback.z / length};\n}\n\n}\n\n// Health units are vanilla hit points (a polar bear has 30).\nPolarBear::PolarBear(Vec3 feetPosition, bool baby)\n    : Entity(feetPosition, Width, Height, 30.0f) {\n    if (baby) startAsBaby();\n    yaw = randomRange(-180.0f, 180.0f);\n    stateTimer = randomRange(3.0f, 10.0f);\n    sayTimer = randomRange(6.0f, 16.0f);\n}\n\nvoid PolarBear::makeAngry(float seconds) {\n    if (isBaby()) return;\n    if (angerTimer <= 0.0f) pendingSounds.push_back(MobSound::PolarBearWarning);\n    angerTimer = std::max(angerTimer, seconds);\n}\n\nvoid PolarBear::onHurt(bool died) {\n    if (isBaby()) {\n        // A hurt (or killed) cub makes the adults around it angry.\n        herdAlarm = true;\n        herdAlarmDirection = awayDirection(knockback);\n    }\n    if (died) {\n        pendingSounds.push_back(MobSound::PolarBearDeath);\n        return;\n    }\n    pendingSounds.push_back(MobSound::PolarBearHurt);\n    if (isBaby()) {\n        flee.start(awayDirection(knockback), FleeSeconds);\n    } else {\n        makeAngry(AngrySeconds);\n    }\n}\n\nvoid PolarBear::onHerdAlarm(Vec3 awayDirection) {\n    (void)awayDirection;\n    if (dying || dead) return;\n    makeAngry(AngrySeconds);   // only adults react; only cubs raise the alarm\n}\n\nbool PolarBear::attackPlayer(Vec3 playerPosition) {\n    if (isBaby() || dying || dead || angerTimer <= 0.0f || attackCooldown > 0.0f) return false;\n    const float dx = std::max(\n        0.0f, std::abs(position.x - playerPosition.x) - (width + Player::Width) * 0.5f);\n    const float dz = std::max(\n        0.0f, std::abs(position.z - playerPosition.z) - (width + Player::Width) * 0.5f);\n    const float verticalGap = std::max({\n        0.0f,\n        playerPosition.y - (position.y + height),\n        position.y - (playerPosition.y + Player::Height)\n    });\n    if (dx * dx + dz * dz > AttackReach * AttackReach || verticalGap > 0.5f) return false;\n    attackCooldown = AttackCooldownSeconds;\n    pendingSounds.push_back(MobSound::PolarBearWarning);\n    return true;\n}\n\nvoid PolarBear::update(World& world, Vec3 playerPosition, float deltaTime) {\n    const float dxToPlayer = playerPosition.x - position.x;\n    const float dzToPlayer = playerPosition.z - position.z;\n    const float horizontalToPlayer = std::sqrt(dxToPlayer * dxToPlayer + dzToPlayer * dzToPlayer);\n    if (horizontalToPlayer > 100.0f) {\n        dead = true;\n        return;\n    }\n    if (dying) {\n        velocity.x = 0.0f;\n        velocity.z = 0.0f;\n        EntityPhysics::step(world, *this, deltaTime);\n        return;\n    }\n    advanceGrowth(deltaTime);\n    attackCooldown = std::max(0.0f, attackCooldown - deltaTime);\n    angerTimer = std::max(0.0f, angerTimer - deltaTime);\n    const bool adult = !isBaby();\n    if (adult && protectingCub) makeAngry(ProtectSeconds);\n    if (angerTimer > 0.0f && horizontalToPlayer > GiveUpDistance) angerTimer = 0.0f;\n\n    Vec3 direction{0.0f, 0.0f, 0.0f};\n    float speed = WanderSpeed;\n    const bool chasing = adult && angerTimer > 0.0f;\n    if (chasing) {\n        speed = ChaseSpeed;\n        if (horizontalToPlayer > HoldDistance) {\n            direction = {dxToPlayer / horizontalToPlayer, 0.0f, dzToPlayer / horizontalToPlayer};\n        }\n    } else if (flee.active()) {\n        direction = flee.update(deltaTime);\n        speed = FleeSpeed;\n    } else if (!adult && hasMother) {\n        const float dx = motherPosition.x - position.x;\n        const float dz = motherPosition.z - position.z;\n        if (dx * dx + dz * dz > FollowDistance * FollowDistance) {\n            direction = normalize({dx, 0.0f, dz});\n            speed = FollowSpeed;\n        } else {\n            direction = wander.update(deltaTime);\n        }\n    } else {\n        direction = wander.update(deltaTime);\n    }\n\n    const bool moving = direction.x != 0.0f || direction.z != 0.0f;\n    velocity.x = direction.x * speed;\n    velocity.z = direction.z * speed;\n    if (moving && grounded && collidedHorizontally) velocity.y = JumpSpeed;\n\n    Vec3 facing = direction;\n    if (chasing && !moving) facing = {dxToPlayer, 0.0f, dzToPlayer};\n    if (facing.x != 0.0f || facing.z != 0.0f) {\n        const float targetYaw = std::atan2(facing.x, facing.z) * 57.29577951f;\n        const float maxTurn = TurnSpeed * deltaTime;\n        yaw = wrapDegrees(yaw + std::clamp(wrapDegrees(targetYaw - yaw), -maxTurn, maxTurn));\n    }\n\n    EntityPhysics::step(world, *this, deltaTime);\n    walkBlend += ((moving ? 1.0f : 0.0f) - walkBlend) * std::min(1.0f, 8.0f * deltaTime);\n    if (moving) walkPhase += speed * deltaTime * 2.4f;\n\n    const int stepIndex = static_cast<int>(walkPhase / Pi);\n    if (stepIndex != lastStepIndex) {\n        lastStepIndex = stepIndex;\n        if (grounded && moving) pendingSounds.push_back(MobSound::PolarBearStep);\n    }\n\n    sayTimer -= deltaTime;\n    if (sayTimer <= 0.0f) {\n        pendingSounds.push_back(adult ? MobSound::PolarBearSay : MobSound::PolarBearBabySay);\n        sayTimer = adult ? randomRange(12.0f, 28.0f) : randomRange(6.0f, 14.0f);\n    }\n}\n\nvoid PolarBear::draw(GLuint shaderProgram) const {\n    const float progress = deathProgress();\n    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));\n    const float roll = -90.0f * fall;\n    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress)\n                              : hurtTimer / Entity::HurtDuration;\n    const bool running = angerTimer > 0.0f || flee.active();\n    const float swing = std::sin(walkPhase) * (running ? 42.0f : 28.0f) * walkBlend;\n    const float headAngle = std::sin(walkPhase * 0.5f) * 3.0f * walkBlend;\n\n    if (isBaby()) {\n        const SkinModel* cub = PolarBearModel::getCub();\n        if (cub == nullptr) return;\n        std::array<float, PolarBearModel::CubPartCount> angles{};\n        angles[PolarBearModel::CubLeftFrontLeg] = swing;\n        angles[PolarBearModel::CubRightHindLeg] = swing;\n        angles[PolarBearModel::CubRightFrontLeg] = -swing;\n        angles[PolarBearModel::CubLeftHindLeg] = -swing;\n        angles[PolarBearModel::CubHead] = headAngle;\n        angles[PolarBearModel::CubMuzzle] = headAngle;\n        angles[PolarBearModel::CubLeftEar] = headAngle;\n        angles[PolarBearModel::CubRightEar] = headAngle;\n        // The cub model is already small: grow it from 100% to 120% while it matures.\n        const float scale = 1.0f + 0.4f * (modelScale() - 0.5f);\n        cub->draw(shaderProgram, position, yaw, angles.data(), angles.size(),\n                  flash, roll, nullptr, nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f},\n                  Vec3{0.0f, 0.0f, 0.0f}, Vec3{scale, scale, scale});\n        return;\n    }\n\n    const SkinModel* model = PolarBearModel::get();\n    if (model == nullptr) return;\n    std::array<float, PolarBearModel::PartCount> angles{};\n    angles[PolarBearModel::BodyRear] = PolarBearModel::BodyRotation;\n    angles[PolarBearModel::BodyFront] = PolarBearModel::BodyRotation;\n    angles[PolarBearModel::LeftFrontLeg] = swing;\n    angles[PolarBearModel::RightHindLeg] = swing;\n    angles[PolarBearModel::RightFrontLeg] = -swing;\n    angles[PolarBearModel::LeftHindLeg] = -swing;\n    angles[PolarBearModel::Head] = headAngle;\n    angles[PolarBearModel::Mouth] = headAngle;\n    angles[PolarBearModel::LeftEar] = headAngle;\n    angles[PolarBearModel::RightEar] = headAngle;\n    const float scale = modelScale();\n    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(),\n                flash, roll, nullptr, nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f},\n                Vec3{0.0f, 0.0f, 0.0f}, Vec3{scale, scale, scale});\n}\n',
}


def find_root():
    here = Path(__file__).resolve().parent
    for c in (Path.cwd(), here, here.parent):
        if (c / "src" / "main.cpp").exists():
            return c
    sys.exit("src/main.cpp not found - run this from the project root.")


def locate(root, name, preferred):
    for rel in preferred:
        if (root / rel).exists():
            return root / rel
    hits = [h for h in (root / "src").rglob(name) if "build" not in h.parts]
    if len(hits) == 1:
        return hits[0]
    sys.exit(f"{name}: cannot find it ({len(hits)} candidates) - nothing changed.")


# ---------------- patch texts ----------------

SOUND_GAINS = """    case MobSound::PolarBearSay: return 0.8f;      // POLAR_BEAR
    case MobSound::PolarBearBabySay: return 0.7f;
    case MobSound::PolarBearHurt: return 1.0f;
    case MobSound::PolarBearDeath: return 1.0f;
    case MobSound::PolarBearStep: return 0.45f;
    case MobSound::PolarBearWarning: return 1.0f;
"""

SOUND_SOURCES = """        {MobSound::PolarBearSay, "entities/polarbear", numberedNames("idle", 4)},   // POLAR_BEAR
        {MobSound::PolarBearBabySay, "entities/polarbear_baby", numberedNames("idle", 4)},
        {MobSound::PolarBearHurt, "entities/polarbear", numberedNames("hurt", 4)},
        {MobSound::PolarBearDeath, "entities/polarbear", numberedNames("death", 3)},
        {MobSound::PolarBearStep, "entities/polarbear", numberedNames("step", 4)},
        {MobSound::PolarBearWarning, "entities/polarbear", numberedNames("warning", 3)},
"""

FAMILY_FN = """// POLAR_BEAR: adults guard their cub (angry while the player is near a cub that is near
// them); cubs follow the nearest adult.
void updatePolarBearFamily(const std::vector<std::unique_ptr<Entity>>& list,
                           Vec3 playerPosition) {
    constexpr float GuardRange = 8.0f;    // a cub this close to an adult counts as its cub
    constexpr float ThreatRange = 10.0f;  // the player this close to that cub provokes the adult
    constexpr float MotherRange = 24.0f;
    for (const auto& entity : list) {
        if (entity->mobType() != MobType::PolarBear) continue;
        PolarBear* bear = static_cast<PolarBear*>(entity.get());
        bool protecting = false;
        bool hasMother = false;
        Vec3 mother{0.0f, 0.0f, 0.0f};
        float bestMother = MotherRange * MotherRange;
        if (!entity->dying && !entity->dead) {
            for (const auto& other : list) {
                if (other.get() == entity.get() || other->mobType() != MobType::PolarBear
                    || other->dying || other->dead) {
                    continue;
                }
                const float dx = other->position.x - entity->position.x;
                const float dz = other->position.z - entity->position.z;
                const float distance = dx * dx + dz * dz;
                if (entity->isBaby() && !other->isBaby()) {
                    if (distance < bestMother) {
                        bestMother = distance;
                        hasMother = true;
                        mother = other->position;
                    }
                } else if (!entity->isBaby() && other->isBaby() && distance <= GuardRange * GuardRange) {
                    const float px = playerPosition.x - other->position.x;
                    const float pz = playerPosition.z - other->position.z;
                    if (px * px + pz * pz <= ThreatRange * ThreatRange) protecting = true;
                }
            }
        }
        bear->setProtectingCub(protecting);
        bear->setMother(hasMother, mother);
    }
}
"""

MAIN_SPAWN = """        // POLAR_BEAR: bears (sometimes with a cub) wander the snowy biomes.
        polarBearSpawnTimer -= deltaTime;
        if (polarBearSpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextPolarBearSpawnDelay(30.0f, 45.0f);
            polarBearSpawnTimer = nextPolarBearSpawnDelay(naturalMobSpawnRandom);

            constexpr int MaximumNaturalPolarBears = 5;
            int polarBearCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::PolarBear) ++polarBearCount;
            }
            // Feet height of a free snowy spot at (x, z), or a negative number.
            const auto polarBearSpot = [&](int x, int z) -> float {
                if (!world.isChunkLoadedAt(x, z)) return -1.0f;
                const BiomeType biome = world.biomeAtWorld(x, z);
                if (biome != BiomeType::SnowyPlains && biome != BiomeType::IceSpikes) {
                    return -1.0f;
                }
                const int surface = world.terrainHeightAt(x, z);
                Block ground = Block::Air;
                Block lower = Block::Air;
                Block upper = Block::Air;
                if (!world.tryGetBlockAtWorld(x, surface, z, ground)
                    || (ground != Block::Snow && ground != Block::SnowyGrass
                        && ground != Block::SnowLayer)
                    || !world.tryGetBlockAtWorld(x, surface + 1, z, lower)
                    || (lower != Block::Air && lower != Block::SnowLayer)
                    || !world.tryGetBlockAtWorld(x, surface + 2, z, upper)
                    || upper != Block::Air) {
                    return -1.0f;
                }
                for (const auto& entity : entityManager.entities()) {
                    const float dx = entity->position.x - (static_cast<float>(x) + 0.5f);
                    const float dz = entity->position.z - (static_cast<float>(z) + 0.5f);
                    if (dx * dx + dz * dz < 4.0f) return -1.0f;
                }
                return static_cast<float>(surface + 1) + (lower == Block::SnowLayer ? 0.2f : 0.0f);
            };
            if (polarBearCount < MaximumNaturalPolarBears) {
                std::uniform_real_distribution<float> angleDistribution(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> distanceDistribution(20.0f, 40.0f);
                const Vec3 playerPosition = player.position();
                for (int attempt = 0; attempt < 24; ++attempt) {
                    const float angle = angleDistribution(naturalMobSpawnRandom);
                    const float distance = distanceDistribution(naturalMobSpawnRandom);
                    const int x = static_cast<int>(std::floor(
                        playerPosition.x + std::cos(angle) * distance));
                    const int z = static_cast<int>(std::floor(
                        playerPosition.z + std::sin(angle) * distance));
                    const float feetY = polarBearSpot(x, z);
                    if (feetY < 0.0f) continue;
                    entityManager.spawn(std::make_unique<PolarBear>(
                        Vec3{static_cast<float>(x) + 0.5f, feetY,
                             static_cast<float>(z) + 0.5f}, false));
                    ++polarBearCount;
                    if (polarBearCount < MaximumNaturalPolarBears
                        && std::bernoulli_distribution(0.3)(naturalMobSpawnRandom)) {
                        constexpr int CubOffsets[4][2] = {{2, 0}, {-2, 0}, {0, 2}, {0, -2}};
                        for (const auto& offset : CubOffsets) {
                            const float cubY = polarBearSpot(x + offset[0], z + offset[1]);
                            if (cubY < 0.0f) continue;
                            entityManager.spawn(std::make_unique<PolarBear>(
                                Vec3{static_cast<float>(x + offset[0]) + 0.5f, cubY,
                                     static_cast<float>(z + offset[1]) + 0.5f}, true));
                            ++polarBearCount;
                            break;
                        }
                    }
                    break;
                }
            }
        }
"""

MAIN_ATTACK = """        // POLAR_BEAR: an angry adult bear that reaches the player bites (6 damage).
        for (const auto& entity : entityManager.entities()) {
            if (entity->mobType() == MobType::PolarBear
                && static_cast<PolarBear*>(entity.get())->attackPlayer(player.position())) {
                if (shieldBlocks(entity->position)) {
                    soundManager.playGlobalSound(MobSound::ShieldBlock);
                } else if (survival.damage(6.0f, inventory)) {
                    soundManager.playGlobalSound(MobSound::PlayerHurt);
                    survival.addExhaustion(0.1f);
                }
            }
        }
"""

# (relative-path candidates, file name, [(anchor, replacement)])
def patches():
    return [
        ("Entity.hpp", ["src/entities/core/Entity.hpp"], [
            ("    Unknown\n};",
             "    PolarBear,   // POLAR_BEAR\n    Unknown\n};")]),
        ("MobSound.hpp", ["src/MobSound.hpp"], [
            ("    Count\n};",
             "    PolarBearSay,   // POLAR_BEAR\n    PolarBearBabySay,\n"
             "    PolarBearHurt,\n    PolarBearDeath,\n    PolarBearStep,\n    PolarBearWarning,\n    Count\n};")]),
        ("SoundManager.cpp", ["src/SoundManager.cpp"], [
            ("    case MobSound::Count: break;\n",
             SOUND_GAINS + "    case MobSound::Count: break;\n"),
            ("    };\n    for (const Source& source : sources) {\n",
             SOUND_SOURCES + "    };\n    for (const Source& source : sources) {\n")]),
        ("EntityManager.cpp", ["src/entities/core/EntityManager.cpp"], [
            ('#include "entities/core/EntityManager.hpp"\n',
             '#include "entities/core/EntityManager.hpp"\n#include "entities/mobs/passive/polarbear/PolarBear.hpp"   // POLAR_BEAR\n'),
            ("}\n\nEntity* EntityManager::spawn(std::unique_ptr<Entity> entity) {",
             "\n" + FAMILY_FN + "}\n\nEntity* EntityManager::spawn(std::unique_ptr<Entity> entity) {"),
            ("    updateHerdMates(list);   // HERD\n",
             "    updateHerdMates(list);   // HERD\n    updatePolarBearFamily(list, playerPosition);   // POLAR_BEAR\n")]),
        ("main.cpp", ["src/main.cpp"], [
            ('#include "entities/mobs/passive/llama/LlamaSpit.hpp"\n',
             '#include "entities/mobs/passive/llama/LlamaSpit.hpp"\n#include "entities/mobs/passive/polarbear/PolarBear.hpp"   // POLAR_BEAR\n'),
            ('    if (!LlamaModel::initialize()) std::cerr << "Llama model unavailable\\n";\n',
             '    if (!LlamaModel::initialize()) std::cerr << "Llama model unavailable\\n";\n'
             '    if (!PolarBearModel::initialize()) std::cerr << "Polar bear model unavailable\\n";   // POLAR_BEAR\n'),
            ("    LlamaModel::shutdown();\n",
             "    LlamaModel::shutdown();\n    PolarBearModel::shutdown();   // POLAR_BEAR\n"),
            ("        // LLAMA_SPIT: hurt llamas spit at the player; a spit that reaches the player hurts.\n",
             MAIN_ATTACK + "        // LLAMA_SPIT: hurt llamas spit at the player; a spit that reaches the player hurts.\n"),
            ("    float llamaSpawnTimer = 25.0f;\n",
             "    float llamaSpawnTimer = 25.0f;\n    float polarBearSpawnTimer = 30.0f;   // POLAR_BEAR\n"),
            ("        passiveAnimalSpawnTimer -= deltaTime;\n",
             MAIN_SPAWN + "        passiveAnimalSpawnTimer -= deltaTime;\n")]),
    ]


def main():
    root = find_root()
    dry = "--dry-run" in sys.argv
    newdir = root / "src" / "entities" / "mobs" / "passive" / "polarbear"

    plan = []
    for name, pref, edits in patches():
        path = locate(root, name, pref)
        text = path.read_text(encoding="utf-8")
        if MARK in text:
            print(f"  {path.relative_to(root)}: already patched")
            continue
        for anchor, _ in edits:
            n = text.count(anchor)
            if n != 1:
                sys.exit(f"{MARK}: nothing changed. {path.relative_to(root)}: anchor found {n} times "
                         f"(expected 1):\n{anchor[:160]!r}\nThe file was edited? Send it to me.")
        new = text
        for anchor, repl in edits:
            new = new.replace(anchor, repl, 1)
        plan.append((path, text, new))

    if dry:
        print(f"{MARK}: dry run OK - {len(plan)} file(s) would be patched.")
        return

    newdir.mkdir(parents=True, exist_ok=True)
    for fname, content in NEW_FILES.items():
        target = newdir / fname
        if target.exists():
            print(f"  {target.relative_to(root)}: exists, kept")
        else:
            target.write_text(content, encoding="utf-8")
            print(f"  {target.relative_to(root)}: written")
    for path, old, new in plan:
        backup = path.with_name(path.name + BACKUP)
        if not backup.exists():
            backup.write_text(old, encoding="utf-8")
        path.write_text(new, encoding="utf-8")
        print(f"  {path.relative_to(root)}: patched")
    print(f"{MARK}: done. Rebuild with: cmake --build build   (cmake re-globs the new .cpp files)")


main()
