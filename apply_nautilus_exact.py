#!/usr/bin/env python3
"""apply_nautilus_exact.py - the nautilus model ported 1:1 from Minecraft's NautilusModel.java.

Run from the project root (after apply_nautilus.py; it replaces what
apply_nautilus_model.py / apply_nautilus_tweak.py did):  python3 apply_nautilus_exact.py

The real model (from the decompiled NautilusModel.java you sent):
  * SHELL = three cubes: upper 14x10x16 (0,0), lower 14x8x20 (0,26) and a 14x8 plane (48,26)
    -> a complete, nearly cubic shell, 18 pixels tall;
  * BODY (head) = 10x8x14 at (0,54) plus a 10x8 plane at (0,76);
  * MOUTH = three small boxes at the rear end of the head: upper 10x4x4 (54,54), inner 6x4x4
    (54,70) and lower 10x4x4 (54,62). These are the "tentacles": the ragged faces you saw.
  * the swimming animation opens and closes the mouth: the upper mouth turns +30 degrees,
    the lower one -30 (one cycle per second at full speed), like in the game.
  * baby (64x64): the same structure at half size, with its own coordinates.
The shell leads; the head and the mouth trail behind it.

Rewritten / patched (backups *.before_nautilus_exact):
    NautilusModel.hpp, NautilusModel.cpp (rewritten), Nautilus.cpp (draw only)
Skipped on purpose: the body stretching and head turning of the vanilla animation
(this renderer scales a whole model, not single parts).
Nothing is written unless every edit can be applied.
"""
import shutil
import sys
from pathlib import Path

SKIP_DIRS = {"savanna_pack", "tests", "tools", ".git", "__pycache__", "node_modules"}

MODEL_HPP = r'''#pragma once

#include "entities/render/SkinModel.hpp"

namespace NautilusModel {

// The same parts for the adult and the baby (see NautilusModel.java).
enum Part {
    ShellUpper, ShellLower, ShellPlane,
    Head, HeadPlane,
    UpperMouth, InnerMouth, LowerMouth,
    PartCount
};

bool initialize();
void shutdown();
const SkinModel* get();
// nullptr if the baby skin is missing (the baby then uses the adult model, scaled down).
const SkinModel* getBaby();

}
'''

