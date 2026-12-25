#!/usr/bin/env python3
"""REDSTONE_WITCH - الساحرة (Witch).

* ملفات جديدة: Witch.hpp/.cpp + WitchModel.hpp/.cpp (مجلد .../hostile/witch/ بجانب الهيكل العظمي)
* Entity.hpp: MobType::Witch
* الصوت: MobSound::Witch* من assets/audio/entities/witch (إن وُجد المجلد؛ وإلا بلا صوت)
* main.cpp: تحميل النموذج، رمي الجرعات (splash) نحو اللاعب، الظهور في المستنقع ليلاً (حتى 2)،
  الخبرة عند القتل، مفتاح ' (فاصلة عليا) لإظهار ساحرة أمامك، والساحرة محصّنة من جرعاتها
* المنطق مأخوذ من Witch.java: 26 قلب، ترمي (ضرر/بطء من بعيد/ضعف من قريب) كل 3 ثوانٍ من 10 بلوكات،
  وتشرب (شفاء/سرعة/مقاومة نار/تنفس) وتقف أثناء الشرب. (لا توجد جرعة سم في اللعبة بعد.)
يحتاج: apply_splash_potions.py مطبّقاً، و assets/textures/entity/witch/witch.png
التشغيل من جذر المشروع: python3 apply_witch.py [--dry-run]
"""
import re, sys, shutil
from pathlib import Path

MARK = "REDSTONE_WITCH"
DRY = "--dry-run" in sys.argv
ROOT = Path.cwd()
SRC = ROOT / "src"

