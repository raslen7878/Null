#!/usr/bin/env python3
"""
apply_hand_v2.py - first-person arm exactly like Minecraft.

Run from the project root (the folder that contains src/), after apply_hand.py:

    python3 apply_hand_v2.py            # apply
    python3 apply_hand_v2.py --revert   # restore the previous HandRenderer.hpp

What changes (only src/HandRenderer.hpp, main.cpp is NOT touched)
  * The bare arm uses Minecraft's real transform chain (position, swing
    sweep, equip lowering), so it sits and moves like in the original game.
  * Arm lighting follows Minecraft's entity lighting (lit from above, 0.4
    ambient) instead of fixed per-face numbers.
  * Second skin layer (sleeve) on 64x64 skins, always-opaque base layer.
  * Slim (Alex, 3 px) arms: automatic if the skin file name contains
    "alex"/"slim", or run the game with MINI_VOXEL_SLIM_ARM=1.
  * HD skins (128x128 ...) are mapped correctly.
  * The skin is searched in several usual places under assets/textures/.

Held blocks and item sprites are NOT changed (we do those next).
Nothing is written unless EVERY patch matches.
"""
import pathlib
import shutil
import sys

ROOT = pathlib.Path(".")
TARGET = ROOT / "src" / "HandRenderer.hpp"
BACKUP = ROOT / ".hand_v2_backup"
MARK = "armModel("  # present only after this patch


class PatchError(Exception):
    pass


def sub(text, old, new):
    found = text.count(old)
    if found != 1:
        first = old.strip().splitlines()[0][:90]
        raise PatchError(f"expected 1 match but found {found} for:\n    {first}")
    return text.replace(old, new)


# ---------------------------------------------------------------------------
HELPERS = r'''inline Mat4 handScale(float x, float y, float z) {
    Mat4 result = Mat4::identity();
    result.value[0] = x;
    result.value[5] = y;
    result.value[10] = z;
    return result;
}

inline Mat4 handRotationX(float degrees) {
    const float radians = degrees * 0.01745329251994329577f;
    const float c = std::cos(radians);
    const float s = std::sin(radians);
    Mat4 result{};
    result.value = {1.0f, 0.0f, 0.0f, 0.0f,
                    0.0f, c,    s,    0.0f,
                    0.0f, -s,   c,    0.0f,
                    0.0f, 0.0f, 0.0f, 1.0f};
    return result;
}

inline Mat4 handRotationZ(float degrees) {
    const float radians = degrees * 0.01745329251994329577f;
    const float c = std::cos(radians);
    const float s = std::sin(radians);
    Mat4 result{};
    result.value = {c,    s,    0.0f, 0.0f,
                    -s,   c,    0.0f, 0.0f,
                    0.0f, 0.0f, 1.0f, 0.0f,
                    0.0f, 0.0f, 0.0f, 1.0f};
    return result;
}
'''

OLD_HELPER = r'''inline Mat4 handScale(float x, float y, float z) {
    Mat4 result = Mat4::identity();
    result.value[0] = x;
    result.value[5] = y;
    result.value[10] = z;
    return result;
}
'''

OLD_POSE = r'''        // Bare arm.
        static constexpr float ArmWidth = 0.27f;
        static constexpr float ArmLength = 0.85f;
        static constexpr float ArmX = 0.80f;
        static constexpr float ArmY = -0.74f;
        static constexpr float ArmZ = -0.62f;
        static constexpr float ArmYaw = 16.0f;
        static constexpr float ArmPitch = 112.0f;
        static constexpr float ArmRoll = 8.0f;
'''
NEW_POSE = r'''        // Bare arm: Minecraft's own numbers (blocks, camera space).
        static constexpr float ArmShiftX = 0.64000005f;   // right
        static constexpr float ArmShiftY = -0.6f;         // down
        static constexpr float ArmShiftZ = -0.71999997f;  // forward
        static constexpr float ArmSwingYaw = 70.0f;       // sideways sweep when hitting
        static constexpr float ArmSwingRoll = -20.0f;     // twist when hitting
'''

