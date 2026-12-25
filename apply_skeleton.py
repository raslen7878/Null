#!/usr/bin/env python3
"""apply_skeleton.py - SKELETON: the skeleton mob, its arrows, and the Bone / Arrow items.

New files : src/entities/mobs/hostile/skeleton/{SkeletonModel,Skeleton,Arrow}.{hpp,cpp}
            (CMake picks them up by itself: src/entities/*.cpp is a GLOB_RECURSE)
Items     : Bone (items/bone.png) and Arrow (items/arrow.png) are appended to CraftItem, so saved
            item ids stay valid. Their icons are loaded at run time by enum index (like the slime ball).
Patched   : Entity.hpp (MobType::Skeleton, MobType::Arrow), MobSound.hpp + SoundManager.cpp
            (skeleton + bow sounds from assets/audio/entities/skeleton and .../bow),
            Inventory.hpp/.cpp, TextureAtlas.hpp/.cpp, TextureAtlasLayout.hpp (UiRows if needed),
            DroppedItems.cpp, HandRenderer.hpp, InventoryUI.cpp, main.cpp.

Behaviour : the skeleton hunts you within 16 blocks, walks into bow range (15 blocks), stands and
            shoots an arrow every ~1.5 s while it can see you (3 damage, a shield blocks it).
            It burns in daylight like the zombie. Drops 0-2 bones and 0-2 arrows; 5 xp.
            Spawns at night like the zombie (up to 5, in packs of 1-3).
            Arrows stick into walls for 3 s. The skeleton does not draw the bow item yet
            (its arms rise when it aims).
Test key  : ; (semicolon) puts a skeleton where you look.

Idempotent (marker SKELETON), backups <file>.before_skeleton, --dry-run only checks.
Run from the project root, then: cbuild
"""
import math
import re
import sys
from pathlib import Path

MARK = "SKELETON"
BACKUP = ".before_skeleton"
ITEMS = [("Bone", "Bone", "items/bone.png"), ("Arrow", "Arrow", "items/arrow.png")]
STATE = {}