NEW_FILES = {
    'Witch.hpp': '#pragma once\n\n#include "entities/core/Mob.hpp"\n#include "entities/mobs/hostile/witch/WitchModel.hpp"\n\n// REDSTONE_WITCH: lives in swamps. 26 hp. Throws splash potions (harming, slowness when you are\n// far, weakness when you are close) from up to 10 blocks every 3 s, and drinks potions to help\n// itself (healing when hurt, swiftness when you are far, fire resistance when burning, water\n// breathing in water). It does not move while it drinks. Port of Minecraft\'s Witch.\nclass Witch : public Mob {\n  public:\n    // main sets these every frame so the witch picks the vanilla potion.\n    static inline bool PlayerSlowed{false};\n    static inline bool PlayerWeakened{false};\n\n    explicit Witch(Vec3 feetPosition);\n\n    MobType mobType() const override {\n        return MobType::Witch;\n    }\n    void draw(GLuint shaderProgram) const override;\n    void onHurt(bool died) override;\n\n    // The attack goal calls this; main collects the potion with takeThrow() and launches it.\n    void throwPotionAt(Vec3 targetFeet);\n    bool takeThrow(Vec3& origin, Vec3& velocity, CraftItem& potion);\n    bool isDrinking() const {\n        return drinkTicks > 0;\n    }\n\n  protected:\n    void customAiStep() override;\n    void afterPhysics(float deltaTime) override;\n\n  private:\n    enum class Drink { None, WaterBreathing, FireResistance, Healing, Swiftness };\n\n    void registerGoals() override;\n    void finishDrinking();\n\n    Drink drinkKind{Drink::None};\n    int drinkTicks{0};\n    int speedTicks{0};\n    int fireResistTicks{0};\n    bool throwPending{false};\n    Vec3 throwOrigin{0.0f, 0.0f, 0.0f};\n    Vec3 throwVelocity{0.0f, 0.0f, 0.0f};\n    CraftItem throwItem{CraftItem::None};\n\n    float walkPhase{0.0f};\n    float walkBlend{0.0f};\n    float ageSeconds{0.0f};\n    float noseSpeed{0.0f};\n    float idleSoundTimer{6.0f};\n};\n',
    'Witch.cpp': '#include "entities/mobs/hostile/witch/Witch.hpp"\n\n#include "Player.hpp"\n#include "World.hpp"\n#include "entities/ai/goal/CommonGoals.hpp"\n#include "entities/ai/goal/target/TargetGoals.hpp"\n\n#include <algorithm>\n#include <array>\n#include <cmath>\n#include <random>\n\n// REDSTONE_WITCH\nnamespace {\n\nconstexpr float WalkSpeed = 3.6f; // blocks/second at speed modifier 1.0 (vanilla attribute 0.25)\nconstexpr float StrollModifier = 0.55f;\nconstexpr float FollowRange = 16.0f;\nconstexpr float EyeHeightValue = 1.62f;\nconstexpr float MaxHealthValue = 26.0f;\nconstexpr int DrinkDurationTicks = 32;       // vanilla: a potion takes 32 ticks to drink\nconstexpr float AttackRadius = 10.0f;        // vanilla RangedAttackGoal(1.0, 60, 10)\nconstexpr int AttackIntervalTicks = 60;\nconstexpr float Deg = 57.29577951f;\n\nstd::mt19937& randomEngine() {\n    static std::mt19937 generator{std::random_device{}()};\n    return generator;\n}\nfloat randomRange(float low, float high) {\n    return std::uniform_real_distribution<float>(low, high)(randomEngine());\n}\nfloat chance() {\n    return randomRange(0.0f, 1.0f);\n}\nfloat gaussian() {\n    return std::normal_distribution<float>(0.0f, 1.0f)(randomEngine());\n}\n\n// Port of vanilla RangedAttackGoal: walks to within 10 blocks (and sight), stands, throws.\nclass WitchAttackGoal : public Goal {\n  public:\n    explicit WitchAttackGoal(Witch& owner) : mob(owner) {\n        setFlags(Flag::Move | Flag::Look);\n    }\n\n    bool canUse() override {\n        return mob.hasTarget();\n    }\n    bool canContinueToUse() override {\n        return mob.hasTarget();\n    }\n    void stop() override {\n        mob.navigation.stop();\n        seeTime = 0;\n        attackTime = -1;\n    }\n    bool requiresUpdateEveryTick() const override {\n        return true;\n    }\n\n    void tick() override {\n        if (!mob.hasTarget())\n            return;\n        const Vec3 target = mob.targetFeet();\n        const float distanceSqr = AiMath::distanceSqr(mob.position, target);\n        const bool sees = mob.hasLineOfSightToPlayer();\n        seeTime = sees ? seeTime + 1 : 0;\n\n        if (distanceSqr > AttackRadius * AttackRadius || seeTime < 5) {\n            if (--pathCooldown <= 0) {\n                pathCooldown = 4 + AiMath::randomInt(4);\n                mob.navigation.moveTo(target, 2, 1.0f);\n            }\n        } else {\n            mob.navigation.stop();\n        }\n        mob.lookControl.setLookAt(target.x, target.y + Player::EyeHeight, target.z, 30.0f, 30.0f);\n\n        if (--attackTime == 0) {\n            if (!sees)\n                return;\n            if (mob.isDrinking()) { // finish the drink first\n                attackTime = 1;\n                return;\n            }\n            mob.throwPotionAt(target);\n            attackTime = AttackIntervalTicks;\n        } else if (attackTime < 0) {\n            attackTime = AttackIntervalTicks;\n        }\n    }\n\n  private:\n    Witch& mob;\n    int seeTime{0};\n    int attackTime{-1};\n    int pathCooldown{0};\n};\n\n} // namespace\n\nWitch::Witch(Vec3 feetPosition) : Mob(feetPosition, 0.6f, 1.95f, MaxHealthValue) {\n    movementSpeed = WalkSpeed;\n    followRange = FollowRange;\n    eyeHeight = EyeHeightValue;\n    noseSpeed = 0.01f * static_cast<float>(AiMath::randomInt(10));\n    idleSoundTimer = randomRange(4.0f, 12.0f);\n    registerGoals();\n}\n\nvoid Witch::registerGoals() {\n    goalSelector.add<FloatGoal>(1, *this);\n    goalSelector.add<WitchAttackGoal>(2, *this);\n    goalSelector.add<RandomStrollGoal>(3, *this, StrollModifier);\n    goalSelector.add<LookAtPlayerGoal>(4, *this, 8.0f);\n    goalSelector.add<RandomLookAroundGoal>(4, *this);\n\n    targetSelector.add<HurtByTargetGoal>(1, *this);\n    targetSelector.add<NearestAttackablePlayerGoal>(2, *this, true);\n}\n\n// ---- throwing -----------------------------------------------------------------------------\nvoid Witch::throwPotionAt(Vec3 targetFeet) {\n    const float dx0 = targetFeet.x - position.x;\n    const float dz0 = targetFeet.z - position.z;\n    const float horizontal = std::sqrt(dx0 * dx0 + dz0 * dz0);\n\n    // Vanilla choice: harming by default, slowness from afar, weakness up close (poison: there is\n    // no poison potion in this game yet).\n    CraftItem item = CraftItem::SplashHarmingPotion;\n    if (horizontal >= 8.0f && !PlayerSlowed) {\n        item = CraftItem::SplashSlownessPotion;\n    } else if (horizontal <= 3.0f && !PlayerWeakened && chance() < 0.25f) {\n        item = CraftItem::SplashWeaknessPotion;\n    }\n\n    // Starts a little in front of the body so it does not hit the witch itself.\n    const float ux = horizontal > 0.001f ? dx0 / horizontal : 0.0f;\n    const float uz = horizontal > 0.001f ? dz0 / horizontal : 1.0f;\n    throwOrigin = {position.x + ux * 0.9f, position.y + eyeHeight - 0.2f, position.z + uz * 0.9f};\n\n    const float xd = targetFeet.x - throwOrigin.x;\n    const float zd = targetFeet.z - throwOrigin.z;\n    const float yd = (targetFeet.y + Player::EyeHeight - 1.1f) - throwOrigin.y;\n    const float flat = std::sqrt(xd * xd + zd * zd);\n    float dirX = xd;\n    float dirY = yd + flat * 0.2f; // vanilla lobs it a bit higher the farther the target is\n    float dirZ = zd;\n    const float length = std::max(std::sqrt(dirX * dirX + dirY * dirY + dirZ * dirZ), 0.001f);\n    const float speed = horizontal <= 2.0f ? 9.0f : 15.0f; // vanilla 0.45 / 0.75 blocks per tick\n    const float noise = 1.2f;                              // vanilla inaccuracy 8\n    throwVelocity = {dirX / length * speed + gaussian() * noise,\n                     dirY / length * speed + gaussian() * noise,\n                     dirZ / length * speed + gaussian() * noise};\n    throwItem = item;\n    throwPending = true;\n/*SND_THROW*/\n}\n\nbool Witch::takeThrow(Vec3& origin, Vec3& velocityOut, CraftItem& potion) {\n    if (!throwPending)\n        return false;\n    throwPending = false;\n    origin = throwOrigin;\n    velocityOut = throwVelocity;\n    potion = throwItem;\n    return true;\n}\n\n// ---- drinking (vanilla Witch.aiStep) --------------------------------------------------------\nvoid Witch::customAiStep() {\n    Mob::customAiStep();\n    if (dying || dead)\n        return;\n\n    if (fireResistTicks > 0) {\n        --fireResistTicks;\n        burnTimer = 0.0f; // immune to fire\n    }\n    if (speedTicks > 0)\n        --speedTicks;\n\n    if (drinkTicks > 0) {\n        --drinkTicks;\n        if (drinkTicks > 0 && drinkTicks % 8 == 0) {\n/*SND_DRINK*/\n        }\n        if (drinkTicks == 0)\n            finishDrinking();\n    } else {\n        Drink pick = Drink::None;\n        if (isInWater() && chance() < 0.15f) {\n            pick = Drink::WaterBreathing;\n        } else if (burning() && fireResistTicks <= 0 && chance() < 0.15f) {\n            pick = Drink::FireResistance;\n        } else if (health < MaxHealthValue && chance() < 0.05f) {\n            pick = Drink::Healing;\n        } else if (hasTarget() && speedTicks <= 0 && chance() < 0.5f &&\n                   AiMath::distanceSqr(position, targetFeet()) > 121.0f) {\n            pick = Drink::Swiftness;\n        }\n        if (pick != Drink::None) {\n            drinkKind = pick;\n            drinkTicks = DrinkDurationTicks;\n/*SND_DRINK*/\n        }\n    }\n    // It stands still while drinking; swiftness makes it 20% faster.\n    movementSpeed = drinkTicks > 0 ? 0.0f : WalkSpeed * (speedTicks > 0 ? 1.2f : 1.0f);\n}\n\nvoid Witch::finishDrinking() {\n    switch (drinkKind) {\n    case Drink::Healing:\n        health = std::min(MaxHealthValue, health + 4.0f);\n        break;\n    case Drink::Swiftness:\n        speedTicks = 3600;\n        break;\n    case Drink::FireResistance:\n        fireResistTicks = 3600;\n        break;\n    default:\n        break; // water breathing: nothing to breathe here\n    }\n    drinkKind = Drink::None;\n}\n\nvoid Witch::onHurt(bool died) {\n/*SND_HURT*/\n    if (!died)\n        return;\n    drinkTicks = 0;\n    // A few of: glowstone dust, gunpowder, redstone, spider eye, sugar, glass bottle.\n    for (int roll = 0; roll < 3; ++roll) {\n        CraftItem item = CraftItem::GlowstoneDust;\n        int count = 1 + AiMath::randomInt(2);\n        switch (AiMath::randomInt(6)) {\n        case 0: item = CraftItem::GlowstoneDust; break;\n        case 1: item = CraftItem::Gunpowder; break;\n        case 2: item = CraftItem::RedstoneDust; count = 2 + AiMath::randomInt(4); break;\n        case 3: item = CraftItem::SpiderEye; break;\n        case 4: item = CraftItem::Sugar; break;\n        default: item = CraftItem::EmptyGlassBottle; break;\n        }\n        pendingDrops.push_back({Block::Air, count, ToolType::None, 0, item});\n    }\n}\n\nvoid Witch::afterPhysics(float deltaTime) {\n    ageSeconds += deltaTime;\n    const bool moving = isMoving();\n    walkBlend += ((moving ? 1.0f : 0.0f) - walkBlend) * std::min(1.0f, 10.0f * deltaTime);\n    walkPhase += (moving ? moveSpeed : 0.0f) * deltaTime * 4.0f;\n\n    idleSoundTimer -= deltaTime;\n    if (idleSoundTimer <= 0.0f) {\n/*SND_IDLE*/\n        idleSoundTimer = randomRange(6.0f, 18.0f);\n    }\n}\n\nvoid Witch::draw(GLuint shaderProgram) const {\n    const SkinModel* model = WitchModel::get();\n    if (model == nullptr)\n        return;\n\n    std::array<float, WitchModel::PartCount> angles{};\n    std::array<float, WitchModel::PartCount> yawAngles{};\n    std::array<float, WitchModel::PartCount> rolls{};\n    std::array<Vec3, WitchModel::PartCount> offsets{};\n\n    const float blend = dying ? 0.0f : walkBlend;\n    const float swing = std::sin(walkPhase) * 40.0f * blend;\n    angles[WitchModel::RightLeg] = swing;\n    angles[WitchModel::LeftLeg] = -swing;\n    // Folded arms, like the villager.\n    constexpr float ArmsTilt = -43.0f;\n    angles[WitchModel::Arms] = ArmsTilt;\n    angles[WitchModel::RightArm] = ArmsTilt;\n    angles[WitchModel::LeftArm] = ArmsTilt;\n\n    angles[WitchModel::Head] = dying ? 0.0f : modelHeadPitch();\n    yawAngles[WitchModel::Head] = dying ? 0.0f : relativeHeadYaw();\n\n    // The bent hat: small fixed tilts (vanilla values, Z signs flipped by the axis conversion).\n    angles[WitchModel::Hat2] = -3.0f;\n    rolls[WitchModel::Hat2] = -1.5f;\n    angles[WitchModel::Hat3] = -6.0f;\n    rolls[WitchModel::Hat3] = -3.0f;\n    angles[WitchModel::Hat4] = -12.0f;\n    rolls[WitchModel::Hat4] = -6.0f;\n\n    // The nose wiggles; it lifts while the witch drinks (vanilla).\n    const float ageTicks = ageSeconds * 20.0f;\n    angles[WitchModel::Nose] = std::sin(ageTicks * noseSpeed) * 4.5f;\n    rolls[WitchModel::Nose] = -std::cos(ageTicks * noseSpeed) * 2.5f;\n    if (drinkTicks > 0) {\n        offsets[WitchModel::Nose] = {0.0f, -3.0f, 1.5f};\n        angles[WitchModel::Nose] = -0.9f * Deg;\n        rolls[WitchModel::Nose] = 0.0f;\n    }\n\n    const float progress = deathProgress();\n    const float roll = -90.0f * std::sqrt(std::min(1.0f, progress * 1.6f));\n    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;\n    const Vec3 noOffset{0.0f, 0.0f, 0.0f};\n    const Vec3 unitScale{1.0f, 1.0f, 1.0f};\n    const Vec3 hurtTint{1.0f, 0.1f, 0.1f};\n    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,\n                yawAngles.data(), rolls.data(), 0.0f, noOffset, noOffset, unitScale, hurtTint,\n                offsets.data());\n}\n',
    'WitchModel.hpp': '#pragma once\n\n#include "entities/render/SkinModel.hpp"\n\n// REDSTONE_WITCH: the vanilla witch = the villager body + a big pointed hat and a mole on the nose.\nnamespace WitchModel {\n\nenum Part {\n    Head,\n    Nose,\n    Mole,\n    Hat,  // brim\n    Hat2,\n    Hat3,\n    Hat4,\n    Body,\n    Jacket,\n    Arms,\n    RightArm,\n    LeftArm,\n    RightLeg,\n    LeftLeg,\n    PartCount\n};\n\n// Call while the OpenGL context is current.\nbool initialize();\nvoid shutdown();\nconst SkinModel* get();\n\n} // namespace WitchModel\n',
    'WitchModel.cpp': '#include "entities/mobs/hostile/witch/WitchModel.hpp"\n\n#include "TextureAtlas.hpp"\n\n#include <iostream>\n#include <memory>\n#include <vector>\n\n// REDSTONE_WITCH\nnamespace {\n\nstd::unique_ptr<SkinModel> model;\nconstexpr float PixelScale = 0.9375f / 16.0f; // same as the villager\n\n// Skin pixels, Y up, the model faces +Z. Vanilla values (Y down, faces -Z) were converted with\n// y\' = -y, z\' = -z. Skin: 64 x 128 (assets/textures/entity/witch/witch.png).\nstd::vector<ModelPart> witchParts() {\n    std::vector<ModelPart> parts(WitchModel::PartCount);\n\n    parts[WitchModel::Head] = {{0.0f, 24.0f, 0.0f}, {-4.0f, 0.0f, -4.0f}, {4.0f, 10.0f, 4.0f}, 0, 0};\n    // villager nose (texOffs 24,0), child of the head\n    parts[WitchModel::Nose] = {{0.0f, 26.0f, 0.0f}, {-1.0f, -3.0f, 4.0f}, {1.0f, 1.0f, 6.0f},\n                               24, 0, 0.0f, false, 1.0f, WitchModel::Head};\n    // mole on the nose (texOffs 0,0, inflate -0.25)\n    parts[WitchModel::Mole] = {{0.0f, 28.0f, 0.0f}, {0.0f, -4.0f, 5.75f}, {1.0f, -3.0f, 6.75f},\n                               0, 0, -0.25f, false, 1.0f, WitchModel::Nose};\n\n    // The hat: four stacked pieces, each a child of the one below (their static tilt is set in\n    // Witch::draw). Pivots are the vanilla offsets added up and converted.\n    parts[WitchModel::Hat] = {{-5.0f, 34.03125f, 5.0f}, {0.0f, -2.0f, -10.0f}, {10.0f, 0.0f, 0.0f},\n                              0, 64, 0.0f, false, 1.0f, WitchModel::Head};\n    parts[WitchModel::Hat2] = {{-3.25f, 38.03125f, 3.0f}, {0.0f, -4.0f, -7.0f}, {7.0f, 0.0f, 0.0f},\n                               0, 76, 0.0f, false, 1.0f, WitchModel::Hat};\n    parts[WitchModel::Hat3] = {{-1.5f, 42.03125f, 1.0f}, {0.0f, -4.0f, -4.0f}, {4.0f, 0.0f, 0.0f},\n                               0, 87, 0.0f, false, 1.0f, WitchModel::Hat2};\n    parts[WitchModel::Hat4] = {{0.25f, 44.03125f, -1.0f}, {0.0f, -2.0f, -1.0f}, {1.0f, 0.0f, 0.0f},\n                               0, 95, 0.25f, false, 1.0f, WitchModel::Hat3};\n\n    parts[WitchModel::Body] = {{0.0f, 12.0f, 0.0f}, {-4.0f, 0.0f, -3.0f}, {4.0f, 12.0f, 3.0f}, 16, 20};\n    parts[WitchModel::Jacket] = {{0.0f, 12.0f, 0.0f}, {-4.0f, -8.0f, -3.0f}, {4.0f, 12.0f, 3.0f},\n                                 0, 38, 0.5f};\n    parts[WitchModel::Arms] = {{0.0f, 21.0f, 1.0f}, {-4.0f, -6.0f, -2.0f}, {4.0f, -2.0f, 2.0f}, 40, 38};\n    parts[WitchModel::RightArm] = {{0.0f, 21.0f, 1.0f}, {-8.0f, -6.0f, -2.0f}, {-4.0f, 2.0f, 2.0f}, 44, 22};\n    parts[WitchModel::LeftArm] = {{0.0f, 21.0f, 1.0f}, {4.0f, -6.0f, -2.0f}, {8.0f, 2.0f, 2.0f}, 44, 22};\n    parts[WitchModel::RightLeg] = {{-2.0f, 12.0f, 0.0f}, {-2.0f, -12.0f, -2.0f}, {2.0f, 0.0f, 2.0f}, 0, 22};\n    parts[WitchModel::LeftLeg] = {{2.0f, 12.0f, 0.0f}, {-2.0f, -12.0f, -2.0f}, {2.0f, 0.0f, 2.0f}, 0, 22};\n    return parts;\n}\n\n} // namespace\n\nnamespace WitchModel {\n\nbool initialize() {\n    const char* path = "assets/textures/entity/witch/witch.png";\n    model = std::make_unique<SkinModel>(path, witchParts(), PixelScale);\n    if (!model || !model->isValid()) {\n        std::cerr << "Could not create witch model from \'" << path << "\'\\n";\n        model.reset();\n        return false;\n    }\n    return true;\n}\n\nvoid shutdown() {\n    model.reset();\n}\n\nconst SkinModel* get() {\n    return model.get();\n}\n\n} // namespace WitchModel\n',
}