MODEL_CPP = r'''#include "entities/mobs/passive/nautilus/NautilusModel.hpp"

#include <iostream>
#include <memory>
#include <vector>

namespace {

std::unique_ptr<SkinModel> adultModel;
std::unique_ptr<SkinModel> babyModel;
constexpr float PixelScale = 1.0f / 16.0f;

// Minecraft's NautilusModel converted to this project's frame (y up, +z = the way it
// swims; vanilla is y down and front = -z). Pivots are relative to the feet and the
// centre of the model; boxes are relative to their pivot. The shell leads, the head and
// the mouth trail behind. The mouth boxes sit inside the rear end of the head box (as in
// the game) and are only seen through the open back while the mouth moves.

// Adult (skin 128x128).
std::vector<ModelPart> adultParts() {
    std::vector<ModelPart> parts(NautilusModel::PartCount);
    parts[NautilusModel::ShellUpper] = {{0.0f, 8.0f, 5.65f}, {-7.0f, 0.0f, -9.0f},
                                        {7.0f, 10.0f, 7.0f}, 0, 0};
    parts[NautilusModel::ShellLower] = {{0.0f, 8.0f, 5.65f}, {-7.0f, -8.0f, -13.0f},
                                        {7.0f, 0.0f, 7.0f}, 0, 26};
    parts[NautilusModel::ShellPlane] = {{0.0f, 8.0f, 5.65f}, {-7.0f, -8.0f, -6.0f},
                                        {7.0f, 0.0f, -6.0f}, 48, 26};
    parts[NautilusModel::Head] = {{0.0f, 3.5f, -1.65f}, {-5.0f, -3.49f, -11.0f},
                                  {5.0f, 4.51f, 3.0f}, 0, 54};
    parts[NautilusModel::HeadPlane] = {{0.0f, 3.5f, -1.65f}, {-5.0f, -3.49f, -7.0f},
                                       {5.0f, 4.51f, -7.0f}, 0, 76};
    parts[NautilusModel::UpperMouth] = {{0.0f, 6.01f, -8.65f}, {-5.0f, -2.0f, -4.0f},
                                        {5.0f, 2.0f, 0.0f}, 54, 54, -0.001f};
    parts[NautilusModel::InnerMouth] = {{0.0f, 4.01f, -9.15f}, {-3.0f, -2.0f, -3.5f},
                                        {3.0f, 2.0f, 0.5f}, 54, 70};
    parts[NautilusModel::LowerMouth] = {{0.0f, 2.01f, -8.65f}, {-5.0f, -2.02f, -4.0f},
                                        {5.0f, 1.98f, 0.0f}, 54, 62, -0.001f};
    return parts;
}

// Baby (skin 64x64).
std::vector<ModelPart> babyParts() {
    std::vector<ModelPart> parts(NautilusModel::PartCount);
    parts[NautilusModel::ShellUpper] = {{2.5f, 4.0f, 5.0f}, {-6.0f, 0.0f, -6.0f},
                                        {1.0f, 4.0f, 1.0f}, 0, 0};
    parts[NautilusModel::ShellLower] = {{2.5f, 4.0f, 5.0f}, {-6.0f, -4.0f, -8.0f},
                                        {1.0f, 0.0f, 1.0f}, 0, 11};
    parts[NautilusModel::ShellPlane] = {{2.5f, 4.0f, 5.0f}, {-6.0f, -4.0f, -5.0f},
                                        {1.0f, 0.0f, -5.0f}, 23, 11};
    parts[NautilusModel::Head] = {{0.0f, 1.0f, 0.0f}, {-2.5f, -0.99f, -6.0f},
                                  {2.5f, 3.01f, 1.0f}, 0, 24};
    parts[NautilusModel::HeadPlane] = {{0.0f, 1.0f, 0.0f}, {-2.5f, -0.99f, -4.1f},
                                       {2.5f, 3.01f, -4.1f}, 0, 35};
    parts[NautilusModel::UpperMouth] = {{0.0f, 3.01f, -3.9f}, {-2.5f, -1.0f, -2.0f},
                                        {2.5f, 1.0f, 0.0f}, 24, 24, -0.001f};
    parts[NautilusModel::InnerMouth] = {{0.0f, 2.01f, -4.9f}, {-1.5f, -1.0f, -1.0f},
                                        {1.5f, 1.0f, 1.0f}, 24, 32};
    parts[NautilusModel::LowerMouth] = {{0.0f, 1.01f, -3.9f}, {-2.5f, -1.0f, -2.0f},
                                        {2.5f, 1.0f, 0.0f}, 24, 28, -0.001f};
    return parts;
}

}

namespace NautilusModel {

bool initialize() {
    shutdown();
    constexpr const char* AdultPath = "assets/textures/entity/nautilus/nautilus.png";
    constexpr const char* BabyPath = "assets/textures/entity/nautilus/nautilus_baby.png";
    bool ok = true;
    adultModel = std::make_unique<SkinModel>(AdultPath, adultParts(), PixelScale);
    if (!adultModel->isValid()) {
        std::cerr << "Could not load nautilus skin '" << AdultPath << "'\n";
        adultModel.reset();
        ok = false;
    }
    babyModel = std::make_unique<SkinModel>(BabyPath, babyParts(), PixelScale);
    if (!babyModel->isValid()) {
        std::cerr << "Could not load baby nautilus skin '" << BabyPath << "'\n";
        babyModel.reset();
    }
    return ok;
}

void shutdown() {
    adultModel.reset();
    babyModel.reset();
}

const SkinModel* get() { return adultModel.get(); }

const SkinModel* getBaby() { return babyModel.get(); }

}
'''