NEW_FILES = {'SkeletonModel.hpp': '#pragma once\n\n#include "entities/render/SkinModel.hpp"\n\n// SKELETON: the skeleton skin (64 x 32, like the zombie\'s layout but with thin 2 px limbs)\n// and the arrow (assets/textures/entity/arrow/arrow.png).\nnamespace SkeletonModel {\n\nenum Part { Head, Body, RightArm, LeftArm, RightLeg, LeftLeg, PartCount };\n\n// Call while the OpenGL context is current.\nbool initialize();\nvoid shutdown();\nconst SkinModel* get();\nconst SkinModel* getArrow();   // one thin box, one part\n\n}\n', 'SkeletonModel.cpp': '#include "entities/mobs/hostile/skeleton/SkeletonModel.hpp"\n\n#include <iostream>\n#include <memory>\n#include <vector>\n\nnamespace {\n\nconstexpr float PixelScale = 0.9375f / 16.0f;   // same proportions as the zombie\nconstexpr float ArrowPixelScale = 1.0f / 12.0f;   // the arrow box is 12 px long = 1 block\nstd::unique_ptr<SkinModel> skeletonModel;\nstd::unique_ptr<SkinModel> arrowModel;\n\nstd::vector<ModelPart> skeletonParts() {\n    std::vector<ModelPart> parts(SkeletonModel::PartCount);\n    parts[SkeletonModel::Head] = {\n        {0.0f, 24.0f, 0.0f}, {-4.0f, 0.0f, -4.0f}, {4.0f, 8.0f, 4.0f}, 0, 0};\n    parts[SkeletonModel::Body] = {\n        {0.0f, 12.0f, 0.0f}, {-4.0f, 0.0f, -2.0f}, {4.0f, 12.0f, 2.0f}, 16, 16};\n    parts[SkeletonModel::RightArm] = {\n        {-5.0f, 22.0f, 0.0f}, {-1.0f, -10.0f, -1.0f}, {1.0f, 2.0f, 1.0f}, 40, 16};\n    parts[SkeletonModel::LeftArm] = {\n        {5.0f, 22.0f, 0.0f}, {-1.0f, -10.0f, -1.0f}, {1.0f, 2.0f, 1.0f}, 40, 16};\n    parts[SkeletonModel::RightLeg] = {\n        {-2.0f, 12.0f, 0.0f}, {-1.0f, -12.0f, -1.0f}, {1.0f, 0.0f, 1.0f}, 0, 16};\n    parts[SkeletonModel::LeftLeg] = {\n        {2.0f, 12.0f, 0.0f}, {-1.0f, -12.0f, -1.0f}, {1.0f, 0.0f, 1.0f}, 0, 16};\n    return parts;\n}\n\nstd::vector<ModelPart> arrowParts() {\n    std::vector<ModelPart> parts(1);\n    // Centred on its pivot; the long side is +Z (the flight direction).\n    parts[0] = {{0.0f, 0.0f, 0.0f}, {-0.5f, -0.5f, -6.0f}, {0.5f, 0.5f, 6.0f}, 0, 0};\n    return parts;\n}\n\n}\n\nnamespace SkeletonModel {\n\nbool initialize() {\n    shutdown();\n    const char* skinPath = "assets/textures/entity/skeleton/skeleton.png";\n    skeletonModel = std::make_unique<SkinModel>(skinPath, skeletonParts(), PixelScale);\n    if (!skeletonModel->isValid()) {\n        std::cerr << "Could not load skeleton skin \'" << skinPath << "\'\\n";\n        skeletonModel.reset();\n    }\n    const char* arrowPath = "assets/textures/entity/arrow/arrow.png";\n    arrowModel = std::make_unique<SkinModel>(arrowPath, arrowParts(), ArrowPixelScale);\n    if (!arrowModel->isValid()) {\n        std::cerr << "Could not load arrow skin \'" << arrowPath << "\'\\n";\n        arrowModel.reset();\n    }\n    return skeletonModel != nullptr;\n}\n\nvoid shutdown() {\n    skeletonModel.reset();\n    arrowModel.reset();\n}\n\nconst SkinModel* get() { return skeletonModel.get(); }\nconst SkinModel* getArrow() { return arrowModel.get(); }\n\n}\n', 'Arrow.hpp': '#pragma once\n\n#include "entities/core/Entity.hpp"\n\n// SKELETON: shared by the skeleton (it aims) and the arrow (it flies), so they always agree.\nnamespace ArrowPhysics {\nconstexpr float Speed = 26.0f;       // blocks per second\nconstexpr float Gravity = 14.0f;     // blocks per second squared (a gentle arc)\nconstexpr float Lifetime = 8.0f;     // seconds in the air\nconstexpr float StuckSeconds = 3.0f; // how long an arrow stays in a wall\n}\n\n// The projectile a skeleton shoots. `position` is its centre. It hurts only the player.\nclass Arrow : public Entity {\npublic:\n    Arrow(Vec3 center, Vec3 launchVelocity);\n\n    void update(World& world, Vec3 playerPosition, float deltaTime) override;\n    void draw(GLuint shaderProgram) const override;\n    MobType mobType() const override { return MobType::Arrow; }\n\n    // True once, when the arrow reached the player (the caller applies the damage).\n    bool takeHit();\n\nprivate:\n    float age{0.0f};\n    float endAge{0.0f};\n    bool stuck{false};\n    bool hit{false};\n    bool hitTaken{false};\n};\n', 'Arrow.cpp': '#include "entities/mobs/hostile/skeleton/Arrow.hpp"\n\n#include "entities/mobs/hostile/skeleton/SkeletonModel.hpp"\n#include "World.hpp"\n\n#include <algorithm>\n#include <array>\n#include <cmath>\n\nnamespace {\nconstexpr float PlayerRadius = 0.5f;       // a little generous\nconstexpr float PlayerReach = 1.9f;        // vertical window around the player\'s position\nconstexpr float StepLength = 0.25f;        // the flight is simulated in steps this long\nconstexpr float RadToDeg = 57.29577951f;\n}\n\nArrow::Arrow(Vec3 center, Vec3 launchVelocity)\n    : Entity(center, 0.25f, 0.25f, 1.0f) {\n    velocity = launchVelocity;\n}\n\nvoid Arrow::update(World& world, Vec3 playerPosition, float deltaTime) {\n    age += deltaTime;\n    if (hit) {\n        // Wait a moment so main can read the hit (and play its sound), then disappear.\n        if (age - endAge > 0.5f) dead = true;\n        return;\n    }\n    if (stuck) {\n        if (age - endAge > ArrowPhysics::StuckSeconds) dead = true;\n        return;\n    }\n    if (age > ArrowPhysics::Lifetime) {\n        dead = true;\n        return;\n    }\n\n    const float speed = std::sqrt(velocity.x * velocity.x + velocity.y * velocity.y\n                                  + velocity.z * velocity.z);\n    const int steps = std::max(1, static_cast<int>(std::ceil(speed * deltaTime / StepLength)));\n    const float stepTime = deltaTime / static_cast<float>(steps);\n    for (int step = 0; step < steps; ++step) {\n        velocity.y -= ArrowPhysics::Gravity * stepTime;\n        const Vec3 next{position.x + velocity.x * stepTime, position.y + velocity.y * stepTime,\n                        position.z + velocity.z * stepTime};\n        const float dx = next.x - playerPosition.x;\n        const float dz = next.z - playerPosition.z;\n        if (dx * dx + dz * dz < PlayerRadius * PlayerRadius\n            && next.y > playerPosition.y - PlayerReach\n            && next.y < playerPosition.y + PlayerReach) {\n            position = next;\n            hit = true;\n            endAge = age;\n            pendingSounds.push_back(MobSound::BowHit);\n            return;\n        }\n        if (world.isSolidAtBlock(static_cast<int>(std::floor(next.x)),\n                                 static_cast<int>(std::floor(next.y)),\n                                 static_cast<int>(std::floor(next.z)))) {\n            stuck = true;   // stays where it is, pointing the way it flew\n            endAge = age;\n            pendingSounds.push_back(MobSound::BowHit);\n            return;\n        }\n        position = next;\n    }\n}\n\nbool Arrow::takeHit() {\n    if (!hit || hitTaken) return false;\n    hitTaken = true;\n    return true;\n}\n\nvoid Arrow::draw(GLuint shaderProgram) const {\n    const SkinModel* model = SkeletonModel::getArrow();\n    if (model == nullptr || hit) return;\n    const float horizontal = std::sqrt(velocity.x * velocity.x + velocity.z * velocity.z);\n    const float yaw = std::atan2(velocity.x, velocity.z) * RadToDeg;\n    const float pitch = std::atan2(velocity.y, horizontal) * RadToDeg;\n    std::array<float, 1> angles{};\n    // A positive body pitch tips the nose DOWN, so an arrow flying up gets a negative one.\n    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(),\n                0.0f, 0.0f, nullptr, nullptr, -pitch);\n}\n', 'Skeleton.hpp': '#pragma once\n\n#include "entities/core/Mob.hpp"\n#include "entities/mobs/hostile/skeleton/SkeletonModel.hpp"\n\n// SKELETON: a goal-based archer (MOBAI-FRAMEWORK). It hunts the player (16 blocks), walks\n// into bow range (15 blocks) and shoots an arrow about every 1.5 s while it can see you.\n// It burns in daylight like the zombie. Drops 0-2 bones and 0-2 arrows.\nclass Skeleton : public Mob {\npublic:\n    explicit Skeleton(Vec3 feetPosition);\n\n    MobType mobType() const override { return MobType::Skeleton; }\n\n    void draw(GLuint shaderProgram) const override;\n    void onHurt(bool died) override;\n    void updateSunExposure(const World& world, bool daytime, float deltaTime);\n\n    // The AI calls this to shoot; main collects the shot with takeShot() and spawns the Arrow.\n    void shootAt(Vec3 targetFeet);\n    bool takeShot(Vec3& origin, Vec3& velocity);\n\nprotected:\n    void afterPhysics(float deltaTime) override;\n\nprivate:\n    void registerGoals() override;\n\n    float walkPhase{0.0f};\n    float walkBlend{0.0f};\n    float animTime{0.0f};\n    float sayTimer{4.0f};\n    int lastStepIndex{0};\n    float sunCheckTimer{0.25f};\n    float sunExposureTime{0.0f};\n    bool shotPending{false};\n    Vec3 shotOrigin{0.0f, 0.0f, 0.0f};\n    Vec3 shotVelocity{0.0f, 0.0f, 0.0f};\n};\n', 'Skeleton.cpp': '#include "entities/mobs/hostile/skeleton/Skeleton.hpp"\n\n#include "entities/ai/goal/CommonGoals.hpp"\n#include "entities/ai/goal/target/TargetGoals.hpp"\n#include "entities/mobs/hostile/skeleton/Arrow.hpp"\n#include "Player.hpp"\n#include "World.hpp"\n\n#include <algorithm>\n#include <array>\n#include <cmath>\n#include <random>\n\nnamespace {\n\nconstexpr float ChaseSpeed = 3.6f;      // blocks/second at speed modifier 1.0\nconstexpr float WanderSpeed = 1.2f;\nconstexpr float StrollModifier = WanderSpeed / ChaseSpeed;\nconstexpr float FollowRange = 16.0f;    // vanilla value\nconstexpr float EyeHeight = 1.74f;\nconstexpr float JumpSpeed = 8.5f;\nconstexpr float TurnSpeed = 360.0f;\nconstexpr float AttackRadius = 15.0f;   // shoots from up to this far away\nconstexpr int ShotIntervalTicks = 30;   // AI ticks (20 per second) between two arrows\nconstexpr int SeenTicksBeforeStanding = 6;\nconstexpr float Pi = 3.14159265f;\n\nfloat randomRange(float low, float high) {\n    static std::mt19937 generator{std::random_device{}()};\n    return std::uniform_real_distribution<float>(low, high)(generator);\n}\n\n// Walk into range, then stand still and shoot while the player is in sight.\nclass BowAttackGoal : public Goal {\npublic:\n    explicit BowAttackGoal(Skeleton& owner) : mob(owner) {\n        setFlags(Flag::Move | Flag::Look);\n    }\n\n    bool canUse() override { return mob.hasTarget(); }\n    bool canContinueToUse() override { return mob.hasTarget(); }\n\n    void start() override {\n        mob.setAggressive(true);\n        shotCooldown = 20;\n        pathCooldown = 0;\n        seenTicks = 0;\n    }\n\n    void stop() override {\n        mob.setAggressive(false);\n        mob.navigation.stop();\n        seenTicks = 0;\n    }\n\n    bool requiresUpdateEveryTick() const override { return true; }\n\n    void tick() override {\n        if (!mob.hasTarget()) return;\n        const Vec3 target = mob.targetFeet();\n        mob.lookControl.setLookAt(target.x, target.y + Player::EyeHeight, target.z, 30.0f, 30.0f);\n\n        const float distanceSqr = AiMath::distanceSqr(mob.position, target);\n        const bool sees = mob.hasLineOfSightToPlayer();\n        seenTicks = sees ? seenTicks + 1 : 0;\n\n        const bool inRange = distanceSqr <= AttackRadius * AttackRadius;\n        if (inRange && seenTicks >= SeenTicksBeforeStanding) {\n            mob.navigation.stop();   // stands still: its body turns to face the player\n        } else if (--pathCooldown <= 0) {\n            pathCooldown = 6 + AiMath::randomInt(6);\n            mob.navigation.moveTo(target, 2, 1.0f);\n        }\n\n        shotCooldown = std::max(shotCooldown - 1, 0);\n        if (sees && inRange && shotCooldown <= 0) {\n            shotCooldown = ShotIntervalTicks + AiMath::randomInt(10);\n            mob.shootAt(target);\n        }\n    }\n\nprivate:\n    Skeleton& mob;\n    int shotCooldown{20};\n    int pathCooldown{0};\n    int seenTicks{0};\n};\n\n}\n\nSkeleton::Skeleton(Vec3 feetPosition)\n    : Mob(feetPosition, 0.6f, 1.99f, 20.0f) {\n    movementSpeed = ChaseSpeed;\n    followRange = FollowRange;\n    eyeHeight = EyeHeight;\n    jumpSpeed = JumpSpeed;\n    turnSpeed = TurnSpeed;\n    sayTimer = randomRange(2.0f, 7.0f);\n    registerGoals();\n}\n\n// The skeleton\'s brain (lower number = more important).\nvoid Skeleton::registerGoals() {\n    goalSelector.add<BowAttackGoal>(4, *this);\n    goalSelector.add<RandomStrollGoal>(5, *this, StrollModifier);\n    goalSelector.add<LookAtPlayerGoal>(6, *this, 8.0f);\n    goalSelector.add<RandomLookAroundGoal>(6, *this);\n\n    targetSelector.add<HurtByTargetGoal>(1, *this);\n    targetSelector.add<NearestAttackablePlayerGoal>(2, *this, true);\n}\n\nvoid Skeleton::shootAt(Vec3 targetFeet) {\n    // From just in front of the face, aimed at the player\'s chest with the arc worked out.\n    const float yawRadians = yaw / 57.29577951f;\n    const Vec3 eye = eyePosition();\n    shotOrigin = {eye.x + std::sin(yawRadians) * 0.5f, eye.y - 0.15f,\n                  eye.z + std::cos(yawRadians) * 0.5f};\n    const float dx = targetFeet.x - shotOrigin.x;\n    const float dy = targetFeet.y + 1.2f - shotOrigin.y;\n    const float dz = targetFeet.z - shotOrigin.z;\n    const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);\n    const float flightTime = std::max(0.12f, distance / ArrowPhysics::Speed);\n    const float spread = 0.035f * ArrowPhysics::Speed;   // a little inaccuracy\n    shotVelocity = {dx / flightTime + randomRange(-spread, spread),\n                    dy / flightTime + 0.5f * ArrowPhysics::Gravity * flightTime\n                        + randomRange(-spread, spread),\n                    dz / flightTime + randomRange(-spread, spread)};\n    shotPending = true;\n    pendingSounds.push_back(MobSound::BowShoot);\n}\n\nbool Skeleton::takeShot(Vec3& origin, Vec3& velocityOut) {\n    if (!shotPending) return false;\n    shotPending = false;\n    origin = shotOrigin;\n    velocityOut = shotVelocity;\n    return true;\n}\n\nvoid Skeleton::onHurt(bool died) {\n    pendingSounds.push_back(died ? MobSound::SkeletonDeath : MobSound::SkeletonHurt);\n    if (died) {\n        static std::mt19937 lootRandom{std::random_device{}()};\n        const int bones = std::uniform_int_distribution<int>(0, 2)(lootRandom);\n        const int arrows = std::uniform_int_distribution<int>(0, 2)(lootRandom);\n        if (bones > 0) {\n            pendingDrops.push_back({Block::Air, bones, ToolType::None, 0, CraftItem::Bone});\n        }\n        if (arrows > 0) {\n            pendingDrops.push_back({Block::Air, arrows, ToolType::None, 0, CraftItem::Arrow});\n        }\n    }\n}\n\n// Same as the zombie: standing in the open sky in daylight burns 2 hit points every 0.5 s.\nvoid Skeleton::updateSunExposure(const World& world, bool daytime, float deltaTime) {\n    if (!daytime || dying || dead) {\n        sunCheckTimer = 0.25f;\n        sunExposureTime = 0.0f;\n        return;\n    }\n    sunCheckTimer -= deltaTime;\n    if (sunCheckTimer > 0.0f) return;\n    constexpr float ExposureCheckInterval = 0.25f;\n    sunCheckTimer = ExposureCheckInterval;\n\n    const int blockX = static_cast<int>(std::floor(position.x));\n    const int blockZ = static_cast<int>(std::floor(position.z));\n    const int firstBlockY = static_cast<int>(std::floor(position.y + height));\n    bool exposedToSun = world.isChunkLoadedAt(blockX, blockZ);\n    for (int y = firstBlockY; exposedToSun && y < Chunk::Height; ++y) {\n        Block block = Block::Air;\n        if (!world.tryGetBlockAtWorld(blockX, y, blockZ, block) || block != Block::Air) {\n            exposedToSun = false;\n        }\n    }\n    if (!exposedToSun) {\n        sunExposureTime = 0.0f;\n        return;\n    }\n    sunExposureTime += ExposureCheckInterval;\n    constexpr float SunDamageInterval = 0.5f;\n    while (sunExposureTime >= SunDamageInterval) {\n        sunExposureTime -= SunDamageInterval;\n        hurt(2.0f, {0.0f, 0.0f, 0.0f});\n        if (dying) {\n            sunExposureTime = 0.0f;\n            break;\n        }\n    }\n}\n\nvoid Skeleton::afterPhysics(float deltaTime) {\n    const bool moving = isMoving();\n    animTime += deltaTime;\n    walkBlend += ((moving ? 1.0f : 0.0f) - walkBlend) * std::min(1.0f, 10.0f * deltaTime);\n    walkPhase += (moving ? moveSpeed : 0.0f) * deltaTime * 4.0f;\n\n    const int stepIndex = static_cast<int>(walkPhase / Pi);\n    if (stepIndex != lastStepIndex) {\n        lastStepIndex = stepIndex;\n        if (grounded && moving) pendingSounds.push_back(MobSound::SkeletonStep);\n    }\n\n    sayTimer -= deltaTime;\n    if (sayTimer <= 0.0f) {\n        pendingSounds.push_back(MobSound::SkeletonSay);\n        sayTimer = hasTarget() ? randomRange(3.0f, 6.0f) : randomRange(5.0f, 14.0f);\n    }\n}\n\nvoid Skeleton::draw(GLuint shaderProgram) const {\n    const SkinModel* model = SkeletonModel::get();\n    if (model == nullptr) return;\n\n    std::array<float, SkeletonModel::PartCount> angles{};\n    std::array<float, SkeletonModel::PartCount> yawAngles{};\n    const float blend = dying ? 0.0f : walkBlend;\n    const float swing = std::sin(walkPhase) * 50.0f * blend;\n    angles[SkeletonModel::RightLeg] = swing;\n    angles[SkeletonModel::LeftLeg] = -swing;\n\n    const float pitch = dying ? 0.0f : modelHeadPitch();\n    if (isAggressive() && hasTarget() && !dying) {\n        // Holding the bow up: both arms point where the head looks.\n        angles[SkeletonModel::RightArm] = -90.0f + pitch;\n        angles[SkeletonModel::LeftArm] = -90.0f + pitch;\n        yawAngles[SkeletonModel::RightArm] = 8.0f;    // toward the middle, like holding a bow\n        yawAngles[SkeletonModel::LeftArm] = -8.0f;\n    } else {\n        angles[SkeletonModel::RightArm] = -swing * 0.8f + std::sin(animTime * 1.6f) * 2.0f;\n        angles[SkeletonModel::LeftArm] = swing * 0.8f - std::sin(animTime * 1.6f) * 2.0f;\n    }\n    angles[SkeletonModel::Head] = pitch;\n    yawAngles[SkeletonModel::Head] = dying ? 0.0f : relativeHeadYaw();\n\n    const float progress = deathProgress();\n    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));\n    const float roll = -90.0f * fall;\n    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress)\n                              : hurtTimer / Entity::HurtDuration;\n    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,\n                yawAngles.data(), nullptr);\n}\n'}


