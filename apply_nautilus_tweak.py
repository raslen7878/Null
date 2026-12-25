#!/usr/bin/env python3
"""apply_nautilus_tweak.py - smaller and denser nautilus tentacles.

Run from the project root AFTER apply_nautilus_model.py:  python3 apply_nautilus_tweak.py

In the real game the tentacle fringe is a short, compact fan about the size of the head;
the first version drew one 20x20 ragged plane, bigger than the head and thin from the side.
Now the fringe is drawn as TWO planes crossed at 90 degrees, at 60% of their size, as a
separate small model (so only the tentacles shrink, not the shell or the head).
It still sways while swimming and faces backwards (the nautilus swims shell first).

Rewritten (backups *.before_nautilus_tweak): NautilusModel.hpp, NautilusModel.cpp
Patched   (backups *.before_nautilus_tweak): Nautilus.cpp (draw)
Tune it: TentacleScale in NautilusModel.hpp (0.6 = 60%), the pivots in NautilusModel.cpp.
Nothing is written unless every edit can be applied.
"""
import shutil
import sys
from pathlib import Path

SKIP_DIRS = {"savanna_pack", "tests", "tools", ".git", "__pycache__", "node_modules"}

MODEL_HPP = r'''#pragma once

#include "entities/render/SkinModel.hpp"

namespace NautilusModel {

// The shell and the head. The tentacle fringe is a separate small model (see below).
enum Part { Shell, Head, PartCount };
// Two ragged planes crossed at 90 degrees.
enum FringePart { FringeA, FringeB, FringePartCount };

// The fringe is drawn at this fraction of its skin size (the skin plane is 20x20 pixels).
constexpr float TentacleScale = 0.6f;

bool initialize();
void shutdown();
const SkinModel* get();
// nullptr if the baby skin is missing (the baby then uses the adult model, scaled down).
const SkinModel* getBaby();
const SkinModel* getFringe();
const SkinModel* getBabyFringe();

}
'''

MODEL_CPP = r'''#include "entities/mobs/passive/nautilus/NautilusModel.hpp"

#include <iostream>
#include <memory>
#include <vector>

namespace {

std::unique_ptr<SkinModel> adultModel;
std::unique_ptr<SkinModel> babyModel;
std::unique_ptr<SkinModel> adultFringe;
std::unique_ptr<SkinModel> babyFringe;
constexpr float PixelScale = 1.0f / 16.0f;

// Adult (skin 128x128). y is up, +z is the way it swims: the shell leads, the head trails
// behind it (-z).
std::vector<ModelPart> adultParts() {
    std::vector<ModelPart> parts(NautilusModel::PartCount);
    parts[NautilusModel::Shell] = {{0.0f, 0.0f, 0.0f}, {-7.0f, 5.0f, -8.0f},
                                   {7.0f, 15.0f, 8.0f}, 0, 0};
    parts[NautilusModel::Head] = {{0.0f, 0.0f, 0.0f}, {-5.0f, 0.0f, -13.0f},
                                  {5.0f, 8.0f, -2.0f}, 3, 57};
    return parts;
}

// Baby (skin 64x64): the same shape at about half size.
std::vector<ModelPart> babyParts() {
    std::vector<ModelPart> parts(NautilusModel::PartCount);
    parts[NautilusModel::Shell] = {{0.0f, 0.0f, 0.0f}, {-3.5f, 3.0f, -3.5f},
                                   {3.5f, 7.0f, 3.5f}, 0, 0};
    parts[NautilusModel::Head] = {{0.0f, 0.0f, 0.0f}, {-2.5f, 0.0f, -8.0f},
                                  {2.5f, 4.0f, -3.0f}, 2, 26};
    return parts;
}

// The fringe is drawn scaled by TentacleScale about the feet, so its pivot is stored
// divided by the scale: after scaling it lands at (0, wantedY, wantedZ) behind the head.
std::vector<ModelPart> fringeParts(bool baby) {
    const float inverse = 1.0f / NautilusModel::TentacleScale;
    const float wantedY = baby ? 3.0f : 6.0f;
    const float wantedZ = baby ? -8.8f : -14.5f;
    const float half = baby ? 5.0f : 10.0f;
    const float depth = baby ? 1.0f : 2.0f;
    const int u = baby ? 24 : 54;
    const int v = baby ? 24 : 54;
    std::vector<ModelPart> parts(NautilusModel::FringePartCount);
    for (std::size_t index = 0; index < parts.size(); ++index) {
        parts[index] = {{0.0f, wantedY * inverse, wantedZ * inverse},
                        {-half, -half, -depth}, {half, half, depth}, u, v};
    }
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
    adultFringe = std::make_unique<SkinModel>(AdultPath, fringeParts(false), PixelScale);
    if (!adultModel->isValid() || !adultFringe->isValid()) {
        std::cerr << "Could not load nautilus skin '" << AdultPath << "'\n";
        adultModel.reset();
        adultFringe.reset();
        ok = false;
    }
    babyModel = std::make_unique<SkinModel>(BabyPath, babyParts(), PixelScale);
    babyFringe = std::make_unique<SkinModel>(BabyPath, fringeParts(true), PixelScale);
    if (!babyModel->isValid() || !babyFringe->isValid()) {
        std::cerr << "Could not load baby nautilus skin '" << BabyPath << "'\n";
        babyModel.reset();
        babyFringe.reset();
    }
    return ok;
}

void shutdown() {
    adultModel.reset();
    babyModel.reset();
    adultFringe.reset();
    babyFringe.reset();
}

const SkinModel* get() { return adultModel.get(); }

const SkinModel* getBaby() { return babyModel.get(); }

const SkinModel* getFringe() { return adultFringe.get(); }

const SkinModel* getBabyFringe() { return babyFringe.get(); }

}
'''