def stop(msg):
    print(f"{MARK}: nothing changed. {msg}")
    sys.exit(1)


def find(name, under="src"):
    hits = [p for p in (ROOT / under).rglob(name) if p.is_file() and ".before_" not in p.name]
    if len(hits) != 1:
        stop(f"file {name} found {len(hits)} times (expected 1). Run from the project root.")
    return hits[0]


main_p = find("main.cpp")
ent_p = find("Entity.hpp")
ms_p = find("MobSound.hpp")
sm_p = find("SoundManager.cpp")
inv_p = find("Inventory.hpp")
sk_h = find("Skeleton.hpp")
old = {p: p.read_text(encoding="utf-8") for p in (main_p, ent_p, ms_p, sm_p)}
new = dict(old)
notes = []

if MARK in old[main_p]:
    print(f"{MARK}: already applied.")
    sys.exit(0)
if "SplashHarmingPotion" not in inv_p.read_text(encoding="utf-8"):
    stop("run apply_splash_potions.py first (the witch throws splash potions).")

witch_dir = sk_h.parent.parent / "witch"
rel = witch_dir.relative_to(SRC).as_posix() + "/"
DEFAULT_REL = "entities/mobs/hostile/witch/"


def sub1(path, pattern, repl, what, flags=0, optional=False):
    t = new[path]
    ms = list(re.finditer(pattern, t, flags))
    if len(ms) != 1:
        if optional:
            notes.append(f"skipped (anchor '{what}' found {len(ms)} times).")
            return False
        stop(f"anchor '{what}' found {len(ms)} times in {path} (expected 1).")
    m = ms[0]
    new[path] = t[:m.start()] + (repl(m) if callable(repl) else repl) + t[m.end():]
    return True