def find_root():
    here = Path(__file__).resolve().parent
    for c in (Path.cwd(), here, here.parent):
        if (c / "src" / "main.cpp").exists() and (c / "src" / "Inventory.hpp").exists():
            return c
    sys.exit("src/main.cpp not found - run from the project root.")


def locate(root, name, preferred):
    for rel in preferred:
        if (root / rel).exists():
            return root / rel
    hits = [h for h in root.rglob(name) if "build" not in h.parts and ".git" not in h.parts]
    if len(hits) == 1:
        return hits[0]
    sys.exit(f"{name}: cannot find it ({len(hits)} candidates) - nothing changed.")


def once(t, anchor, label):
    n = t.count(anchor)
    if n != 1:
        raise ValueError(f"{label}: anchor found {n} times (expected 1): {anchor[:90]!r}")


def after(t, anchor, addition, label):
    once(t, anchor, label)
    return t.replace(anchor, anchor + addition, 1)


def before(t, anchor, addition, label):
    once(t, anchor, label)
    return t.replace(anchor, addition + anchor, 1)


def replace_once(t, old, new, label):
    once(t, old, label)
    return t.replace(old, new, 1)


def duplicate_block(text, pattern, old, new, label):
    matches = list(re.finditer(pattern, text, re.M))
    if len(matches) != 1:
        raise ValueError(f"{label}: block found {len(matches)} times (expected 1)")
    start = matches[0].start()
    i = text.index("{", start)
    depth = 0
    while True:
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                break
        i += 1
    end = i + 1
    return text[:end] + "\n" + text[start:end].replace(old, new) + "   // " + MARK + text[end:]


