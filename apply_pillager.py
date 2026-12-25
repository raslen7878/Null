#!/usr/bin/env python3
"""apply_pillager.py - يضيف المغير (Pillager) إلى Mini Voxel، بدون الكروسبو (مرحلة لاحقة).

ينشئ:
  src/entities/mobs/hostile/pillager/PillagerModel.hpp / .cpp   (موديل illager 64x64)
  src/entities/mobs/hostile/pillager/Pillager.hpp / .cpp         (الذكاء والرمي)
ويعدّل:
  Entity.hpp (نوع Pillager)، MobSound.hpp وSoundManager.cpp (أصوات المغير)،
  main.cpp (التحميل، رمي الأسهم، الخبرة، السرير، مفتاح الاختبار ' )،
  CMakeLists.txt (إن كانت الملفات مذكورة فيه واحدًا واحدًا).

الأصول المطلوبة (استخرجتها): assets/textures/entity/illager/pillager.png
                           assets/audio/entities/pillager/{idle1-4,hurt1-3,death1-2}.ogg

الاستخدام (من مجلد المشروع):
    python3 apply_pillager.py [مجلد المشروع] [--key=silverfish]
المغير يأخذ مفتاح كائن موجود (الافتراضي J مكان السيلفرفيش). الخيارات لـ --key:
    silverfish (J)   endermite (;)   mule (F7)   cavespider (F6)
يحفظ نسخة احتياطية .before_pillager لكل ملف يعدّله، ويمكن تشغيله مرتين بأمان.
"""
import shutil
import sys
from pathlib import Path

