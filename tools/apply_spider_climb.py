#!/usr/bin/env python3
"""
apply_spider_climb.py - full-body wall climbing for the spider.

Run it AFTER apply_spider_fix.py, apply_spider_ai.py and apply_spider_wander.py,
from the project root (the folder that contains src/):

    python3 apply_spider_climb.py            # apply
    python3 apply_spider_climb.py --revert   # restore the original files

What it does

  In vanilla Minecraft a climbing spider keeps its body horizontal and just
  walks up the wall face-first. Here:
    * The spider turns to face the wall squarely (it probes the 4 sides).
    * After a short moment of climbing (short step-ups do not count) the whole
      body tilts 90 degrees: head up, BELLY AGAINST THE WALL, and it is lifted
      and pushed a little so the legs reach the wall.
    * All eight legs grip the wall: wider swings, pressed harder against the
      wall, alternating in pairs (the vanilla walk cycle, now vertical).
    * The tilt blends in and out smoothly, also when it climbs over the top.

  SkinModel::draw gets three optional arguments (body pitch, pitch pivot, body
  offset). Other mobs are not affected.

If the spider's HEAD points DOWN while climbing, set ClimbPitchSign to -1.0f at
the top of src/entities/mobs/hostile/spider/Spider.cpp (it is the same kind of
sign as LegRollSign: it depends on how rotationXMatrix turns).

Nothing is written unless EVERY check matches. Originals go to .spider_climb_backup/.
"""
import pathlib
import shutil
import sys

ROOT = pathlib.Path(".")
SRC = ROOT / "src"
SPIDER_DIR = SRC / "entities" / "mobs" / "hostile" / "spider"
RENDER_DIR = SRC / "entities" / "render"
BACKUP = ROOT / ".spider_climb_backup"

TARGETS = {
    "Spider.hpp": SPIDER_DIR / "Spider.hpp",
    "Spider.cpp": SPIDER_DIR / "Spider.cpp",
    "SkinModel.hpp": RENDER_DIR / "SkinModel.hpp",
    "SkinModel.cpp": RENDER_DIR / "SkinModel.cpp",
}


class PatchError(Exception):
    pass


def sub(text, old, new, name):
    found = text.count(old)
    if found != 1:
        first = old.strip().splitlines()[0][:90]
        raise PatchError(f"{name}: expected 1 match but found {found} for:\n    {first}")
    return text.replace(old, new)


# =========================================================================
# SkinModel.hpp / SkinModel.cpp: whole-body pitch around a pivot
# =========================================================================
SKIN_HPP_COMMENT_OLD = ("    // in the same order as Minecraft (pitch, then yaw, then roll) around the pivot.\n")
SKIN_HPP_COMMENT_NEW = (
    SKIN_HPP_COMMENT_OLD +
    "    // bodyPitchDegrees: tilts the WHOLE body around X at pitchPivot (blocks, relative\n"
    "    // to the feet), then bodyOffset moves it (both in the entity's yaw frame).\n")
SKIN_HPP_SIG_OLD = "              const float* partYaw = nullptr, const float* partRoll = nullptr) const;\n"
SKIN_HPP_SIG_NEW = (
    "              const float* partYaw = nullptr, const float* partRoll = nullptr,\n"
    "              float bodyPitchDegrees = 0.0f, Vec3 pitchPivot = Vec3{0.0f, 0.0f, 0.0f},\n"
    "              Vec3 bodyOffset = Vec3{0.0f, 0.0f, 0.0f}) const;\n")

SKIN_CPP_SIG_OLD = "                     const float* partYaw, const float* partRoll) const {\n"
SKIN_CPP_SIG_NEW = (
    "                     const float* partYaw, const float* partRoll,\n"
    "                     float bodyPitchDegrees, Vec3 pitchPivot, Vec3 bodyOffset) const {\n")