# ---------------------------------------------------------------- items
def t_inventory_hpp(t):
    start = t.index("enum class CraftItem")
    m = re.search(r"\n    Count = (\d+)\n\};", t[start:])
    if m is None:
        raise ValueError("Inventory.hpp: 'Count = N' at the end of CraftItem not found")
    number = int(m.group(1))
    lines = "".join(f"\n    {name} = {number + i},   // {MARK}" for i, (name, _, _) in enumerate(ITEMS))
    at, end = start + m.start(), start + m.end()
    return t[:at] + lines + f"\n    Count = {number + len(ITEMS)}\n}};" + t[end:]


def t_inventory_cpp(t):
    a = '    case CraftItem::SweetBerries: return "Sweet Berries";\n'
    return after(t, a, "".join(f'    case CraftItem::{n}: return "{d}";   // {MARK}\n' for n, d, _ in ITEMS),
                 "Inventory.cpp")


def t_atlas_hpp(t):
    m = re.search(r"enum class UiTextureTile[^{]*\{(.*?)\n\};", t, re.S)
    if m is None:
        raise ValueError("TextureAtlas.hpp: enum UiTextureTile not found")
    group = m.group(1)
    names = [x for x in re.sub(r"//[^\n]*", "", group).split(",") if x.strip()]
    STATE["ui_cells"] = len(names) + len(ITEMS)
    blanked = re.sub(r"//[^\n]*", lambda x: " " * len(x.group(0)), group)
    last = list(re.finditer(r"[A-Za-z_]\w*", blanked))[-1]
    if not re.match(r"\s*,", blanked[last.end():]):
        group = group[:last.end()] + "," + group[last.end():]
    add = "".join(f"    {n},   // {MARK}\n" for n, _, _ in ITEMS)
    return t[:m.start(1)] + group + "\n" + add.rstrip("\n") + t[m.end(1):]