OLD_INIT = r'''        LoadedImage image;
        if (loadPngRgba(skinPath, image)) {
            skinTexture = createTexture(image);
            skinWidth = static_cast<float>(image.width);
            skinHeight = static_cast<float>(image.height);
        }
        if (skinTexture == 0) {
            std::cerr << "Warning: player skin '" << skinPath
                      << "' not found; the hand uses plain colours\n";
        }
        return vao != 0 && vbo != 0;
'''
NEW_INIT = r'''        // The given path first, then the usual places of the default skins.
        const std::string candidates[] = {
            skinPath,
            "assets/textures/entity/player/steve.png",
            "assets/textures/entity/player/wide/steve.png",
            "assets/textures/entity/steve.png",
            "assets/textures/entity/player/slim/alex.png",
            "assets/textures/entity/alex.png"};
        LoadedImage image;
        std::string usedPath;
        for (const std::string& candidate : candidates) {
            if (candidate.empty()) continue;
            if (loadPngRgba(candidate, image)) {
                usedPath = candidate;
                break;
            }
        }
        if (!usedPath.empty()) {
            skinTexture = createTexture(image);
            skinWidth = static_cast<float>(image.width);
            skinHeight = static_cast<float>(image.height);
            slimArm = looksSlim(usedPath);
        }
        if (const char* forcedSlim = std::getenv("MINI_VOXEL_SLIM_ARM")) {
            slimArm = forcedSlim[0] == '1';
        }
        if (skinTexture == 0) {
            std::cerr << "Warning: player skin '" << skinPath
                      << "' not found; the hand uses plain colours\n";
        }
        return vao != 0 && vbo != 0;
'''

OLD_DRAW_CALL = r'''        const Call call = buildCall(held, swingProgress, equipProgress, skinTexture != 0,
                                    skinW, skinH);
'''
NEW_DRAW_CALL = r'''        const Call call = buildCall(held, swingProgress, equipProgress, skinTexture != 0,
                                    skinW, skinH, slimArm);
'''

OLD_SIG = r'''    static Call buildCall(const ItemStack& held, float swing, float equip, bool hasSkin,
                          float skinWidth, float skinHeight) {
'''
NEW_SIG = r'''    static Call buildCall(const ItemStack& held, float swing, float equip, bool hasSkin,
                          float skinWidth, float skinHeight, bool slim = false) {
'''

OLD_ARMTURN = r'''        // The bare arm punches up and across the screen instead of diving down.
        const Mat4 armSwingTurn = handRotationY(45.0f - arc * 20.0f)
            * rotationZMatrix(sweep * -20.0f) * rotationXMatrix(sweep * 30.0f)
            * handRotationY(-45.0f);

'''

OLD_ARM_BRANCH = r'''        } else if (held.empty()) {
            call.kind = Kind::Arm;
            appendArm(call.vertices, hasSkin, skinWidth, skinHeight);
            call.model = swingShift
                * translationMatrix({Pose::ArmX, Pose::ArmY, Pose::ArmZ}) * armSwingTurn
                * handRotationY(Pose::ArmYaw) * rotationXMatrix(Pose::ArmPitch)
                * rotationZMatrix(Pose::ArmRoll);
        }
'''
NEW_ARM_BRANCH = r'''        } else if (held.empty()) {
            call.kind = Kind::Arm;
            call.model = armModel(swing, equip);
            appendArm(call.vertices, hasSkin, skinWidth, skinHeight, slim, call.model);
        }
'''

OLD_MEMBERS = r'''    float skinWidth{64.0f};
    float skinHeight{64.0f};
    float swingProgress{0.0f};
'''
NEW_MEMBERS = r'''    float skinWidth{64.0f};
    float skinHeight{64.0f};
    bool slimArm{false};
    float swingProgress{0.0f};
'''

OLD_INCLUDES = r'''#include <algorithm>
#include <cmath>
#include <cstdint>
#include <iostream>
'''
NEW_INCLUDES = r'''#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <iostream>
'''

OLD_FRAG = r'''    if (tint.a > 2.5) {
        rgb = tint.rgb;                      // plain colour (no skin texture)
    } else {'''
NEW_FRAG = r'''    if (tint.a > 3.5) {
        rgb = texel.rgb;                     // skin base layer: always opaque
    } else if (tint.a > 2.5) {
        rgb = tint.rgb;                      // plain colour (no skin texture)
    } else {'''

# The whole old appendBox + appendArm region is replaced in one go.
REGION_START = "    static void appendBox(std::vector<float>& out, const float minimum[3], const float maximum[3],\n"
REGION_END = "    // ---- held block ------------------------------------------------------------\n"