# ------------------------------------------------------------ Entity.hpp
if not sub1(ent_p, r"(Minecart,[^\n]*\n)([ \t]*)Unknown",
            lambda m: f"{m.group(1)}{m.group(2)}Witch,    // {MARK}\n{m.group(2)}Unknown", "MobType Minecart/Unknown", optional=True):
    sub1(ent_p, r"\n([ \t]*)Unknown\b", lambda m: f"\n{m.group(1)}Witch, // {MARK}\n{m.group(1)}Unknown", "MobType Unknown")

# ------------------------------------------------------------ sounds
audio = ROOT / "assets/audio/entities/witch"
GROUPS = [("Idle", ("idle", "ambient"), "0.8f"), ("Hurt", ("hurt", "hit"), "0.9f"),
          ("Death", ("death",), "1.0f"), ("Drink", ("drink",), "0.8f"), ("Throw", ("throw",), "0.9f")]
sound_rows, sounds = [], {}
if audio.is_dir():
    names = sorted(p.name for p in audio.iterdir() if p.suffix == ".ogg")
    for key, prefixes, gain in GROUPS:
        found = [n for n in names if any(re.fullmatch(rf"{p}\d*\.ogg", n) for p in prefixes)]
        if found:
            sounds[key] = (found, gain)
            sound_rows.append(f'        {{MobSound::Witch{key}, "entities/witch", {{' +
                              ", ".join(f'"{n}"' for n in found) + "}},\n")