SKIN_CPP_BASE_OLD = (
    "    const Mat4 base = multiply(multiply(Mat4::translationYaw(feetPosition, yawDegrees), lift),\n"
    + " " * 31 + "rotationZMatrix(rollDegrees));\n")
SKIN_CPP_BASE_NEW = '''    Mat4 base = multiply(multiply(Mat4::translationYaw(feetPosition, yawDegrees), lift),
                         rotationZMatrix(rollDegrees));
    if (bodyPitchDegrees != 0.0f) {
        // Tilt the whole body around pitchPivot (e.g. a spider going belly-first onto a
        // wall), then move it by bodyOffset.
        base = multiply(base, translationMatrix(bodyOffset));
        base = multiply(base, translationMatrix(pitchPivot));
        base = multiply(base, rotationXMatrix(bodyPitchDegrees));
        base = multiply(base, translationMatrix(Vec3{-pitchPivot.x, -pitchPivot.y, -pitchPivot.z}));
    }
'''

# =========================================================================
# Spider.hpp
# =========================================================================
HPP_OLD = "    bool climbing{false};\n"
HPP_NEW = ("    bool climbing{false};\n"
           "    float climbTimer{0.0f};   // how long it has been climbing without a break\n"
           "    float climbHold{0.0f};    // keeps the pose for a moment at the top\n"
           "    float climbBlend{0.0f};   // 0 = walking pose, 1 = belly on the wall\n")

# =========================================================================
# Spider.cpp
# =========================================================================
SP_INCLUDE_OLD = '#include "entities/ai/Vision.hpp"\n'
SP_INCLUDE_NEW = '#include "entities/ai/Vision.hpp"\n#include "World.hpp"\n'

SP_CONST_OLD = "constexpr float LegSwingDegrees = 23.0f;   // vanilla: 0.4 rad\n"
SP_CONST_NEW = SP_CONST_OLD + '''
// Climbing pose: the body turns belly-to-wall and all eight legs grip the wall.
// If the spider's head points DOWN while climbing, set ClimbPitchSign to -1.0f.
constexpr float ClimbPitchSign = 1.0f;
constexpr float ClimbPitchDegrees = 90.0f;
constexpr float ClimbSwingDegrees = 30.0f;   // wider leg swing on the wall
constexpr float ClimbExtraRoll = 10.0f;      // legs press harder against the wall
constexpr float ClimbPoseDelay = 0.3f;       // short step-ups do not tilt the body
constexpr float ClimbPoseHold = 0.2f;        // keep the pose a moment at the top
'''

SP_HELPER_OLD = "// Vanilla spider legs. Angles are for the RIGHT leg; the left leg mirrors them.\n"
SP_HELPER_NEW = '''// If the spider is pushing against a solid block on one of its four sides, returns true
// and the yaw (degrees) that faces that wall squarely.
bool wallYawAt(const World& world, Vec3 position, float dirX, float dirZ, float& outYaw) {
    struct Side {
        int dx;
        int dz;
    };
    constexpr std::array<Side, 4> Sides{{{1, 0}, {-1, 0}, {0, 1}, {0, -1}}};
    float bestDot = 0.05f;
    bool found = false;
    for (const Side& side : Sides) {
        const float alignment = static_cast<float>(side.dx) * dirX
            + static_cast<float>(side.dz) * dirZ;
        if (alignment <= bestDot) continue;
        const int blockX = static_cast<int>(
            std::floor(position.x + static_cast<float>(side.dx) * 0.85f));
        const int blockZ = static_cast<int>(
            std::floor(position.z + static_cast<float>(side.dz) * 0.85f));
        const int blockY = static_cast<int>(std::floor(position.y + 0.4f));
        if (world.isSolidAtBlock(blockX, blockY, blockZ)) {
            bestDot = alignment;
            outYaw = std::atan2(static_cast<float>(side.dx), static_cast<float>(side.dz))
                * 57.29577951f;
            found = true;
        }
    }
    return found;
}

''' + SP_HELPER_OLD