positional = [a for a in sys.argv[1:] if not a.startswith("--")]
options = {a.split("=", 1)[0]: a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--") and "=" in a}
root = Path(positional[0]) if positional else Path(".")
TAKE_KEY_OF = options.get("--key", "silverfish").lower()
src = root / "src"
if not src.is_dir():
    sys.exit(f"لم أجد مجلد src في {root.resolve()} - شغّل السكربت من مجلد المشروع.")


def insert_before_in_region(source, region_start, marker, addition, label):
    """يُدرج addition قبل أول marker بعد region_start (بدلًا من الاعتماد على ما يسبقه)."""
    start = source.find(region_start)
    if start < 0:
        sys.exit(f"فشل: لم أجد '{region_start}' ({label}). لم أعدّل شيئًا.")
    index = source.find(marker, start)
    if index < 0:
        sys.exit(f"فشل: لم أجد '{marker.strip()}' بعد '{region_start}' ({label}). لم أعدّل شيئًا.")
    return source[:index] + addition + source[index:]


def insert_before_last(source, marker, addition, label):
    index = source.rfind(marker)
    if index < 0:
        sys.exit(f"فشل: لم أجد '{marker.strip()}' ({label}). لم أعدّل شيئًا.")
    return source[:index] + addition + source[index:]


def find_file(name):
    """src/<name> أو أول ملف بهذا الاسم تحت src (بدون النسخ الاحتياطية)."""
    direct = src / name
    if direct.exists():
        return direct
    matches = [
        p
        for p in src.rglob(name)
        if "Decompiled" not in p.parts and not p.name.endswith("bak")
    ]
    if len(matches) == 1:
        return matches[0]
    if not matches:
        sys.exit(f"لم أجد الملف: {name} تحت {src}")
    sys.exit(f"وجدت أكثر من ملف باسم {name}: {[str(m) for m in matches]}")


def replace_once(source, old, new, label):
    count = source.count(old)
    if count != 1:
        sys.exit(f"فشل: المرساة '{label}' ظهرت {count} مرة (المتوقع 1). لم أعدّل شيئًا.")
    return source.replace(old, new, 1)


entity_path = find_file("Entity.hpp")
mobsound_path = find_file("MobSound.hpp")
sound_cpp_path = find_file("SoundManager.cpp")
main_path = find_file("main.cpp")

texts = {p: p.read_text(encoding="utf-8") for p in (entity_path, mobsound_path, sound_cpp_path, main_path)}
if "Pillager" in texts[entity_path] or "PILLAGER" in texts[main_path]:
    sys.exit("المغير مضاف من قبل. لا شيء لفعله.")

# --------------------------------------------------------------------------- Entity.hpp
texts[entity_path] = insert_before_last(
    texts[entity_path], "    Unknown\n};", "    Pillager, // PILLAGER\n", "MobType Unknown"
)

# --------------------------------------------------------------------------- MobSound.hpp
texts[mobsound_path] = insert_before_last(
    texts[mobsound_path],
    "    Count\n};",
    "    // PILLAGER\n    PillagerIdle,\n    PillagerHurt,\n    PillagerDeath,\n",
    "MobSound Count",
)

# --------------------------------------------------------------------------- SoundManager.cpp
texts[sound_cpp_path] = insert_before_in_region(
    texts[sound_cpp_path],
    "float mobBaseGain(MobSound sound) {",
    "    case MobSound::Count:",
    "    // PILLAGER\n"
    "    case MobSound::PillagerIdle: return 0.9f;\n"
    "    case MobSound::PillagerHurt: return 1.0f;\n"
    "    case MobSound::PillagerDeath: return 1.0f;\n",
    "mob gain table",
)
texts[sound_cpp_path] = replace_once(
    texts[sound_cpp_path],
    "    };\n    for (const Source& source : sources) {\n",
    "        // PILLAGER\n"
    '        {MobSound::PillagerIdle, "entities/pillager", numberedNames("idle", 4)},\n'
    '        {MobSound::PillagerHurt, "entities/pillager", numberedNames("hurt", 3)},\n'
    '        {MobSound::PillagerDeath, "entities/pillager", numberedNames("death", 2)},\n'
    "    };\n    for (const Source& source : sources) {\n",
    "mob sound sources",
)

# --------------------------------------------------------------------------- main.cpp
m = texts[main_path]
m = replace_once(
    m,
    '#include "entities/mobs/hostile/skeleton/Skeleton.hpp"\n',
    '#include "entities/mobs/hostile/skeleton/Skeleton.hpp"\n'
    '#include "entities/mobs/hostile/pillager/Pillager.hpp" // PILLAGER\n'
    '#include "entities/mobs/hostile/pillager/PillagerModel.hpp"\n',
    "Skeleton include",
)
m = replace_once(
    m,
    "    if (!SkeletonModel::initialize())\n"
    '        std::cerr << "Skeleton model unavailable\\n"; // SKELETON\n',
    "    if (!SkeletonModel::initialize())\n"
    '        std::cerr << "Skeleton model unavailable\\n"; // SKELETON\n'
    "    if (!PillagerModel::initialize())\n"
    '        std::cerr << "Pillager model unavailable\\n"; // PILLAGER\n',
    "SkeletonModel::initialize",
)
m = replace_once(
    m,
    "    SkeletonModel::shutdown(); // SKELETON\n",
    "    SkeletonModel::shutdown(); // SKELETON\n    PillagerModel::shutdown(); // PILLAGER\n",
    "SkeletonModel::shutdown",
)
# المغير يطلق سهمًا بنفس آلية الهيكل العظمي
m = replace_once(
    m,
    "                } else if (entity->mobType() == MobType::Arrow &&\n"
    "                           static_cast<Arrow*>(entity.get())->takeHit()) {\n",
    "                } else if (entity->mobType() == MobType::Pillager) { // PILLAGER\n"
    "                    Vec3 pillagerOrigin{0.0f, 0.0f, 0.0f};\n"
    "                    Vec3 pillagerVelocity{0.0f, 0.0f, 0.0f};\n"
    "                    if (static_cast<Pillager*>(entity.get())\n"
    "                            ->takeShot(pillagerOrigin, pillagerVelocity)) {\n"
    "                        arrowLaunches.push_back({pillagerOrigin, pillagerVelocity, false});\n"
    "                    }\n"
    "                } else if (entity->mobType() == MobType::Arrow &&\n"
    "                           static_cast<Arrow*>(entity.get())->takeHit()) {\n",
    "arrow launch loop",
)
# خبرة القتل (5 مثل الزومبي)
m = replace_once(
    m,
    "lastHitWasZombie = struck->mobType() == MobType::Zombie ||",
    "lastHitWasZombie = struck->mobType() == MobType::Pillager || // PILLAGER\n"
    "                               struck->mobType() == MobType::Zombie ||",
    "arrow kill xp",
)
m = replace_once(
    m,
    "meleeTarget->mobType() == MobType::Zombie ||",
    "meleeTarget->mobType() == MobType::Pillager || // PILLAGER\n"
    "                meleeTarget->mobType() == MobType::Zombie ||",
    "melee kill xp",
)
# السرير: لا نوم مع مغير قريب
m = replace_once(
    m,
    "kind != MobType::Skeleton)",
    "kind != MobType::Skeleton && kind != MobType::Pillager) // PILLAGER",
    "bed monster check",
)
# مفتاح الاختبار: ' (apostrophe) يضع مغيرًا أمامك
PILLAGER_KEY_BLOCK = (
    "        // PILLAGER: ' (apostrophe) puts a pillager where you look.\n"
    "        {\n"
    "            static bool spawnPillagerKeyWasDown = false;\n"
    "            const bool spawnPillagerKeyDown =\n"
    "                glfwGetKey(window, GLFW_KEY_APOSTROPHE) == GLFW_PRESS;\n"
    "            if (spawnPillagerKeyDown && !spawnPillagerKeyWasDown && hasTarget &&\n"
    "                !inventoryOpen && !craftingOpen && !signEditorOpen) {\n"
    "                entityManager.spawn(std::make_unique<Pillager>(spawnPoint()));\n"
    "            }\n"
    "            spawnPillagerKeyWasDown = spawnPillagerKeyDown;\n"
    "        }\n"
)


def insert_key_block(source):
    """يجرّب عدة نقاط إدراج؛ يرجع النص الجديد أو None إن لم يجد أيًا منها."""
    # 1) بعد كتلة مفتاح الهيكل العظمي (الشكل الأصلي)
    after_skeleton = "            spawnSkeletonKeyWasDown = spawnSkeletonKeyDown;\n        }\n"
    if source.count(after_skeleton) == 1:
        return source.replace(after_skeleton, after_skeleton + PILLAGER_KEY_BLOCK, 1)
    # 2) قبل تعليق كتلة الهيكل العظمي
    skeleton_comment = "        // SKELETON: ; (semicolon) puts a skeleton where you look.\n"
    if source.count(skeleton_comment) == 1:
        return source.replace(skeleton_comment, PILLAGER_KEY_BLOCK + skeleton_comment, 1)
    # 3) قبل بداية الكتلة التي تحوي GLFW_KEY_SEMICOLON (سطر "{" بمسافة 8)
    semicolon = source.find("GLFW_KEY_SEMICOLON")
    if semicolon >= 0:
        block_start = source.rfind("\n        {\n", 0, semicolon)
        if block_start >= 0:
            insert_at = block_start + 1
            return source[:insert_at] + PILLAGER_KEY_BLOCK + source[insert_at:]
    # 4) بعد سطر مفتاح الغريق (في المجال نفسه)
    after_drowned = "        spawnDrownedKeyWasDown = spawnDrownedKeyDown;\n"
    if source.count(after_drowned) == 1:
        return source.replace(after_drowned, after_drowned + PILLAGER_KEY_BLOCK, 1)
    return None


# المغير يأخذ مفتاح كائن موجود: نستبدل سطر إنشاء ذلك الكائن بالمغير.
KEY_TAKEOVERS = {
    "silverfish": ("entityManager.spawn(std::make_unique<Silverfish>(spawnPoint()));", "J"),
    "endermite": ("entityManager.spawn(std::make_unique<Endermite>(spawnPoint()));", ";"),
    "mule": ("entityManager.spawn(std::make_unique<Donkey>(spawnPoint(), false, true));", "F7"),
    "cavespider": ("entityManager.spawn(std::make_unique<Spider>(spawnPoint(), true));", "F6"),
}
key_message = ""
takeover = KEY_TAKEOVERS.get(TAKE_KEY_OF)
if takeover is None:
    sys.exit(f"--key غير معروف: {TAKE_KEY_OF}. الخيارات: {', '.join(KEY_TAKEOVERS)}")
spawn_line, key_name = takeover
if m.count(spawn_line) == 1:
    m = m.replace(spawn_line, "entityManager.spawn(std::make_unique<Pillager>(spawnPoint())); // PILLAGER", 1)
    key_message = f"مفتاح الاختبار: {key_name} يضع مغيرًا أمامك (بدل {TAKE_KEY_OF})"
else:
    key_inserted = insert_key_block(m)
    if key_inserted is not None:
        m = key_inserted
        key_message = "مفتاح الاختبار: ' (apostrophe) يضع مغيرًا أمامك"
    else:
        print("تنبيه: لم أجد مكانًا لمفتاح الاختبار في main.cpp؛ طبّقت الباقي.")
        print("ألصق هذا المقطع بجانب مفاتيح إنشاء الكائنات (حيث يوجد spawnPoint و hasTarget):")
        print(PILLAGER_KEY_BLOCK)
texts[main_path] = m

# --------------------------------------------------------------------------- الملفات الجديدة
folder = src / "entities" / "mobs" / "hostile" / "pillager"

MODEL_HPP = r"""#pragma once

#include "entities/render/SkinModel.hpp"

// PILLAGER: the illager model (64 x 64 skin, assets/textures/entity/illager/pillager.png).
// Same head, nose, body and legs as the villager; the arms are separate (they hold the
// crossbow, which is added later).
namespace PillagerModel {

enum Part { Head, Nose, Body, Jacket, RightArm, LeftArm, RightLeg, LeftLeg, PartCount };

// Call while the OpenGL context is current.
bool initialize();
void shutdown();
const SkinModel* get();

} // namespace PillagerModel
"""

MODEL_CPP = r"""#include "entities/mobs/hostile/pillager/PillagerModel.hpp"

#include <iostream>
#include <memory>
#include <vector>

namespace {

constexpr float PixelScale = 0.9375f / 16.0f; // same as ZombieModel / VillagerModel
constexpr const char* SkinPath = "assets/textures/entity/illager/pillager.png";

std::unique_ptr<SkinModel> pillagerModel;

// Skin pixels, Y up, the model faces +Z (see ModelPart.hpp). Vanilla IllagerModel values
// (Y down, faces -Z) converted like VillagerModel: y' = -y, z' = -z.
std::vector<ModelPart> pillagerParts() {
    std::vector<ModelPart> parts(PillagerModel::PartCount);

    // Head  texOffs(0, 0)  8x10x8
    parts[PillagerModel::Head] = {
        {0.0f, 24.0f, 0.0f}, {-4.0f, 0.0f, -4.0f}, {4.0f, 10.0f, 4.0f}, 0, 0};

    // Nose  texOffs(24, 0)  2x4x2, child of the head (same as the villager)
    parts[PillagerModel::Nose] = {
        {0.0f, 26.0f, 0.0f}, {-1.0f, -3.0f, 4.0f}, {1.0f, 1.0f, 6.0f}, 24, 0, 0.0f, false, 1.0f,
        PillagerModel::Head};

    // Body  texOffs(16, 20)  8x12x6
    parts[PillagerModel::Body] = {
        {0.0f, 12.0f, 0.0f}, {-4.0f, 0.0f, -3.0f}, {4.0f, 12.0f, 3.0f}, 16, 20};

    // Coat  texOffs(0, 38)  8x18x6, inflate 0.5: from the shoulders down to the knees
    parts[PillagerModel::Jacket] = {
        {0.0f, 12.0f, 0.0f}, {-4.0f, -6.0f, -3.0f}, {4.0f, 12.0f, 3.0f}, 0, 38, 0.5f};

    // Arms  texOffs(40, 46)  4x12x4 (vanilla mirrors the UV of the left one)
    parts[PillagerModel::RightArm] = {
        {-5.0f, 22.0f, 0.0f}, {-3.0f, -10.0f, -2.0f}, {1.0f, 2.0f, 2.0f}, 40, 46};
    parts[PillagerModel::LeftArm] = {
        {5.0f, 22.0f, 0.0f}, {-1.0f, -10.0f, -2.0f}, {3.0f, 2.0f, 2.0f}, 40, 46};

    // Legs  texOffs(0, 22)  4x12x4
    parts[PillagerModel::RightLeg] = {
        {-2.0f, 12.0f, 0.0f}, {-2.0f, -12.0f, -2.0f}, {2.0f, 0.0f, 2.0f}, 0, 22};
    parts[PillagerModel::LeftLeg] = {
        {2.0f, 12.0f, 0.0f}, {-2.0f, -12.0f, -2.0f}, {2.0f, 0.0f, 2.0f}, 0, 22};

    return parts;
}

} // namespace

namespace PillagerModel {

bool initialize() {
    shutdown();
    pillagerModel = std::make_unique<SkinModel>(SkinPath, pillagerParts(), PixelScale);
    if (!pillagerModel->isValid()) {
        std::cerr << "Could not load pillager skin '" << SkinPath << "'\n";
        pillagerModel.reset();
        return false;
    }
    return true;
}

void shutdown() {
    pillagerModel.reset();
}

const SkinModel* get() {
    return pillagerModel.get();
}

} // namespace PillagerModel
"""

PILLAGER_HPP = r"""#pragma once

#include "entities/core/Mob.hpp"
#include "entities/mobs/hostile/pillager/PillagerModel.hpp"

// PILLAGER: a goal-based ranged illager (MOBAI-FRAMEWORK). It hunts the player (32 blocks),
// walks to within 8 blocks, loads for 25 ticks, waits 1-2 s and shoots an arrow (the crossbow
// itself comes later; for now it shoots with empty hands). It does not burn in daylight.
class Pillager : public Mob {
  public:
    explicit Pillager(Vec3 feetPosition);

    MobType mobType() const override {
        return MobType::Pillager;
    }

    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;

    // The AI calls this to shoot; main collects the shot with takeShot() and spawns the Arrow.
    void shootAt(Vec3 targetFeet);
    bool takeShot(Vec3& origin, Vec3& velocity);

    // Set by the AI, read by draw() (and by the crossbow model later).
    int crossbowChargeTicks{0}; // 0..25 while loading
    bool crossbowCharged{false}; // loaded and waiting for the moment to fire

  protected:
    void afterPhysics(float deltaTime) override;

  private:
    void registerGoals() override;

    float walkPhase{0.0f};
    float walkBlend{0.0f};
    float animTime{0.0f};
    float sayTimer{4.0f};
    bool shotPending{false};
    Vec3 shotOrigin{0.0f, 0.0f, 0.0f};
    Vec3 shotVelocity{0.0f, 0.0f, 0.0f};
};
"""

PILLAGER_CPP = r"""#include "entities/mobs/hostile/pillager/Pillager.hpp"

#include "Player.hpp"
#include "World.hpp"
#include "entities/ai/goal/AttackGolemGoal.hpp"
#include "entities/ai/goal/CommonGoals.hpp"
#include "entities/ai/goal/target/TargetGoals.hpp"
#include "entities/mobs/hostile/skeleton/Arrow.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

// Vanilla attribute 0.35 is about 5 blocks/second here (zombie 0.23 -> 3.4, skeleton 0.25 -> 3.6).
constexpr float ChaseSpeed = 5.0f;
constexpr float WanderSpeed = 1.2f;
constexpr float StrollModifier = WanderSpeed / ChaseSpeed;
constexpr float FollowRange = 32.0f; // vanilla value
constexpr float EyeHeight = 1.62f;
constexpr float JumpSpeed = 8.5f;
constexpr float TurnSpeed = 360.0f;
constexpr float AttackRadius = 8.0f;  // RangedCrossbowAttackGoal(this, 1.0, 8.0F)
constexpr int ChargeTicks = 25;       // vanilla crossbow charge time
constexpr float Pi = 3.14159265f;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

// PILLAGER: port of Minecraft's RangedCrossbowAttackGoal. Walks into range, stops, loads for
// 25 ticks, waits 20-40 ticks and shoots while it can see the player.
class CrossbowAttackGoal : public Goal {
  public:
    explicit CrossbowAttackGoal(Pillager& owner) : mob(owner) {
        setFlags(Flag::Move | Flag::Look);
    }

    bool canUse() override {
        return mob.hasTarget();
    }
    bool canContinueToUse() override {
        return mob.hasTarget();
    }

    void start() override {
        mob.setAggressive(true);
        resetState();
        seeTime = 0;
        pathCooldown = 0;
    }

    void stop() override {
        mob.setAggressive(false);
        mob.navigation.stop();
        resetState();
        seeTime = 0;
    }

    bool requiresUpdateEveryTick() const override {
        return true;
    }

    void tick() override {
        if (!mob.hasTarget())
            return;
        const Vec3 target = mob.targetFeet();
        const float distanceSqr = AiMath::distanceSqr(mob.position, target);
        const bool sees = mob.hasLineOfSightToPlayer();
        if (sees != (seeTime > 0))
            seeTime = 0;
        seeTime += sees ? 1 : -1;
        mob.lookControl.setLookAt(target.x, target.y + Player::EyeHeight, target.z, 30.0f, 30.0f);

        // Keep walking while the target is too far or not seen yet (and nothing is loaded).
        const bool needsToMove =
            (distanceSqr > AttackRadius * AttackRadius || seeTime < 5) && attackDelay == 0;
        if (needsToMove) {
            if (--pathCooldown <= 0) {
                pathCooldown = 20 + AiMath::randomInt(20);
                // It runs while the crossbow is empty and walks at half speed while loading.
                mob.navigation.moveTo(target, 2, state == State::Uncharged ? 1.0f : 0.5f);
            }
        } else {
            pathCooldown = 0;
            mob.navigation.stop();
        }

        switch (state) {
        case State::Uncharged:
            if (!needsToMove) {
                state = State::Charging;
                chargeTicks = 0;
            }
            break;
        case State::Charging:
            ++chargeTicks;
            if (chargeTicks >= ChargeTicks) {
                state = State::Charged;
                attackDelay = 20 + AiMath::randomInt(20);
            }
            break;
        case State::Charged:
            if (--attackDelay <= 0)
                state = State::ReadyToAttack;
            break;
        case State::ReadyToAttack:
            if (sees) {
                mob.shootAt(target);
                resetState();
            }
            break;
        }
        mob.crossbowChargeTicks = state == State::Charging ? chargeTicks : 0;
        mob.crossbowCharged = state == State::Charged || state == State::ReadyToAttack;
    }

  private:
    enum class State { Uncharged, Charging, Charged, ReadyToAttack };

    void resetState() {
        state = State::Uncharged;
        chargeTicks = 0;
        attackDelay = 0;
        mob.crossbowChargeTicks = 0;
        mob.crossbowCharged = false;
    }

    Pillager& mob;
    State state{State::Uncharged};
    int chargeTicks{0};
    int attackDelay{0};
    int pathCooldown{0};
    int seeTime{0};
};

} // namespace

Pillager::Pillager(Vec3 feetPosition) : Mob(feetPosition, 0.6f, 1.95f, 24.0f) {
    movementSpeed = ChaseSpeed;
    followRange = FollowRange;
    eyeHeight = EyeHeight;
    jumpSpeed = JumpSpeed;
    turnSpeed = TurnSpeed;
    sayTimer = randomRange(2.0f, 7.0f);
    registerGoals();
}

// The pillager's brain (lower number = more important).
void Pillager::registerGoals() {
    goalSelector.add<CrossbowAttackGoal>(3, *this);
    goalSelector.add<AttackGolemGoal>( // GOLEM_COMBAT: shoots at golems
        4, *this, 1.0f, 3.0f, 12.0f, [this](Mob& golem) { shootAt(golem.position); });
    goalSelector.add<RandomStrollGoal>(5, *this, StrollModifier);
    goalSelector.add<LookAtPlayerGoal>(8, *this, 15.0f);
    goalSelector.add<RandomLookAroundGoal>(8, *this);

    targetSelector.add<HurtByTargetGoal>(1, *this)->setAlertOthers();
    targetSelector.add<NearestAttackablePlayerGoal>(2, *this, true);
}

void Pillager::shootAt(Vec3 targetFeet) {
    // From just in front of the face, aimed at the player's chest with the arc worked out.
    const float yawRadians = yaw / 57.29577951f;
    const Vec3 eye = eyePosition();
    shotOrigin = {eye.x + std::sin(yawRadians) * 0.5f, eye.y - 0.15f,
                  eye.z + std::cos(yawRadians) * 0.5f};
    const float dx = targetFeet.x - shotOrigin.x;
    const float dy = targetFeet.y + 1.2f - shotOrigin.y;
    const float dz = targetFeet.z - shotOrigin.z;
    const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);
    const float flightTime = std::max(0.12f, distance / ArrowPhysics::Speed);
    const float spread = 0.02f * ArrowPhysics::Speed; // a crossbow is more accurate than a bow
    shotVelocity = {dx / flightTime + randomRange(-spread, spread),
                    dy / flightTime + 0.5f * ArrowPhysics::Gravity * flightTime +
                        randomRange(-spread, spread),
                    dz / flightTime + randomRange(-spread, spread)};
    shotPending = true;
    pendingSounds.push_back(MobSound::BowShoot); // the crossbow sound comes with the crossbow
}

bool Pillager::takeShot(Vec3& origin, Vec3& velocityOut) {
    if (!shotPending)
        return false;
    shotPending = false;
    origin = shotOrigin;
    velocityOut = shotVelocity;
    return true;
}

void Pillager::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::PillagerDeath : MobSound::PillagerHurt);
}

void Pillager::afterPhysics(float deltaTime) {
    const bool moving = isMoving();
    animTime += deltaTime;
    walkBlend += ((moving ? 1.0f : 0.0f) - walkBlend) * std::min(1.0f, 10.0f * deltaTime);
    walkPhase += (moving ? moveSpeed : 0.0f) * deltaTime * 4.0f;

    sayTimer -= deltaTime;
    if (sayTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::PillagerIdle);
        sayTimer = hasTarget() ? randomRange(3.0f, 7.0f) : randomRange(6.0f, 16.0f);
    }
}

void Pillager::draw(GLuint shaderProgram) const {
    const SkinModel* model = PillagerModel::get();
    if (model == nullptr)
        return;

    std::array<float, PillagerModel::PartCount> angles{};
    std::array<float, PillagerModel::PartCount> yawAngles{};
    const float blend = dying ? 0.0f : walkBlend;
    const float swing = std::sin(walkPhase) * 45.0f * blend;
    angles[PillagerModel::RightLeg] = swing;
    angles[PillagerModel::LeftLeg] = -swing;

    const float pitch = dying ? 0.0f : modelHeadPitch();
    if (isAggressive() && hasTarget() && !dying) {
        // Crossbow hold pose (Minecraft AnimationUtils.animateCrossbowHold, yaw signs flipped
        // for our engine): both arms point where the head looks.
        angles[PillagerModel::RightArm] = -84.3f + pitch;
        angles[PillagerModel::LeftArm] = -86.0f + pitch;
        yawAngles[PillagerModel::RightArm] = 17.2f;
        yawAngles[PillagerModel::LeftArm] = -34.4f;
    } else {
        angles[PillagerModel::RightArm] = -swing * 0.8f + std::sin(animTime * 1.6f) * 2.0f;
        angles[PillagerModel::LeftArm] = swing * 0.8f - std::sin(animTime * 1.6f) * 2.0f;
    }
    angles[PillagerModel::Head] = pitch;
    yawAngles[PillagerModel::Head] = dying ? 0.0f : relativeHeadYaw();

    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                yawAngles.data(), nullptr);
}
"""

new_files = {
    folder / "PillagerModel.hpp": MODEL_HPP,
    folder / "PillagerModel.cpp": MODEL_CPP,
    folder / "Pillager.hpp": PILLAGER_HPP,
    folder / "Pillager.cpp": PILLAGER_CPP,
}
for path in new_files:
    if path.exists():
        sys.exit(f"{path} موجود من قبل. لم أعدّل شيئًا.")

# --------------------------------------------------------------------------- CMakeLists.txt
cmake_path = root / "CMakeLists.txt"
cmake_new_text = None
cmake_note = ""
if cmake_path.exists():
    cmake_text = cmake_path.read_text(encoding="utf-8")
    lines = cmake_text.split("\n")
    out = []
    changed = False
    for line in lines:
        out.append(line)
        if "skeleton/Skeleton.cpp" in line and "Model" not in line:
            out.append(line.replace("skeleton/Skeleton.cpp", "pillager/Pillager.cpp"))
            changed = True
        elif "skeleton/SkeletonModel.cpp" in line:
            out.append(line.replace("skeleton/SkeletonModel.cpp", "pillager/PillagerModel.cpp"))
            changed = True
    if changed:
        cmake_new_text = "\n".join(out)
    elif "GLOB" in cmake_text:
        cmake_note = "CMakeLists يستخدم GLOB: أعد تشغيل cmake ليلتقط الملفات الجديدة."
    else:
        cmake_note = (
            "تنبيه: لم أجد Skeleton.cpp في CMakeLists.txt؛ أضف يدويًا "
            "Pillager.cpp و PillagerModel.cpp من مجلد pillager."
        )
else:
    cmake_note = "لم أجد CMakeLists.txt في مجلد المشروع؛ أضف الملفين الجديدين يدويًا إن لزم."

# --------------------------------------------------------------------------- الكتابة
for path, new_text in texts.items():
    backup = path.with_name(path.name + ".before_pillager")
    if not backup.exists():
        shutil.copy2(path, backup)
    path.write_text(new_text, encoding="utf-8")
if cmake_new_text is not None:
    backup = cmake_path.with_name(cmake_path.name + ".before_pillager")
    if not backup.exists():
        shutil.copy2(cmake_path, backup)
    cmake_path.write_text(cmake_new_text, encoding="utf-8")

folder.mkdir(parents=True, exist_ok=True)
for path, content in new_files.items():
    path.write_text(content, encoding="utf-8")

print("تم: أضفت المغير (بدون الكروسبو).")
print(f"  ملفات جديدة في {folder}")
if key_message:
    print("  " + key_message)
if cmake_note:
    print("  " + cmake_note)
elif cmake_new_text is not None:
    print("  أضفت الملفين إلى CMakeLists.txt - أعد تشغيل cmake.")