elif "--no-sound" not in sys.argv:
    stop("assets/audio/entities/witch not found. Copy the witch sounds first (mcassets.py, search 'witch', "
         "type s, into assets/audio/entities/witch), or run with --no-sound for a silent witch.")

if sounds:
    enum_lines = "".join(f"    Witch{k},\n" for k in sounds)
    sub1(ms_p, r"\n([ \t]*)Count\n\};", lambda m: f"\n    // {MARK}\n{enum_lines}{m.group(1)}Count\n}};", "MobSound enum Count")
    m = list(re.finditer(r"^([ \t]*)case MobSound::Count:[ \t]*(?:\n[ \t]*)?break;[ \t]*\n", new[sm_p], re.M))
    if len(m) != 1:
        stop("anchor 'gain table (case MobSound::Count)' not found exactly once in SoundManager.cpp")
    ind = m[0].group(1)
    block = f"{ind}// {MARK}\n" + "".join(f"{ind}case MobSound::Witch{k}: return {g};\n" for k, (_, g) in sounds.items())
    new[sm_p] = new[sm_p][:m[0].start()] + block + new[sm_p][m[0].start():]
    rows = f"        // {MARK}\n" + "".join(sound_rows)
    if not sub1(sm_p, r"[ \t]*\{MobSound::VillagerHaggle,[^\n]*\},\n", lambda m: m.group(0) + rows,
                "loader row VillagerHaggle", optional=True):
        sub1(sm_p, r"[ \t]*\{MobSound::EndermanTeleport,[^\n]*\},\n", lambda m: m.group(0) + rows, "loader row EndermanTeleport")