def t_layout(t):
    m = re.search(r"constexpr int UiRows = (\d+);", t)
    if m is None:
        raise ValueError("TextureAtlasLayout.hpp: UiRows not found")
    if "ui_cells" not in STATE:   # TextureAtlas.hpp was patched by an earlier run: count its enum now
        atlas = locate(STATE["root"], "TextureAtlas.hpp", ["src/TextureAtlas.hpp"]).read_text(encoding="utf-8")
        em = re.search(r"enum class UiTextureTile[^{]*\{(.*?)\n\};", atlas, re.S)
        STATE["ui_cells"] = len([x for x in re.sub(r"//[^\n]*", "", em.group(1)).split(",") if x.strip()])
    need = math.ceil(STATE["ui_cells"] / 6)
    if int(m.group(1)) < need:
        t = t.replace(m.group(0), f"constexpr int UiRows = {need};   // {MARK} (was {m.group(1)})", 1)
    return t


def t_atlas_cpp(t):
    b = "    return true;\n}\n\n} // namespace"
    once(t, b, "end of patchUiAtlas")
    ui = f"    // {MARK}: bone and arrow icons, by enum index. A missing file only blanks its tile.\n"
    ui += ("    struct SkeletonIcon {\n        int tile;\n        const char* file;\n    };\n"
           "    const SkeletonIcon skeletonIcons[] = {\n")
    for n, _, icon in ITEMS:
        ui += f'        {{static_cast<int>(UiTextureTile::{n}), "{icon.split("/", 1)[1]}"}},\n'
    ui += ("    };\n    for (const SkeletonIcon& entry : skeletonIcons) {\n"
           "        LoadedImage icon;\n"
           "        const std::filesystem::path iconPath = directory / \"items\" / entry.file;\n"
           "        if (!loadPngRgba(iconPath.string(), icon)\n"
           "            || !copyAtlasTile(atlas, icon, entry.tile, TextureAtlasLayout::UiTileSize,\n"
           "                              TextureAtlasLayout::UiPadding,\n"
           "                              TextureAtlasLayout::UiColumns)) {\n"
           "            std::cerr << \"Could not add item texture '\" << iconPath << \"'\\n\";\n"
           "        }\n    }\n")
    return t.replace(b, ui + b, 1)