NEW_REGION = r'''    // Brightness of a face, like Minecraft's entity lighting: two lights from
    // above and a 0.4 ambient floor. The normal is rotated into camera space.
    static float handLight(const Mat4& model, const float normal[3]) {
        const auto& m = model.value;
        const float x = m[0] * normal[0] + m[4] * normal[1] + m[8] * normal[2];
        const float y = m[1] * normal[0] + m[5] * normal[1] + m[9] * normal[2];
        const float z = m[2] * normal[0] + m[6] * normal[1] + m[10] * normal[2];
        const float first = std::max(0.0f, 0.16169f * x + 0.80845f * y - 0.56591f * z);
        const float second = std::max(0.0f, -0.16169f * x + 0.80845f * y + 0.56591f * z);
        return std::min(1.0f, (first + second) * 0.6f + 0.4f);
    }

    static void appendBox(std::vector<float>& out, const float minimum[3], const float maximum[3],
                          const SkinRegion regions[6], float skinWidth, float skinHeight,
                          const float tint[4], const Mat4& model) {
        constexpr int order[6] = {0, 1, 2, 2, 3, 0};
        constexpr float uvCorners[4][2] = {{0.0f, 0.0f}, {0.0f, 1.0f}, {1.0f, 1.0f}, {1.0f, 0.0f}};
        // Regions are written for the 64-wide layout; HD skins are just bigger.
        const float unit = skinWidth / 64.0f;
        const float centre[3] = {(minimum[0] + maximum[0]) * 0.5f,
                                 (minimum[1] + maximum[1]) * 0.5f,
                                 (minimum[2] + maximum[2]) * 0.5f};
        for (int face = 0; face < 6; ++face) {
            const SkinRegion& region = regions[face];
            const float u0 = region.x * unit / skinWidth;
            const float u1 = (region.x + region.width) * unit / skinWidth;
            const float vTop = region.y * unit / skinHeight;
            const float vBottom = (region.y + region.height) * unit / skinHeight;
            float corner[4][3];
            for (int index = 0; index < 4; ++index) {
                for (int axis = 0; axis < 3; ++axis) {
                    corner[index][axis] =
                        Chunk::FaceCornerOffsets[face][index][axis] > 0.5f ? maximum[axis]
                                                                           : minimum[axis];
                }
            }
            // Outward normal of this face (from its first triangle).
            const float e1[3] = {corner[1][0] - corner[0][0], corner[1][1] - corner[0][1],
                                 corner[1][2] - corner[0][2]};
            const float e2[3] = {corner[2][0] - corner[0][0], corner[2][1] - corner[0][1],
                                 corner[2][2] - corner[0][2]};
            float normal[3] = {e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2],
                               e1[0] * e2[1] - e1[1] * e2[0]};
            const float length = std::sqrt(normal[0] * normal[0] + normal[1] * normal[1]
                                           + normal[2] * normal[2]);
            if (length > 0.0f) {
                for (float& component : normal) component /= length;
            }
            const float outward = normal[0] * (corner[0][0] - centre[0])
                + normal[1] * (corner[0][1] - centre[1]) + normal[2] * (corner[0][2] - centre[2]);
            if (outward < 0.0f) {
                for (float& component : normal) component = -component;
            }
            const float shade = handLight(model, normal);
            for (int index : order) {
                pushVertex(out, corner[index], uvCorners[index][0] == 0.0f ? u0 : u1,
                           uvCorners[index][1] == 0.0f ? vBottom : vTop, tint, shade);
            }
        }
    }

    // Minecraft's first-person arm transform. Units are blocks, camera space
    // (+x right, +y up, looking down -z). The final 180 degree turn about X
    // converts this file's y-up arm into Minecraft's y-down model space.
    static Mat4 armModel(float swing, float equip) {
        constexpr float Pi = 3.14159265f;
        const float eased = 1.0f - (1.0f - equip) * (1.0f - equip);
        const float lowered = 1.0f - eased;
        const float progress = std::clamp(swing, 0.0f, 1.0f);
        const float root = std::sqrt(progress);
        const float shiftX = -0.3f * std::sin(root * Pi);
        const float shiftY = 0.4f * std::sin(root * 2.0f * Pi);
        const float shiftZ = -0.4f * std::sin(progress * Pi);
        const float sweep = std::sin(root * Pi);
        const float twist = std::sin(progress * progress * Pi);
        return translationMatrix({shiftX + Pose::ArmShiftX,
                                  shiftY + Pose::ArmShiftY - 0.6f * lowered,
                                  shiftZ + Pose::ArmShiftZ})
            * handRotationY(45.0f) * handRotationY(sweep * Pose::ArmSwingYaw)
            * handRotationZ(twist * Pose::ArmSwingRoll)
            * translationMatrix({-1.0f, 3.6f, 3.5f}) * handRotationZ(120.0f)
            * handRotationX(200.0f) * handRotationY(-135.0f)
            * translationMatrix({5.6f, 0.0f, 0.0f}) * handRotationX(180.0f);
    }

    static bool looksSlim(std::string path) {
        std::transform(path.begin(), path.end(), path.begin(), [](unsigned char c) {
            return static_cast<char>(std::tolower(c));
        });
        return path.find("alex") != std::string::npos || path.find("slim") != std::string::npos;
    }

    // The right arm: 4x12x4 px (3 px wide when slim), hanging down from the
    // shoulder (y = 0); the skin regions are the classic layout at (40,16),
    // the sleeve layer at (40,32).
    static void appendArm(std::vector<float>& out, bool hasSkin, float skinWidth,
                          float skinHeight, bool slim, const Mat4& model) {
        constexpr float px = 1.0f / 16.0f;
        const float w = slim ? 3.0f : 4.0f;
        const float minimum[3] = {(slim ? -7.0f : -8.0f) * px, (slim ? -12.5f : -12.0f) * px,
                                  -2.0f * px};
        const float maximum[3] = {-4.0f * px, (slim ? -0.5f : 0.0f) * px, 2.0f * px};
        // order: -x outer, +x inner, +y shoulder end, -y hand end, -z back, +z front
        const SkinRegion base[6] = {
            {40.0f, 20.0f, 4.0f, 12.0f},      {44.0f + w, 20.0f, 4.0f, 12.0f},
            {44.0f, 16.0f, w, 4.0f},          {44.0f + w, 16.0f, w, 4.0f},
            {48.0f + w, 20.0f, w, 12.0f},     {44.0f, 20.0f, w, 12.0f}};
        const SkinRegion sleeve[6] = {
            {40.0f, 36.0f, 4.0f, 12.0f},      {44.0f + w, 36.0f, 4.0f, 12.0f},
            {44.0f, 32.0f, w, 4.0f},          {44.0f + w, 32.0f, w, 4.0f},
            {48.0f + w, 36.0f, w, 12.0f},     {44.0f, 36.0f, w, 12.0f}};
        if (hasSkin) {
            const float opaque[4] = {1.0f, 1.0f, 1.0f, 4.0f};
            appendBox(out, minimum, maximum, base, skinWidth, skinHeight, opaque, model);
            if (skinHeight >= skinWidth) {  // 64x64 skins have a sleeve layer
                const float grow = 0.25f * px;
                const float outerMin[3] = {minimum[0] - grow, minimum[1] - grow, minimum[2] - grow};
                const float outerMax[3] = {maximum[0] + grow, maximum[1] + grow, maximum[2] + grow};
                const float overlay[4] = {1.0f, 1.0f, 1.0f, 0.0f};
                appendBox(out, outerMin, outerMax, sleeve, skinWidth, skinHeight, overlay, model);
            }
        } else {
            const float sleeveEnd = maximum[1] - (maximum[1] - minimum[1]) * 0.30f;
            const float sleeveColour[4] = {0.00f, 0.62f, 0.62f, 3.0f};
            const float skinColour[4] = {0.80f, 0.58f, 0.45f, 3.0f};
            const float sleeveMin[3] = {minimum[0], sleeveEnd, minimum[2]};
            const float skinMax[3] = {maximum[0], sleeveEnd, maximum[2]};
            appendBox(out, sleeveMin, maximum, base, skinWidth, skinHeight, sleeveColour, model);
            appendBox(out, minimum, skinMax, base, skinWidth, skinHeight, skinColour, model);
        }
    }

'''


