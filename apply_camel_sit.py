#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
apply_camel_sit.py  -  camel sits down and stands up like Minecraft's
(run apply_mob_ai.py, apply_passive_ai.py and apply_more_animals_ai.py first)

What changes
  * Pose cycle:  Standing -> SittingDown (2.0 s) -> Sitting -> StandingUp (2.6 s) -> Standing
    (Minecraft's timings). The camel does not walk while sitting or changing pose; a hurt
    camel stands up at once and runs away.
  * The sitting pose follows Minecraft's final pose: the body drops about 20 px onto the
    ground, all four legs fold forward and splay outward. During the transitions the legs fold
    first, the body tips forward and then drops (my own easing, not a copy of the keyframes).
  * The head, neck and muzzle now turn toward what the camel looks at (the ears follow).
  * It stays in a pose for 20-35 s like vanilla (it was 4-9 s standing / 5-10 s sitting):
    change StandMinTicks / SitHoldMinTicks at the top of Camel.cpp if you want it livelier.
Files touched (backup <file>.camelsit.bak next to each):
  Camel.hpp / Camel.cpp           replaced
  SkinModel.hpp / SkinModel.cpp   NEW optional last parameter of draw():  const Vec3* partOffset
                                  (a per-part offset in skin pixels; every existing call is unchanged)
  CamelModel.cpp                  the head, hump, neck, muzzle and tail follow the body, the ears
                                  follow the head (so they move and tilt together)
The script is all-or-nothing: if an anchor is missing it stops before writing anything.
Undo: python3 apply_camel_sit.py --revert    (restores the 5 files; note this also removes the
SkinModel change if some other later change depends on it)
Usage: python3 apply_camel_sit.py [--src folder] [--dry-run]
"""
import argparse
import re
import shutil
import sys
from pathlib import Path

BACKUP_SUFFIX = ".camelsit.bak"

CAMEL_SOURCES = {
    'entities/mobs/passive/camel/Camel.hpp': r'''#pragma once

#include "entities/core/PassiveMob.hpp"

// Goal-based camel (MOBAI-FRAMEWORK) with a sitting cycle like Minecraft's:
//   Standing -> SittingDown (2.0 s) -> Sitting -> StandingUp (2.6 s) -> Standing
// While sitting or changing pose it does not walk. A hurt camel stands up at once and runs.
class Camel : public PassiveMob {
public:
    enum class Pose { Standing, SittingDown, Sitting, StandingUp };

    explicit Camel(Vec3 feetPosition, bool baby = false);

    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    MobType mobType() const override { return MobType::Camel; }

    // True while it is sitting or in the middle of sitting down / standing up.
    bool isSitting() const { return pose != Pose::Standing; }
    Pose currentPose() const { return pose; }

    // ---- used by the sit goal (Camel.cpp) ----
    void sitDown();
    void standUp();
    void standUpInstantly();
    int poseTicks() const { return poseTick; }   // AI ticks (20/s) in the current pose
    int sitCooldown() const { return sitCooldownTicks; }
    void setSitCooldown(int ticks) { sitCooldownTicks = ticks; }

protected:
    void frameStart(World& world, float deltaTime) override;
    void customAiStep() override;
    void beforePhysics(float deltaTime) override;
    void afterPhysics(float deltaTime) override;

private:
    void registerGoals() override;

    Pose pose{Pose::Standing};
    int poseTick{0};
    float jumpTimer{0.0f};
    float sayTimer{6.0f};
    int sitCooldownTicks{60};
};
''',
    'entities/mobs/passive/camel/Camel.cpp': r'''#include "entities/mobs/passive/camel/Camel.hpp"

#include "entities/mobs/passive/camel/CamelModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

// Speeds in blocks/second. movementSpeed = the panic speed; strolling is a fraction of it.
constexpr float WanderSpeed = 0.8f;
constexpr float FleeSpeed = 3.2f;
constexpr float StrollModifier = WanderSpeed / FleeSpeed;
constexpr float FleeSeconds = 4.0f;
constexpr float EyeHeight = 2.3f;
constexpr float JumpSpeed = 7.5f;
constexpr float TurnSpeed = 180.0f;

// Pose timing (Minecraft: 40 ticks to sit down, 52 ticks to stand up).
constexpr int SitDownTicks = 40;
constexpr int StandUpTicks = 52;
// How long it stays in a pose before changing (vanilla: at least 20 s). These were 4-9 s
// standing / 5-10 s sitting before; lower them if you want a livelier camel.
constexpr int StandMinTicks = 400;       // 20 s
constexpr int StandExtraTicks = 300;     // + up to 15 s
constexpr int SitHoldMinTicks = 400;
constexpr int SitHoldExtraTicks = 300;

// The final sitting pose (in skin pixels, y up, +z forward): the body drops ~20 px so it rests
// on the ground and every leg folds forward (-90 degrees) and splays outward.
constexpr float BodyDrop = 19.9f;
constexpr float LegDrop = 20.6f;
constexpr float FrontLegBack = 12.0f;    // front legs slide back under the body
constexpr float HindLegBack = 5.0f;
constexpr float HindLegOut = 1.0f;
constexpr float FrontLegSplay = 10.0f;   // degrees
constexpr float HindLegSplay = 15.0f;
constexpr float Pi = 3.14159265f;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

float smoothstep(float from, float to, float value) {
    const float t = std::clamp((value - from) / (to - from), 0.0f, 1.0f);
    return t * t * (3.0f - 2.0f * t);
}

// Sit down when the camel has been standing for a while; stand up again after a long rest.
class CamelSitGoal : public Goal {
public:
    explicit CamelSitGoal(Camel& owner) : camel(owner) {
        setFlags(Flag::Move | Flag::Look | Flag::Jump);
    }
    bool canUse() override {
        return camel.currentPose() == Camel::Pose::Standing && camel.sitCooldown() <= 0
            && camel.grounded && !camel.isInWater();
    }
    bool canContinueToUse() override { return camel.currentPose() != Camel::Pose::Standing; }
    bool requiresUpdateEveryTick() const override { return true; }
    void start() override {
        camel.navigation.stop();
        camel.sitDown();
        holdTicks = SitHoldMinTicks + AiMath::randomInt(SitHoldExtraTicks + 1);
    }
    void tick() override {
        if (camel.currentPose() == Camel::Pose::Sitting && camel.poseTicks() >= holdTicks) {
            camel.standUp();
        }
    }
    void stop() override {
        camel.setSitCooldown(StandMinTicks + AiMath::randomInt(StandExtraTicks + 1));
    }

private:
    Camel& camel;
    int holdTicks{0};
};

}

Camel::Camel(Vec3 feetPosition, bool baby) : PassiveMob(feetPosition, 1.7f, 2.9f, 32.0f) {
    if (baby) startAsBaby();
    movementSpeed = FleeSpeed;
    eyeHeight = EyeHeight;
    jumpSpeed = JumpSpeed;
    turnSpeed = TurnSpeed;
    yaw = randomRange(-180.0f, 180.0f);
    sitCooldownTicks = 40 + AiMath::randomInt(81);   // first sit after 2-6 s
    jumpTimer = randomRange(1.5f, 3.5f);
    sayTimer = randomRange(5.0f, 10.0f);
    registerGoals();
}

// 0 float, 1 panic, 5 sit, 6 stroll, 7 look at the player, 8 look around.
void Camel::registerGoals() {
    addPassiveGoals(StrollModifier, false);
    goalSelector.add<CamelSitGoal>(5, *this);
}

void Camel::sitDown() {
    if (pose != Pose::Standing) return;
    pose = Pose::SittingDown;
    poseTick = 0;
    pendingSounds.push_back(MobSound::CamelSit);
}

void Camel::standUp() {
    if (pose != Pose::Sitting) return;
    pose = Pose::StandingUp;
    poseTick = 0;
    pendingSounds.push_back(MobSound::CamelStand);
}

void Camel::standUpInstantly() {
    if (pose == Pose::Standing) return;
    pose = Pose::Standing;
    poseTick = 0;
    pendingSounds.push_back(MobSound::CamelStand);
}

void Camel::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::CamelDeath : MobSound::CamelHurt);
    if (died) return;
    standUpInstantly();
    sitCooldownTicks = 100 + AiMath::randomInt(81);   // stays up for 5-9 s after being hurt
    startPanic(FleeSeconds);
}

void Camel::frameStart(World& world, float deltaTime) {
    (void)world;
    advanceGrowth(deltaTime);
}

void Camel::customAiStep() {
    PassiveMob::customAiStep();
    ++poseTick;
    if (pose == Pose::SittingDown && poseTick >= SitDownTicks) {
        pose = Pose::Sitting;
        poseTick = 0;
    } else if (pose == Pose::StandingUp && poseTick >= StandUpTicks) {
        pose = Pose::Standing;
        poseTick = 0;
    }
    if (pose == Pose::Standing && sitCooldownTicks > 0) --sitCooldownTicks;
}

// The camel hops over obstacles now and then while it walks (as it always did).
void Camel::beforePhysics(float deltaTime) {
    jumpTimer -= deltaTime;
    if (isMoving() && grounded && jumpTimer <= 0.0f) {
        velocity.y = JumpSpeed;
        grounded = false;
        jumpTimer = randomRange(2.0f, 4.0f);
    }
}

void Camel::afterPhysics(float deltaTime) {
    if (animate(deltaTime, 3.0f)) pendingSounds.push_back(MobSound::CamelStep);
    sayTimer -= deltaTime;
    if (sayTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::CamelSay);
        sayTimer = randomRange(10.0f, 22.0f);
    }
}

void Camel::draw(GLuint shaderProgram) const {
    const float scale = modelScale();
    const SkinModel* model = CamelModel::get(isBaby());
    if (model == nullptr) return;

    // ---- how far into the sitting cycle are we? ----
    // fold: legs folded (0..1), drop: body lowered (0..1), tilt: body tips forward (degrees),
    // headBump: the head lifts while the camel kneels.
    const float seconds = (static_cast<float>(poseTick) + aiPartial()) * Mob::AiTickSeconds;
    float fold = 0.0f;
    float drop = 0.0f;
    float tilt = 0.0f;
    float headBump = 0.0f;
    if (!dying) {
        switch (pose) {
        case Pose::Standing:
            break;
        case Pose::SittingDown: {
            const float u = std::clamp(seconds / (SitDownTicks * Mob::AiTickSeconds), 0.0f, 1.0f);
            fold = smoothstep(0.2f, 1.0f, u);
            drop = smoothstep(0.55f, 1.0f, u);
            tilt = 30.0f * smoothstep(0.0f, 0.65f, u) * (1.0f - smoothstep(0.65f, 1.0f, u));
            headBump = -27.5f * std::sin(Pi * u);
            break;
        }
        case Pose::Sitting:
            fold = 1.0f;
            drop = 1.0f;
            break;
        case Pose::StandingUp: {
            const float u = std::clamp(seconds / (StandUpTicks * Mob::AiTickSeconds), 0.0f, 1.0f);
            fold = 1.0f - smoothstep(0.35f, 0.95f, u);
            drop = 1.0f - smoothstep(0.0f, 0.6f, u);
            tilt = -17.5f * std::sin(Pi * std::clamp(u / 0.7f, 0.0f, 1.0f));
            headBump = 8.0f * std::sin(Pi * u);
            break;
        }
        }
    }
    const float standing = 1.0f - fold;

    std::array<float, CamelModel::PartCount> angles{};
    std::array<float, CamelModel::PartCount> yawAngles{};
    std::array<Vec3, CamelModel::PartCount> offsets{};

    // Walking only while upright.
    const float walkSwing = std::sin(walkPhase) * 28.0f * walkBlend * standing;
    angles[CamelModel::RightFrontLeg] = walkSwing;
    angles[CamelModel::LeftFrontLeg] = -walkSwing;
    angles[CamelModel::RightHindLeg] = -walkSwing;
    angles[CamelModel::LeftHindLeg] = walkSwing;

    // Folding legs: rotate -90 degrees (pointing forward), splay outward, slide back + down.
    angles[CamelModel::RightFrontLeg] += -90.0f * fold;
    angles[CamelModel::LeftFrontLeg] += -90.0f * fold;
    angles[CamelModel::RightHindLeg] += -90.0f * fold;
    angles[CamelModel::LeftHindLeg] += -90.0f * fold;
    yawAngles[CamelModel::RightFrontLeg] = -FrontLegSplay * fold;   // the camel's right is -X
    yawAngles[CamelModel::LeftFrontLeg] = FrontLegSplay * fold;
    yawAngles[CamelModel::RightHindLeg] = -HindLegSplay * fold;
    yawAngles[CamelModel::LeftHindLeg] = HindLegSplay * fold;
    offsets[CamelModel::RightFrontLeg] = {0.0f, -LegDrop * drop, -FrontLegBack * fold};
    offsets[CamelModel::LeftFrontLeg] = {0.0f, -LegDrop * drop, -FrontLegBack * fold};
    offsets[CamelModel::RightHindLeg] = {-HindLegOut * fold, -(LegDrop - 0.1f) * drop,
                                         -HindLegBack * fold};
    offsets[CamelModel::LeftHindLeg] = {HindLegOut * fold, -(LegDrop - 0.1f) * drop,
                                        -HindLegBack * fold};

    // The body carries the hump, head and tail (the model parents them to it).
    angles[CamelModel::Body] = tilt;
    offsets[CamelModel::Body] = {0.0f, -BodyDrop * drop, 0.0f};

    // Head, neck and muzzle share a pivot: they turn together toward what the camel looks at.
    const float lookPitch = (dying ? 0.0f : modelHeadPitch()) * standing;
    const float lookYaw = (dying ? 0.0f : relativeHeadYaw()) * standing;
    const float sway = std::sin(walkPhase * 0.5f) * walkBlend * standing;
    angles[CamelModel::Neck] = sway * 3.0f + headBump + lookPitch;
    angles[CamelModel::Head] = sway * 2.0f + headBump + lookPitch;
    angles[CamelModel::Muzzle] = headBump + lookPitch;
    for (const CamelModel::Part part : {CamelModel::Neck, CamelModel::Head, CamelModel::Muzzle}) {
        yawAngles[part] = lookYaw;
    }
    angles[CamelModel::LeftEar] = sway * 3.0f;
    angles[CamelModel::RightEar] = -angles[CamelModel::LeftEar];
    angles[CamelModel::Tail] = std::sin(walkPhase * 0.6f) * walkBlend * 10.0f * standing;

    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress)
                              : hurtTimer / Entity::HurtDuration;
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(),
                flash, roll, yawAngles.data(), nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f},
                Vec3{0.0f, 0.0f, 0.0f}, Vec3{scale, scale, scale}, Vec3{1.0f, 0.1f, 0.1f},
                offsets.data());
}
''',
}

CAMEL_HPP = "entities/mobs/passive/camel/Camel.hpp"
CAMEL_CPP = "entities/mobs/passive/camel/Camel.cpp"
CAMEL_MODEL_CPP = "entities/mobs/passive/camel/CamelModel.cpp"
SKIN_HPP = "entities/render/SkinModel.hpp"
SKIN_CPP = "entities/render/SkinModel.cpp"
REQUIRED = ["entities/core/PassiveMob.hpp"]
ALL_FILES = [CAMEL_HPP, CAMEL_CPP, CAMEL_MODEL_CPP, SKIN_HPP, SKIN_CPP]


def read_text(path: Path):
    text = path.read_text(encoding="utf-8")
    crlf = "\r\n" in text
    return (text.replace("\r\n", "\n") if crlf else text), crlf


def write_text(path: Path, text: str, crlf: bool = False):
    path.write_text(text.replace("\n", "\r\n") if crlf else text, encoding="utf-8", newline="")


def backup(path: Path):
    bak = path.with_name(path.name + BACKUP_SUFFIX)
    if not bak.exists():
        shutil.copy2(path, bak)


def find_src_root(explicit):
    marker = Path(CAMEL_CPP)
    cands = []
    if explicit:
        cands.append(Path(explicit))
    cwd = Path.cwd()
    cands += [cwd, *cwd.parents]
    for base in [cwd, *cwd.parents[:2]]:
        try:
            for child in base.iterdir():
                if child.is_dir() and not child.name.startswith("."):
                    cands.append(child)
                    try:
                        cands += [c for c in child.iterdir() if c.is_dir()]
                    except OSError:
                        pass
        except OSError:
            pass
    for c in cands:
        if (c / marker).exists():
            return c.resolve()
    return None


def patch_skin_hpp(text):
    if "partOffset" in text:
        return text, False
    pattern = re.compile(r"Vec3 tintColor = Vec3\{1\.0f, 0\.1f, 0\.1f\}\) const;")
    if not pattern.search(text):
        raise RuntimeError("SkinModel.hpp: could not find the end of the draw(...) declaration")
    new = ("Vec3 tintColor = Vec3{1.0f, 0.1f, 0.1f},\n"
           "              // partOffset (optional): one offset per part, in skin pixels (the units of\n"
           "              // the part boxes), applied before the part's rotations (sitting camel...).\n"
           "              const Vec3* partOffset = nullptr) const;")
    return pattern.sub(new, text, count=1), True


def patch_skin_cpp(text):
    if "partOffset" in text:
        return text, False
    sig = re.compile(r"Vec3 bodyScale, Vec3 tintColor\) const \{")
    if not sig.search(text):
        raise RuntimeError("SkinModel.cpp: could not find the definition of SkinModel::draw(...)")
    text = sig.sub("Vec3 bodyScale, Vec3 tintColor, const Vec3* partOffset) const {", text, count=1)
    anchor = re.compile(r"^([ \t]*)if \(rollAngle != 0\.0f\) local = multiply\(local, rotationZMatrix\(rollAngle\)\);",
                        re.M)
    m = anchor.search(text)
    if not m:
        raise RuntimeError("SkinModel.cpp: could not find the roll rotation line in the part loop")
    ind = m.group(1)
    insert = (f"{ind}if (partOffset != nullptr && index < angleCount) {{\n"
              f"{ind}    local = multiply(local, translationMatrix(partOffset[index] * scale));\n"
              f"{ind}}}\n")
    return text[:m.start()] + insert + text[m.start():], True


def patch_camel_model(text):
    if "parts[LeftEar].parent" in text:
        return text, False
    m = re.search(r"^    if \(baby\) \{\n        for \(ModelPart& part : parts\) \{", text, re.M)
    if not m:
        raise RuntimeError("CamelModel.cpp: could not find the 'if (baby) {' block in makeParts")
    block = ("    // Sit animation: the hump, head, neck, muzzle and tail follow the body; the ears follow\n"
             "    // the head. Nothing changes while the camel stands still (the pivots are the same).\n"
             "    for (const Part part : {Hump, Head, Neck, Muzzle, Tail}) parts[part].parent = Body;\n"
             "    parts[LeftEar].parent = Head;\n"
             "    parts[RightEar].parent = Head;\n")
    return text[:m.start()] + block + text[m.start():], True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--revert", action="store_true")
    args = ap.parse_args()

    root = find_src_root(args.src)
    if root is None:
        print("ERROR: could not find entities/mobs/passive/camel/Camel.cpp. "
              "Run from your project or pass --src <folder containing entities/>.")
        return 2
    print(f"source root : {root}")

    if args.revert:
        for rel in ALL_FILES:
            path = root / rel
            bak = path.with_name(path.name + BACKUP_SUFFIX)
            if bak.exists():
                print(f"  restore  {rel}")
                if not args.dry_run:
                    shutil.copy2(bak, path)
                    bak.unlink()
        print("Reverted.")
        return 0

    missing = [r for r in REQUIRED + ALL_FILES if not (root / r).exists()]
    if missing:
        print("ERROR: missing " + ", ".join(missing) +
              ".\nRun apply_mob_ai.py, apply_passive_ai.py and apply_more_animals_ai.py first.")
        return 2
    if "class Camel : public PassiveMob" not in (root / CAMEL_HPP).read_text(encoding="utf-8", errors="ignore"):
        print("ERROR: Camel.hpp is still the old one. Run apply_more_animals_ai.py first.")
        return 2

    # ---- compute every change first: all or nothing ----
    plan = []
    try:
        for rel, patcher in ((SKIN_HPP, patch_skin_hpp), (SKIN_CPP, patch_skin_cpp),
                             (CAMEL_MODEL_CPP, patch_camel_model)):
            text, crlf = read_text(root / rel)
            new, changed = patcher(text)
            plan.append((rel, new, crlf, changed, "patch  "))
    except RuntimeError as error:
        print(f"ERROR: {error}\nNothing was changed.")
        return 2
    for rel in (CAMEL_HPP, CAMEL_CPP):
        plan.append((rel, CAMEL_SOURCES[rel], False, True, "refresh"))

    prefix = "[dry-run] " if args.dry_run else ""
    for rel, new, crlf, changed, verb in plan:
        if not changed:
            print(f"         {rel} already patched")
            continue
        print(f"{prefix}{verb}  {rel}   (backup: {Path(rel).name}{BACKUP_SUFFIX})")
        if not args.dry_run:
            backup(root / rel)
            write_text(root / rel, new, crlf)
    print("\nDone." + (" (dry run: nothing written)" if args.dry_run else ""))
    print("Rebuild everything that includes SkinModel.hpp (the whole project) once.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