def t_dropped_cpp(t):
    a = "    case CraftItem::SweetBerries: return static_cast<int>(UiTextureTile::SweetBerries);\n"
    return after(t, a, "".join(
        f"    case CraftItem::{n}: return static_cast<int>(UiTextureTile::{n});   // {MARK}\n"
        for n, _, _ in ITEMS), "DroppedItems.cpp")


def t_hand(t):
    a = "            case CraftItem::SweetBerries: return static_cast<int>(UiTextureTile::SweetBerries);\n"
    return after(t, a, "".join(
        f"            case CraftItem::{n}: return static_cast<int>(UiTextureTile::{n});   // {MARK}\n"
        for n, _, _ in ITEMS), "HandRenderer.hpp")


def t_inventory_ui(t):
    for n, _, _ in ITEMS:
        t = duplicate_block(t, r"^[ \t]*if \(item == CraftItem::SweetBerries\) \{", "SweetBerries", n,
                            "InventoryUI.cpp")
    return t


# ---------------------------------------------------------------- mob types and sounds
def t_entity_hpp(t):
    m = re.search(r"enum class MobType\s*(?::\s*[\w:]+\s*)?\{(.*?)\n\};", t, re.S)
    if m is None:
        raise ValueError("Entity.hpp: enum MobType not found")
    body = m.group(1)
    if not re.search(r"\n\s*Unknown\b", body):
        raise ValueError("Entity.hpp: MobType has no 'Unknown' entry")
    body = re.sub(r"\n(\s*)Unknown\b",
                  lambda x: f"\n    Skeleton,   // {MARK}\n    Arrow,\n{x.group(1)}Unknown", body, count=1)
    return t[:m.start(1)] + body + t[m.end(1):]


def t_mobsound_hpp(t):
    return replace_once(
        t, "    Count\n};",
        f"    SkeletonSay,   // {MARK}\n    SkeletonHurt,\n    SkeletonDeath,\n    SkeletonStep,\n"
        "    BowShoot,\n    BowHit,\n    Count\n};", "MobSound.hpp")


def t_sound_cpp(t):
    t = replace_once(
        t, "    case MobSound::Count: break;\n",
        f"    case MobSound::SkeletonSay: return 0.9f;   // {MARK}\n"
        "    case MobSound::SkeletonHurt: return 1.0f;\n"
        "    case MobSound::SkeletonDeath: return 1.0f;\n"
        "    case MobSound::SkeletonStep: return 0.4f;\n"
        "    case MobSound::BowShoot: return 0.9f;\n"
        "    case MobSound::BowHit: return 0.8f;\n"
        "    case MobSound::Count: break;\n", "mobBaseGain")
    a = '        {MobSound::FrogTongue, "entities/frog", numberedNames("tongue", 2)},\n'
    return after(
        t, a,
        f'        {{MobSound::SkeletonSay, "entities/skeleton", numberedNames("say", 3)}},   // {MARK}\n'
        '        {MobSound::SkeletonHurt, "entities/skeleton", numberedNames("hurt", 4)},\n'
        '        {MobSound::SkeletonDeath, "entities/skeleton", {"death.ogg"}},\n'
        '        {MobSound::SkeletonStep, "entities/skeleton", numberedNames("step", 4)},\n'
        '        {MobSound::BowShoot, "entities/bow", {"bow.ogg"}},\n'
        '        {MobSound::BowHit, "entities/bow", numberedNames("bowhit", 4)},\n', "mob sound sources")