SP_POSE_OLD = (
    "void poseLegs(float walkPhase, float amount, float* yaw, float* roll) {\n"
    "    for (const LegSetup& leg : Legs) {\n"
    "        const float swing = std::cos(walkPhase * 2.0f + leg.phase) * LegSwingDegrees * amount;\n"
    "        const float lift = std::abs(std::sin(walkPhase + leg.phase)) * LegSwingDegrees * amount;\n"
    "        const float legYaw = (leg.restYaw + swing) * LegYawSign;\n"
    "        const float legRoll = (leg.restRoll - lift) * LegRollSign;\n")
SP_POSE_NEW = '''void poseLegs(float walkPhase, float amount, float climb, float* yaw, float* roll) {
    const float swingDegrees = LegSwingDegrees + (ClimbSwingDegrees - LegSwingDegrees) * climb;
    for (const LegSetup& leg : Legs) {
        const float swing = std::cos(walkPhase * 2.0f + leg.phase) * swingDegrees * amount;
        const float lift = std::abs(std::sin(walkPhase + leg.phase)) * swingDegrees * amount;
        const float legYaw = (leg.restYaw + swing) * LegYawSign;
        const float legRoll = (leg.restRoll + ClimbExtraRoll * climb - lift) * LegRollSign;
'''

SP_UPDATE_OLD = ("    if (!hunting && !leaping && moving && collidedHorizontally) wander.turnAround();\n")
SP_UPDATE_NEW = SP_UPDATE_OLD + '''
    // ---- climbing pose: belly to the wall, all legs gripping ----
    if (climbing) {
        climbHold = ClimbPoseHold;
        climbTimer += deltaTime;
        float wallYaw = 0.0f;
        if (wallYawAt(world, position, direction.x, direction.z, wallYaw)) {
            const float maxTurnToWall = TurnSpeed * deltaTime;
            yaw = wrapDegrees(yaw + std::clamp(wrapDegrees(wallYaw - yaw),
                                               -maxTurnToWall, maxTurnToWall));
        }
    } else {
        climbHold = std::max(0.0f, climbHold - deltaTime);
        if (climbHold <= 0.0f || leaping) {
            climbHold = 0.0f;
            climbTimer = 0.0f;
        }
    }
    const bool climbPose = climbHold > 0.0f && climbTimer > ClimbPoseDelay;
    climbBlend += ((climbPose ? 1.0f : 0.0f) - climbBlend) * std::min(1.0f, 8.0f * deltaTime);

'''

SP_PHASE_OLD = "    if (walking) walkPhase += moved * StepsPerBlock;\n"
SP_PHASE_NEW = "    if (walking) walkPhase += moved * StepsPerBlock * (climbing ? 0.6f : 1.0f);\n"

SP_DRAW_POSE_OLD = ('    // In the air the legs stay almost still, spread out.\n'
                    '    poseLegs(walkPhase, walkBlend * (grounded ? 1.0f : 0.35f),\n'
                    '             legYaw.data(), legRoll.data());\n')
SP_DRAW_POSE_NEW = '''    const float pitchBlend = dying ? 0.0f : climbBlend;
    // In the air the legs stay almost still, spread out - but not while climbing.
    const float legAmount = grounded ? 1.0f : 0.35f + 0.65f * pitchBlend;
    poseLegs(walkPhase, walkBlend * legAmount, pitchBlend, legYaw.data(), legRoll.data());
'''

SP_DRAW_CALL_OLD = ("    model->draw(shaderProgram, position, yaw, pitch.data(), pitch.size(), flash, roll,\n"
                    "                legYaw.data(), legRoll.data());\n")
