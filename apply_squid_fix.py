#!/usr/bin/env python3
"""Fixes the squid: correct Minecraft proportions + UV layout, radial tentacle yaw.
Run from the project root. Backups: *.before_squid_fix"""
import shutil, sys, os

base = "src/entities/mobs/passive/squid/"
model_path = base + "SquidModel.cpp"
squid_path = base + "Squid.cpp"

# ---------------------------------------------------------------- SquidModel.cpp
model = open(model_path, encoding="utf-8").read()
start = model.index("std::vector<ModelPart> makeParts(bool baby) {")
end = model.index("namespace SquidModel {")
# keep the closing "}\n\n" of the anonymous namespace that precedes `namespace SquidModel`
new_make_parts = r'''std::vector<ModelPart> makeParts(bool baby) {
    // Adult skin is 64x32: body 12x16x12 at (0,0), tentacles 2x18x2 at (48,0).
    // Baby skin is 32x32:  body 8x8x8 at (0,0),    tentacles 2x6x2 at (0,18).
    // Y is up and pivots are relative to the feet. Tentacles hang down from the body.
    const float bodyHalf = baby ? 4.0f : 6.0f;
    const float bodyHalfHeight = baby ? 4.0f : 8.0f;
    const float tentacleLength = baby ? 6.0f : 18.0f;
    const float ring = baby ? 3.0f : 5.0f;
    const float tentaclePivotY = baby ? 6.0f : 12.0f;
    const float bodyPivotY = tentaclePivotY + (baby ? 4.0f : 8.0f);

    std::vector<ModelPart> parts(SquidModel::PartCount);
    parts[SquidModel::Body] = {{0.0f, bodyPivotY, 0.0f},
                               {-bodyHalf, -bodyHalfHeight, -bodyHalf},
                               {bodyHalf, bodyHalfHeight, bodyHalf}, 0, 0};
    for (std::size_t index = 0; index < 8; ++index) {
        const float angle = static_cast<float>(index) * 6.28318530718f / 8.0f;
        parts[SquidModel::Tentacle0 + index] = {
            {std::cos(angle) * ring, tentaclePivotY, std::sin(angle) * ring},
            {-1.0f, -tentacleLength, -1.0f}, {1.0f, 0.0f, 1.0f},
            baby ? 0 : 48, baby ? 18 : 0
        };
    }
    return parts;
}

}

'''
model = model[:start] + new_make_parts + model[end:]
if "#include <cmath>" not in model:
    model = model.replace("#include <array>", "#include <array>\n#include <cmath>", 1)
shutil.copyfile(model_path, model_path + ".before_squid_fix")
open(model_path, "w", encoding="utf-8").write(model)

# ---------------------------------------------------------------- Squid.cpp
squid = open(squid_path, encoding="utf-8").read()
old_loop_start = squid.index("    std::array<float, SquidModel::PartCount> angles{};")
old_loop_end = squid.index("    const float progress = deathProgress();")
new_loop = r'''    std::array<float, SquidModel::PartCount> angles{};
    std::array<float, SquidModel::PartCount> partYaw{};
    const float movement = dying ? 0.0f : std::clamp(
        std::sqrt(velocity.x * velocity.x + velocity.z * velocity.z), 0.0f, 1.0f);
    // If the tentacles lean INTO the body instead of out, change this to +1.0f.
    constexpr float OutwardSign = -1.0f;
    for (std::size_t leg = 0; leg < 8; ++leg) {
        const float phase = animationPhase + static_cast<float>(leg) * 0.785398f;
        // Each tentacle is yawed so its local +Z points away from the body centre,
        // then swung forward/back around X (like Minecraft's squid).
        partYaw[SquidModel::Tentacle0 + leg] = 90.0f - static_cast<float>(leg) * 45.0f;
        angles[SquidModel::Tentacle0 + leg] = OutwardSign
            * (10.0f + std::sin(phase) * (12.0f + movement * 18.0f));
    }

'''
squid = squid[:old_loop_start] + new_loop + squid[old_loop_end:]
squid = squid.replace("    const float scale = modelScale();",
                      "    // The baby model is already built at baby size.\n"
                      "    const float scale = isBaby() ? 1.0f : modelScale();", 1)
squid = squid.replace("nullptr, nullptr, pitch, Vec3{0.0f, 0.6f, 0.0f},",
                      "partYaw.data(), nullptr, pitch, Vec3{0.0f, isBaby() ? 0.6f : 1.25f, 0.0f},", 1)
shutil.copyfile(squid_path, squid_path + ".before_squid_fix")
open(squid_path, "w", encoding="utf-8").write(squid)
print("OK: squid fixed")