# ---------------------------------------------------------------- main.cpp
SPAWN_BLOCK = '''        // SKELETON: natural spawn at night (like the zombie), up to 5, in packs of 1-3.
        static float skeletonSpawnTimer = 15.0f;
        skeletonSpawnTimer -= deltaTime;
        if (dayNight.isNight() && skeletonSpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextSkeletonSpawnDelay(10.0f, 18.0f);
            skeletonSpawnTimer = nextSkeletonSpawnDelay(naturalMobSpawnRandom);
            constexpr int MaximumNaturalSkeletons = 5;
            int skeletonCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Skeleton) ++skeletonCount;
            }
            if (skeletonCount < MaximumNaturalSkeletons) {
                std::uniform_real_distribution<float> angleDistribution(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> distanceDistribution(16.0f, 32.0f);
                const Vec3 playerPosition = player.position();
                for (int attempt = 0; attempt < 20; ++attempt) {
                    const float angle = angleDistribution(naturalMobSpawnRandom);
                    const float distance = distanceDistribution(naturalMobSpawnRandom);
                    const int x = static_cast<int>(std::floor(
                        playerPosition.x + std::cos(angle) * distance));
                    const int z = static_cast<int>(std::floor(
                        playerPosition.z + std::sin(angle) * distance));
                    if (!world.isChunkLoadedAt(x, z)) continue;
                    const int surface = world.terrainHeightAt(x, z);
                    Block ground = Block::Air;
                    Block lowerSpace = Block::Air;
                    Block upperSpace = Block::Air;
                    if (!world.tryGetBlockAtWorld(x, surface, z, ground)
                        || ground == Block::Air || ground == Block::Glass
                        || ground == Block::Cactus || isWaterBlock(ground)
                        || !world.tryGetBlockAtWorld(x, surface + 1, z, lowerSpace)
                        || (lowerSpace != Block::Air && lowerSpace != Block::SnowLayer)
                        || !world.tryGetBlockAtWorld(x, surface + 2, z, upperSpace)
                        || upperSpace != Block::Air) {
                        continue;
                    }
                    bool crowded = false;
                    for (const auto& entity : entityManager.entities()) {
                        const float dx = entity->position.x - (static_cast<float>(x) + 0.5f);
                        const float dz = entity->position.z - (static_cast<float>(z) + 0.5f);
                        if (dx * dx + dz * dz < 64.0f) {
                            crowded = true;
                            break;
                        }
                    }
                    if (crowded) continue;
                    const int groupSize = std::min(
                        std::uniform_int_distribution<int>(1, 3)(naturalMobSpawnRandom),
                        MaximumNaturalSkeletons - skeletonCount);
                    const int spawned = spawnHostilePackAt(
                        x, z, groupSize, [](Vec3 position) {
                            return std::make_unique<Skeleton>(position);
                        });
                    skeletonCount += spawned;
                    if (spawned > 0) break;
                }
            }
        }
'''

ARROW_BLOCK = '''        // SKELETON: skeletons shoot arrows; an arrow that reaches the player hurts (3).
        {
            struct ArrowLaunch {
                Vec3 origin;
                Vec3 velocity;
            };
            std::vector<ArrowLaunch> arrowLaunches;   // spawned after the loop: it must not
                                                      // change the list while we walk it
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Skeleton) {
                    Vec3 origin{0.0f, 0.0f, 0.0f};
                    Vec3 velocity{0.0f, 0.0f, 0.0f};
                    if (static_cast<Skeleton*>(entity.get())->takeShot(origin, velocity)) {
                        arrowLaunches.push_back({origin, velocity});
                    }
                } else if (entity->mobType() == MobType::Arrow
                           && static_cast<Arrow*>(entity.get())->takeHit()) {
                    hurtPlayerFrom(entity->position, 3.0f, 1.5f);
                }
            }
            for (const ArrowLaunch& launch : arrowLaunches) {
                entityManager.spawn(std::make_unique<Arrow>(launch.origin, launch.velocity));
            }
        }
'''

KEY_BLOCK = '''        // SKELETON: ; (semicolon) puts a skeleton where you look.
        {
            static bool spawnSkeletonKeyWasDown = false;
            const bool spawnSkeletonKeyDown = glfwGetKey(window, GLFW_KEY_SEMICOLON) == GLFW_PRESS;
            if (spawnSkeletonKeyDown && !spawnSkeletonKeyWasDown && hasTarget
                && !inventoryOpen && !craftingOpen) {
                entityManager.spawn(std::make_unique<Skeleton>(spawnPoint()));
            }
            spawnSkeletonKeyWasDown = spawnSkeletonKeyDown;
        }
'''