def snd(key, indent="    "):
    return f"{indent}pendingSounds.push_back(MobSound::Witch{key});" if key in sounds else ""


# ------------------------------------------------------------ new files
out_files = {}
for n, t in NEW_FILES.items():
    t = t.replace(DEFAULT_REL, rel)
    for marker, key in (("/*SND_THROW*/", "Throw"), ("/*SND_DRINK*/", "Drink"),
                        ("/*SND_HURT*/", "Hurt"), ("/*SND_IDLE*/", "Idle")):
        t = t.replace(marker, snd(key, "        "))
    out_files[witch_dir / n] = t

# ------------------------------------------------------------ main.cpp
sub1(main_p, r"(#include \"entities/mobs/hostile/skeleton/Skeleton\.hpp\"[^\n]*\n)",
     lambda m: m.group(1) + f'#include "{rel}Witch.hpp" // {MARK}\n'
     + ('#include "biomes/Biome.hpp" // REDSTONE_WITCH\n' if "BiomeType::" not in old[main_p] else ""),
     "Skeleton include")
sub1(main_p, r"^([ \t]*)if \(!SkeletonModel::initialize\(\)\)\s*\n[^\n]*\n",
     lambda m: m.group(0) + f'{m.group(1)}if (!WitchModel::initialize())\n{m.group(1)}    std::cerr << "Witch model unavailable\\n"; // {MARK}\n',
     "SkeletonModel::initialize", re.M)