SP_DRAW_CALL_NEW = '''    // Climbing: tilt the body around its middle (thorax height, a little behind it), lift
    // it so the abdomen does not sink into the floor and push it toward the wall.
    model->draw(shaderProgram, position, yaw, pitch.data(), pitch.size(), flash, roll,
                legYaw.data(), legRoll.data(),
                -ClimbPitchDegrees * ClimbPitchSign * pitchBlend,
                Vec3{0.0f, 9.0f / 16.0f, -2.0f / 16.0f},
                Vec3{0.0f, 0.4f * pitchBlend, 0.15f * pitchBlend});
'''


def build():
    texts = {}
    for key, path in TARGETS.items():
        if not path.exists():
            raise PatchError(f"{path} not found - run this from the project root.")
        texts[key] = path.read_text(encoding="utf-8")

    if "turnAround" not in texts["Spider.cpp"] or "partYaw" not in texts["SkinModel.hpp"]:
        raise PatchError("The earlier patches are missing - run apply_spider_fix.py, "
                         "apply_spider_ai.py and apply_spider_wander.py first.")
    if "climbBlend" in texts["Spider.cpp"]:
        raise PatchError("Spider.cpp already has climbBlend - the patch looks already applied.")

    texts["Spider.hpp"] = sub(texts["Spider.hpp"], HPP_OLD, HPP_NEW, "Spider.hpp")

    t = texts["SkinModel.hpp"]
    t = sub(t, SKIN_HPP_COMMENT_OLD, SKIN_HPP_COMMENT_NEW, "SkinModel.hpp")
    t = sub(t, SKIN_HPP_SIG_OLD, SKIN_HPP_SIG_NEW, "SkinModel.hpp")
    texts["SkinModel.hpp"] = t

    t = texts["SkinModel.cpp"]
    t = sub(t, SKIN_CPP_SIG_OLD, SKIN_CPP_SIG_NEW, "SkinModel.cpp")
    t = sub(t, SKIN_CPP_BASE_OLD, SKIN_CPP_BASE_NEW, "SkinModel.cpp")
    texts["SkinModel.cpp"] = t

    t = texts["Spider.cpp"]
    t = sub(t, SP_INCLUDE_OLD, SP_INCLUDE_NEW, "Spider.cpp")
    t = sub(t, SP_CONST_OLD, SP_CONST_NEW, "Spider.cpp")
    t = sub(t, SP_HELPER_OLD, SP_HELPER_NEW, "Spider.cpp")
    t = sub(t, SP_POSE_OLD, SP_POSE_NEW, "Spider.cpp")
    t = sub(t, SP_UPDATE_OLD, SP_UPDATE_NEW, "Spider.cpp")
    t = sub(t, SP_PHASE_OLD, SP_PHASE_NEW, "Spider.cpp")
    t = sub(t, SP_DRAW_POSE_OLD, SP_DRAW_POSE_NEW, "Spider.cpp")
    t = sub(t, SP_DRAW_CALL_OLD, SP_DRAW_CALL_NEW, "Spider.cpp")
    texts["Spider.cpp"] = t
    return texts


def revert():
    if not BACKUP.exists():
        print("No .spider_climb_backup/ folder - nothing to revert.")
        return 1
    for key, path in TARGETS.items():
        saved = BACKUP / key
        if saved.exists():
            shutil.copy2(saved, path)
            print(f"restored  {path}")
    print("Done. Rebuild the project.")
    return 0


def apply():
    if not SRC.is_dir():
        print("Run this from the project root (the folder that contains src/).")
        return 1
    try:
        texts = build()
    except PatchError as error:
        print("PATCH ABORTED - no file was changed.\n" + str(error))
        return 1
    BACKUP.mkdir(exist_ok=True)
    for key, path in TARGETS.items():
        shutil.copy2(path, BACKUP / key)
        path.write_text(texts[key], encoding="utf-8")
        print(f"patched   {path}")
    print("\nDone. Rebuild the project.")
    return 0


if __name__ == "__main__":
    sys.exit(revert() if "--revert" in sys.argv else apply())