def t_main(t):
    t = after(t, '#include "entities/mobs/hostile/zombie/ZombieModel.hpp"\n',
              f'#include "entities/mobs/hostile/skeleton/Arrow.hpp"   // {MARK}\n'
              '#include "entities/mobs/hostile/skeleton/Skeleton.hpp"\n', "include")
    t = after(t, '    if (!ZombieModel::initialize()) std::cerr << "Zombie model unavailable\\n";\n',
              f'    if (!SkeletonModel::initialize()) std::cerr << "Skeleton model unavailable\\n";   // {MARK}\n',
              "model init")
    t = after(t, "    ZombieModel::shutdown();\n", f"    SkeletonModel::shutdown();   // {MARK}\n", "model shutdown")
    t = replace_once(
        t,
        "                static_cast<Zombie*>(entity.get())->updateSunExposure(\n"
        "                    world, daytime, deltaTime);\n            }\n",
        "                static_cast<Zombie*>(entity.get())->updateSunExposure(\n"
        "                    world, daytime, deltaTime);\n"
        f"            }} else if (entity->mobType() == MobType::Skeleton) {{   // {MARK}\n"
        "                static_cast<Skeleton*>(entity.get())->updateSunExposure(\n"
        "                    world, daytime, deltaTime);\n            }\n", "sun exposure")
    t = before(t, "        spiderSpawnTimer -= deltaTime;\n", SPAWN_BLOCK, "spawn")
    t = before(t, "        beeSpawnTimer -= deltaTime;\n", ARROW_BLOCK, "arrows")
    # arrows are not targets for the player's weapons, thrown snowballs or sweep attacks
    old = "                if (entity->mobType() == MobType::LlamaSpit) continue;\n"
    if t.count(old) != 2:
        raise ValueError(f"main.cpp: LlamaSpit skip found {t.count(old)} times (expected 2)")
    t = t.replace(old, "                if (entity->mobType() == MobType::LlamaSpit\n"
                       f"                    || entity->mobType() == MobType::Arrow) continue;   // {MARK}\n")
    t = replace_once(
        t, "if (entity->dead || entity->dying || entity->mobType() == MobType::LlamaSpit) continue;",
        "if (entity->dead || entity->dying || entity->mobType() == MobType::LlamaSpit\n"
        f"                    || entity->mobType() == MobType::Arrow) continue;   // {MARK}", "melee pick")
    t = replace_once(
        t, "                        || victim->mobType() == MobType::LlamaSpit\n",
        "                        || victim->mobType() == MobType::LlamaSpit\n"
        f"                        || victim->mobType() == MobType::Arrow   // {MARK}\n", "sweep")
    t = replace_once(
        t, "                        if (kind != MobType::Zombie && kind != MobType::Spider\n"
           "                            && kind != MobType::Creeper) continue;\n",
        "                        if (kind != MobType::Zombie && kind != MobType::Spider\n"
        f"                            && kind != MobType::Creeper && kind != MobType::Skeleton) continue;   // {MARK}\n",
        "bed monsters")
    t = replace_once(
        t, "lastHitWasZombie = meleeTarget->mobType() == MobType::Zombie\n"
           "    || meleeTarget->mobType() == MobType::Creeper;",
        "lastHitWasZombie = meleeTarget->mobType() == MobType::Zombie\n"
        f"    || meleeTarget->mobType() == MobType::Skeleton   // {MARK}: 5 xp like the zombie\n"
        "    || meleeTarget->mobType() == MobType::Creeper;", "xp")
    t = after(t, "        spawnDrownedKeyWasDown = spawnDrownedKeyDown;\n", KEY_BLOCK, "test key")
    return t


FILES = [
    ("Entity.hpp", ["src/entities/core/Entity.hpp"], t_entity_hpp),
    ("MobSound.hpp", ["src/MobSound.hpp"], t_mobsound_hpp),
    ("SoundManager.cpp", ["src/SoundManager.cpp"], t_sound_cpp),
    ("Inventory.hpp", ["src/Inventory.hpp"], t_inventory_hpp),
    ("Inventory.cpp", ["src/Inventory.cpp"], t_inventory_cpp),
    ("TextureAtlas.hpp", ["src/TextureAtlas.hpp"], t_atlas_hpp),
    ("TextureAtlasLayout.hpp", ["src/TextureAtlasLayout.hpp"], t_layout),
    ("TextureAtlas.cpp", ["src/TextureAtlas.cpp"], t_atlas_cpp),
    ("DroppedItems.cpp", ["src/DroppedItems.cpp"], t_dropped_cpp),
    ("HandRenderer.hpp", ["src/HandRenderer.hpp"], t_hand),
    ("InventoryUI.cpp", ["src/InventoryUI.cpp"], t_inventory_ui),
    ("main.cpp", ["src/main.cpp"], t_main),
]


def main():
    root = find_root()
    STATE["root"] = root
    dry = "--dry-run" in sys.argv
    textures = root / "assets" / "textures"
    need = ["items/bone.png", "items/arrow.png", "entity/skeleton/skeleton.png", "entity/arrow/arrow.png"]
    missing = [p for p in need if not (textures / p).exists()]
    if missing:
        sys.exit(f"{MARK}: nothing changed. Missing textures: {missing}")
    for needed in ("src/entities/mobs/hostile/zombie/Zombie.hpp", "src/entities/ai/goal/CommonGoals.hpp",
                   "src/entities/ai/goal/target/TargetGoals.hpp"):
        if not (root / needed).exists():
            sys.exit(f"{MARK}: nothing changed. {needed} not found.")
    plan = []
    for name, pref, fn in FILES:
        path = locate(root, name, pref)
        old = path.read_text(encoding="utf-8")
        if MARK in old:
            print(f"  {path.relative_to(root)}: already patched")
            continue
        try:
            new = fn(old)
        except ValueError as error:
            sys.exit(f"{MARK}: nothing changed. {name}: {error}\nThe file was edited? Send it to me.")
        if new != old:
            plan.append((path, old, new))
    folder = root / "src/entities/mobs/hostile/skeleton"
    if not plan and folder.exists():
        print(f"{MARK}: already applied.")
        return
    if dry:
        print(f"{MARK}: dry run OK - {len(plan)} file(s) would be patched, {len(NEW_FILES)} created.")
        return
    folder.mkdir(parents=True, exist_ok=True)
    for name, content in NEW_FILES.items():
        (folder / name).write_text(content, encoding="utf-8")
        print(f"  src/entities/mobs/hostile/skeleton/{name}: written")
    for path, old, new in plan:
        backup = path.with_name(path.name + BACKUP)
        if not backup.exists():
            backup.write_text(old, encoding="utf-8")
        path.write_text(new, encoding="utf-8")
        print(f"  {path.relative_to(root)}: patched")
    print(f"{MARK}: done. Now: cbuild   (the new .cpp files are found by cmake by itself)")


main()