sub1(main_p, r"^([ \t]*)SkeletonModel::shutdown\(\);[^\n]*\n",
     lambda m: m.group(0) + f"{m.group(1)}WitchModel::shutdown(); // {MARK}\n", "SkeletonModel::shutdown", re.M)

POLL = f'''        // {MARK}: witches throw splash potions at the player
        {{
            Witch::PlayerSlowed = statusEffects.active(EffectType::Slowness);
            Witch::PlayerWeakened = statusEffects.active(EffectType::Weakness);
            struct WitchThrow {{
                Vec3 origin;
                Vec3 velocity;
                CraftItem potion;
            }};
            std::vector<WitchThrow> witchThrows;
            for (const auto& entity : entityManager.entities()) {{
                if (entity->mobType() != MobType::Witch)
                    continue;
                WitchThrow launch{{}};
                if (static_cast<Witch*>(entity.get())
                        ->takeThrow(launch.origin, launch.velocity, launch.potion)) {{
                    witchThrows.push_back(launch);
                }}
            }}
            for (const WitchThrow& launch : witchThrows)
                droppedItems.spawnProjectile(launch.potion, launch.origin, launch.velocity);
        }}
'''
sub1(main_p, r"^[ \t]*// SKELETON: skeletons shoot arrows", lambda m: POLL + m.group(0), "skeleton arrows comment", re.M)

SPAWN = f'''        // {MARK}: natural spawn in swamps at night, one at a time, up to 2.
        static float witchSpawnTimer = 20.0f;
        witchSpawnTimer -= deltaTime;
        if (dayNight.isNight() && witchSpawnTimer <= 0.0f) {{
            std::uniform_real_distribution<float> nextWitchSpawnDelay(20.0f, 40.0f);
            witchSpawnTimer = nextWitchSpawnDelay(naturalMobSpawnRandom);
            int witchCount = 0;
            for (const auto& entity : entityManager.entities()) {{
                if (entity->mobType() == MobType::Witch)
                    ++witchCount;
            }}
            if (witchCount < 2) {{
                std::uniform_real_distribution<float> witchAngle(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> witchDistance(16.0f, 32.0f);
                const Vec3 witchPlayer = player.position();
                for (int attempt = 0; attempt < 40; ++attempt) {{
                    const float angle = witchAngle(naturalMobSpawnRandom);
                    const float distance = witchDistance(naturalMobSpawnRandom);
                    const int x = static_cast<int>(std::floor(witchPlayer.x + std::cos(angle) * distance));
                    const int z = static_cast<int>(std::floor(witchPlayer.z + std::sin(angle) * distance));
                    if (!world.isChunkLoadedAt(x, z))
                        continue;
                    const BiomeType witchBiome = world.biomeAtWorld(x, z);
                    if (witchBiome != BiomeType::Swamp && witchBiome != BiomeType::MangroveSwamp)
                        continue;
                    const int surface = world.terrainHeightAt(x, z);
                    Block ground = Block::Air;
                    Block lowerSpace = Block::Air;
                    Block upperSpace = Block::Air;
                    if (!world.tryGetBlockAtWorld(x, surface, z, ground) || ground == Block::Air ||
                        isWaterBlock(ground) ||
                        !world.tryGetBlockAtWorld(x, surface + 1, z, lowerSpace) ||
                        lowerSpace != Block::Air ||
                        !world.tryGetBlockAtWorld(x, surface + 2, z, upperSpace) ||
                        upperSpace != Block::Air) {{
                        continue;
                    }}
                    if (spawnHostilePackAt(x, z, 1, [](Vec3 position) {{
                            return std::make_unique<Witch>(position);
                        }}) > 0) {{
                        break;
                    }}
                }}
            }}
        }}
'''
sub1(main_p, r"^[ \t]*// REDSTONE_ENDERMAN: natural spawn at night", lambda m: SPAWN + m.group(0), "enderman natural spawn comment", re.M)