NEW_DRAW = r'''void Nautilus::draw(GLuint shaderProgram) const {
    const SkinModel* babyModel = isBaby() ? NautilusModel::getBaby() : nullptr;
    const SkinModel* model = babyModel != nullptr ? babyModel : NautilusModel::get();
    if (model == nullptr) return;

    // Minecraft's swimming animation: once per cycle the mouth opens (upper +30 degrees,
    // lower -30) and closes again.
    float cycle = finPhase / 6.2831853f;
    cycle -= std::floor(cycle);
    const float open = cycle < 0.5f ? cycle / 0.5f
        : (cycle < 0.75f ? 1.0f - (cycle - 0.5f) / 0.25f : 0.0f);
    std::array<float, NautilusModel::PartCount> angles{};
    angles[NautilusModel::UpperMouth] = 30.0f * open;
    angles[NautilusModel::LowerMouth] = -30.0f * open;

    const float progress = deathProgress();
    const float roll = -90.0f * std::sqrt(std::min(1.0f, progress * 1.6f));
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress)
                              : hurtTimer / Entity::HurtDuration;
    // The baby model is already half the adult's size: 1x at birth, 2x when grown.
    const float scale = babyModel != nullptr ? modelScale() * 2.0f : modelScale();
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                nullptr, nullptr, bodyPitch, Vec3{0.0f, 0.45f * scale, 0.0f},
                Vec3{0.0f, 0.0f, 0.0f}, Vec3{scale, scale, scale});
}
'''


def main():
    cpps = [p for p in Path('.').rglob('entities/mobs/passive/nautilus/Nautilus.cpp')
            if not (set(p.parts) & SKIP_DIRS)]
    if len(cpps) > 1:
        preferred = [p for p in cpps if p.parts[0] == 'src']
        if len(preferred) == 1:
            cpps = preferred
    if len(cpps) == 0:
        sys.exit('Nautilus.cpp not found - run apply_nautilus.py first (from the project root)')
    if len(cpps) > 1:
        sys.exit('Found several Nautilus.cpp, not sure which one to patch:\n  '
                 + '\n  '.join(str(p) for p in cpps)
                 + '\nMove or delete the extra copies and run this again.')
    folder = cpps[0].parent
    paths = {
        'cpp': cpps[0],
        'model_h': folder / 'NautilusModel.hpp',
        'model_cpp': folder / 'NautilusModel.cpp',
    }
    for path in paths.values():
        if not path.exists():
            sys.exit('%s not found - run apply_nautilus.py first' % path)
    if 'ShellUpper' in paths['model_h'].read_text(encoding='utf-8'):
        sys.exit('The exact nautilus model is already applied; nothing changed.')

    text = paths['cpp'].read_text(encoding='utf-8')
    start = text.find('void Nautilus::draw(GLuint shaderProgram) const {')
    if start < 0 or text.count('void Nautilus::draw(') != 1:
        sys.exit('Nautilus.cpp: draw() not found exactly once')
    text = text[:start] + NEW_DRAW
    # The baby of an older version used startAsBaby(1200.0f); make sure it is set (20 minutes).
    old_growth = '    if (baby) startAsBaby();\n    yaw = randomRange(-180.0f, 180.0f);\n'
    if text.count(old_growth) == 1:
        text = text.replace(
            old_growth,
            '    if (baby) startAsBaby(1200.0f);   // a baby nautilus grows up in 20 minutes\n'
            '    yaw = randomRange(-180.0f, 180.0f);\n')

    for path in paths.values():
        shutil.copy2(path, str(path) + '.before_nautilus_exact')
    paths['cpp'].write_text(text, encoding='utf-8')
    paths['model_h'].write_text(MODEL_HPP, encoding='utf-8')
    paths['model_cpp'].write_text(MODEL_CPP, encoding='utf-8')
    print('Patched:', *paths.values())
    print('Rebuild:  cmake --build build -j')
    print('Press V in the water (Left Shift = baby).')


if __name__ == '__main__':
    main()