NEW_DRAW = r'''void Nautilus::draw(GLuint shaderProgram) const {
    const SkinModel* babyModel = isBaby() ? NautilusModel::getBaby() : nullptr;
    const SkinModel* model = babyModel != nullptr ? babyModel : NautilusModel::get();
    if (model == nullptr) return;
    const SkinModel* fringe = babyModel != nullptr ? NautilusModel::getBabyFringe()
                                                   : NautilusModel::getFringe();

    const float progress = deathProgress();
    const float roll = -90.0f * std::sqrt(std::min(1.0f, progress * 1.6f));
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress)
                              : hurtTimer / Entity::HurtDuration;
    // The baby model is already about half the adult's size: 1x at birth, 2x when grown.
    const float scale = babyModel != nullptr ? modelScale() * 2.0f : modelScale();
    const Vec3 pitchPivot{0.0f, 0.45f * scale, 0.0f};

    std::array<float, NautilusModel::PartCount> angles{};
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                nullptr, nullptr, bodyPitch, pitchPivot,
                Vec3{0.0f, 0.0f, 0.0f}, Vec3{scale, scale, scale});

    if (fringe == nullptr) return;
    // The tentacle fringe: two planes crossed at 90 degrees, facing backwards (it swims
    // shell first), swaying while it swims.
    std::array<float, NautilusModel::FringePartCount> fringeAngles{};
    std::array<float, NautilusModel::FringePartCount> fringeYaw{};
    const float sway = std::sin(finPhase) * (state == State::Dash ? 12.0f : 7.0f);
    fringeYaw[NautilusModel::FringeA] = 180.0f + sway;
    fringeYaw[NautilusModel::FringeB] = 270.0f - sway;
    fringeAngles[NautilusModel::FringeA] = std::sin(finPhase * 0.7f) * 5.0f;
    fringeAngles[NautilusModel::FringeB] = -std::sin(finPhase * 0.7f) * 5.0f;
    const float fringeScale = scale * NautilusModel::TentacleScale;
    fringe->draw(shaderProgram, position, yaw, fringeAngles.data(), fringeAngles.size(),
                 flash, roll, fringeYaw.data(), nullptr, bodyPitch, pitchPivot,
                 Vec3{0.0f, 0.0f, 0.0f}, Vec3{fringeScale, fringeScale, fringeScale});
}
'''


def main():
    cpps = [p for p in Path('.').rglob('entities/mobs/passive/nautilus/Nautilus.cpp')
            if not (set(p.parts) & SKIP_DIRS)]
    if len(cpps) > 1:
        # Several copies (an old backup folder, for example): use the one under src/.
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
    header = paths['model_h'].read_text(encoding='utf-8')
    if 'getFringe' in header:
        sys.exit('The tentacle tweak is already applied; nothing changed.')
    if 'getBaby' not in header:
        sys.exit('Run apply_nautilus_model.py first (the real model); nothing changed.')

    text = paths['cpp'].read_text(encoding='utf-8')
    start = text.find('void Nautilus::draw(GLuint shaderProgram) const {')
    if start < 0 or text.count('void Nautilus::draw(') != 1:
        sys.exit('Nautilus.cpp: draw() not found exactly once')
    text = text[:start] + NEW_DRAW

    for path in paths.values():
        shutil.copy2(path, str(path) + '.before_nautilus_tweak')
    paths['cpp'].write_text(text, encoding='utf-8')
    paths['model_h'].write_text(MODEL_HPP, encoding='utf-8')
    paths['model_cpp'].write_text(MODEL_CPP, encoding='utf-8')
    print('Patched:', *paths.values())
    print('Rebuild:  cmake --build build -j')
    print('Too small or too big? Change TentacleScale in NautilusModel.hpp (0.6 = 60%).')


if __name__ == '__main__':
    main()