KEY = f'''        // {MARK}: the ' key spawns a witch ahead of the camera
        {{
            static bool spawnWitchKeyWasDown = false;
            const bool spawnWitchKeyDown = glfwGetKey(window, GLFW_KEY_APOSTROPHE) == GLFW_PRESS;
            if (spawnWitchKeyDown && !spawnWitchKeyWasDown && !inventoryOpen && !craftingOpen &&
                !signEditorOpen) {{
                const Vec3 camFwd = camera.forward();
                entityManager.spawn(std::make_unique<Witch>(
                    Vec3{{camera.position.x + camFwd.x * 5.0f, player.position().y + 1.0f,
                         camera.position.z + camFwd.z * 5.0f}}));
            }}
            spawnWitchKeyWasDown = spawnWitchKeyDown;
        }}
'''
if not sub1(main_p, r"^[ \t]*// REDSTONE_PHANTOM_KEY2", lambda m: KEY + m.group(0), "phantom key", re.M, optional=True):
    sub1(main_p, r"^[ \t]*// REDSTONE_ENDERMAN: F1 puts an enderman", lambda m: KEY + m.group(0), "enderman key", re.M)

# experience when killed
sub1(main_p, r"([ \t]*)\|\| meleeTarget->mobType\(\) == MobType::Phantom[^\n]*\n",
     lambda m: m.group(0) + f"{m.group(1)}|| meleeTarget->mobType() == MobType::Witch // {MARK}\n",
     "melee xp list", optional=True)
sub1(main_p, r"([ \t]*)\|\| struck->mobType\(\) == MobType::Phantom;([^\n]*)\n",
     lambda m: f"{m.group(1)}|| struck->mobType() == MobType::Phantom\n{m.group(1)}|| struck->mobType() == MobType::Witch; // {MARK}\n",
     "arrow xp list", optional=True)
# the witch is immune to the splash potions (its own too)
sub1(main_p, r"([ \t]*)(const bool undead = kind == MobType::Zombie)",
     lambda m: f"{m.group(1)}if (kind == MobType::Witch) // {MARK}: immune to potions\n{m.group(1)}    continue;\n{m.group(1)}{m.group(2)}",
     "splash undead line (apply_splash_potions.py)")

# ------------------------------------------------------------ CMake
cm = ROOT / "CMakeLists.txt"
cm_note = ""
if cm.is_file():
    ct = cm.read_text(encoding="utf-8")
    ml = re.search(r"^([ \t]*)([^\n]*?)Phantom\.cpp([^\n]*)\n", ct, re.M)
    if ml and "GLOB" not in ct.split("Phantom.cpp")[0][-400:]:
        add = "".join(f"{ml.group(1)}{ml.group(2).replace('phantom', 'witch')}{n}{ml.group(3)}\n"
                      for n in ("Witch.cpp", "WitchModel.cpp"))
        out_cm = ct[:ml.end()] + add + ct[ml.end():]
        cm_note = "CMakeLists.txt: added Witch.cpp / WitchModel.cpp."
    elif "GLOB" in ct:
        out_cm = None
        cm_note = "CMake uses GLOB: run `cmake ..` again so the new files are picked up."
    else:
        out_cm = None
        cm_note = "WARNING: add Witch.cpp and WitchModel.cpp to your CMake sources by hand."
else:
    out_cm = None
    cm_note = "WARNING: CMakeLists.txt not found: add Witch.cpp and WitchModel.cpp to your build by hand."

# ------------------------------------------------------------ write
if DRY:
    print(f"[dry-run] would create {', '.join(str(p) for p in out_files)}; edit main.cpp, Entity.hpp"
          + (", MobSound.hpp, SoundManager.cpp" if sounds else ""))
    for n in notes + [cm_note]:
        print("  note:", n)
    sys.exit(0)
for p in (main_p, ent_p, ms_p, sm_p):
    if new[p] != old[p]:
        bk = p.with_name(p.name + ".before_witch")
        if not bk.exists():
            shutil.copy2(p, bk)
        p.write_text(new[p], encoding="utf-8")
witch_dir.mkdir(parents=True, exist_ok=True)
for p, t in out_files.items():
    if p.exists():
        bk = p.with_name(p.name + ".before_witch")
        if not bk.exists():
            shutil.copy2(p, bk)
    p.write_text(t, encoding="utf-8")
if out_cm is not None:
    shutil.copy2(cm, cm.with_name("CMakeLists.txt.before_witch"))
    cm.write_text(out_cm, encoding="utf-8")
print(f"{MARK}: done. files in {witch_dir}")
for n in notes + [cm_note]:
    print("  note:", n)
print("Next: cbuild.  F: the ' key spawns a witch; swamps spawn them at night.")