def patch(text):
    if MARK in text:
        raise PatchError("this patch looks already applied (armModel exists).")
    text = sub(text, OLD_INCLUDES, NEW_INCLUDES)
    text = sub(text, OLD_HELPER, HELPERS)
    text = sub(text, OLD_POSE, NEW_POSE)
    text = sub(text, OLD_INIT, NEW_INIT)
    text = sub(text, OLD_DRAW_CALL, NEW_DRAW_CALL)
    text = sub(text, OLD_SIG, NEW_SIG)
    text = sub(text, OLD_ARMTURN, "")
    text = sub(text, OLD_ARM_BRANCH, NEW_ARM_BRANCH)
    text = sub(text, OLD_MEMBERS, NEW_MEMBERS)
    text = sub(text, OLD_FRAG, NEW_FRAG)
    start = text.find(REGION_START)
    end = text.find(REGION_END)
    if start < 0 or end < 0 or end < start or text.count(REGION_START) != 1:
        raise PatchError("could not locate appendBox/appendArm.")
    return text[:start] + NEW_REGION + text[end:]


def revert():
    saved = BACKUP / "HandRenderer.hpp"
    if not saved.exists():
        print("No .hand_v2_backup/ folder - nothing to revert.")
        return 1
    shutil.copy2(saved, TARGET)
    print("restored  src/HandRenderer.hpp\nDone. Rebuild the project.")
    return 0


def apply():
    if not TARGET.exists():
        print("src/HandRenderer.hpp not found. Run from the project root "
              "(and run apply_hand.py first).")
        return 1
    original = TARGET.read_text(encoding="utf-8")
    try:
        patched = patch(original)
    except PatchError as error:
        print("PATCH ABORTED - no file was changed.\n" + str(error))
        print("\nHandRenderer.hpp differs from what this script expects; send it to me.")
        return 1
    BACKUP.mkdir(exist_ok=True)
    shutil.copy2(TARGET, BACKUP / "HandRenderer.hpp")
    TARGET.write_text(patched, encoding="utf-8")
    print("patched   src/HandRenderer.hpp")
    print("\nDone. Rebuild the project.")
    return 0


if __name__ == "__main__":
    sys.exit(revert() if "--revert" in sys.argv else apply())
