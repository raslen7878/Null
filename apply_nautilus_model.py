#!/usr/bin/env python3
"""apply_nautilus_model.py - the real nautilus model (adult + baby), shell first.

Run from the project root AFTER apply_nautilus.py:  python3 apply_nautilus_model.py

What the wiki renders and the skins show (and what this builds):
  * the nautilus moves SHELL FIRST: the soft body and the tentacles trail behind it;
  * shell: striped box 14x10x16 (skin 128x128 at 0,0), spiral on its sides;
  * head: red box 10x8x11 (3,57), an eye on each side, mostly behind the shell and
    lower than it (its front and back faces are empty in the skin: hidden / open);
  * tentacles: a 20x20x4 box (54,54) whose front face is the ragged tentacle fringe;
    it is turned to face backwards and sways while swimming;
  * baby (skin 64x64): shell 7x4x7 (0,0), head 5x4x5 (2,26), tentacles 10x10x2 (24,24).
    The baby grows up in 20 minutes (vanilla).

Rewritten / patched (backups *.before_nautilus_model):
    NautilusModel.hpp, NautilusModel.cpp (rewritten), Nautilus.cpp (draw + baby growth time)
Nothing is written unless every edit can be applied.
"""
import shutil
import sys
from pathlib import Path

SKIP_DIRS = {"savanna_pack", "tests", "tools", ".git", "__pycache__", "node_modules"}

MODEL_HPP = r'''#pragma once

#include "entities/render/SkinModel.hpp"

namespace NautilusModel {

// Adult and baby models use the same parts.
enum Part { Shell, Head, Tentacles, PartCount };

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

// Adult (skin 128x128). y is up, +z is the way it swims: the shell leads, the head and the
// tentacles trail behind (-z). The tentacle box is turned 180 degrees by Nautilus::draw so
// that its ragged front face looks backwards.
std::vector<ModelPart> adultParts() {
    std::vector<ModelPart> parts(NautilusModel::PartCount);
    parts[NautilusModel::Shell] = {{0.0f, 0.0f, 0.0f}, {-7.0f, 5.0f, -8.0f},
                                   {7.0f, 15.0f, 8.0f}, 0, 0};
    parts[NautilusModel::Head] = {{0.0f, 0.0f, 0.0f}, {-5.0f, 0.0f, -13.0f},
                                  {5.0f, 8.0f, -2.0f}, 3, 57};
    parts[NautilusModel::Tentacles] = {{0.0f, 6.0f, -15.0f}, {-10.0f, -10.0f, -2.0f},
                                       {10.0f, 10.0f, 2.0f}, 54, 54};
    return parts;
}

// Baby (skin 64x64): the same shape at about half size.
std::vector<ModelPart> babyParts() {
    std::vector<ModelPart> parts(NautilusModel::PartCount);
    parts[NautilusModel::Shell] = {{0.0f, 0.0f, 0.0f}, {-3.5f, 3.0f, -3.5f},
                                   {3.5f, 7.0f, 3.5f}, 0, 0};
    parts[NautilusModel::Head] = {{0.0f, 0.0f, 0.0f}, {-2.5f, 0.0f, -8.0f},
                                  {2.5f, 4.0f, -3.0f}, 2, 26};
    parts[NautilusModel::Tentacles] = {{0.0f, 3.0f, -9.0f}, {-5.0f, -5.0f, -1.0f},
                                       {5.0f, 5.0f, 1.0f}, 24, 24};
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

    std::array<float, NautilusModel::PartCount> angles{};
    std::array<float, NautilusModel::PartCount> partYaw{};
    // The tentacle fringe faces backwards (it swims shell first) and sways while it swims.
    const float sway = std::sin(finPhase) * (state == State::Dash ? 12.0f : 7.0f);
    partYaw[NautilusModel::Tentacles] = 180.0f + sway;
    angles[NautilusModel::Tentacles] = std::sin(finPhase * 0.7f) * 5.0f;

    const float progress = deathProgress();
    const float roll = -90.0f * std::sqrt(std::min(1.0f, progress * 1.6f));
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress)
                              : hurtTimer / Entity::HurtDuration;
    // The baby model is already about half the adult's size: 1x at birth, 2x when grown.
    const float scale = babyModel != nullptr ? modelScale() * 2.0f : modelScale();
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                partYaw.data(), nullptr, bodyPitch, Vec3{0.0f, 0.45f * scale, 0.0f},
                Vec3{0.0f, 0.0f, 0.0f}, Vec3{scale, scale, scale});
}
'''


def main():
    cpps = [p for p in Path('.').rglob('entities/mobs/passive/nautilus/Nautilus.cpp')
            if not (set(p.parts) & SKIP_DIRS)]
    if len(cpps) != 1:
        sys.exit('Nautilus.cpp not found - run apply_nautilus.py first (from the project root)')
    folder = cpps[0].parent
    paths = {
        'cpp': cpps[0],
        'model_h': folder / 'NautilusModel.hpp',
        'model_cpp': folder / 'NautilusModel.cpp',
    }
    for path in paths.values():
        if not path.exists():
            sys.exit('%s not found - run apply_nautilus.py first' % path)
    text = paths['cpp'].read_text(encoding='utf-8')
    if 'getBaby' in paths['model_h'].read_text(encoding='utf-8'):
        sys.exit('The real nautilus model is already applied; nothing changed.')

    growth_old = '    if (baby) startAsBaby();\n    yaw = randomRange(-180.0f, 180.0f);\n'
    growth_new = ('    if (baby) startAsBaby(1200.0f);   // a baby nautilus grows up in 20 minutes\n'
                  '    yaw = randomRange(-180.0f, 180.0f);\n')
    if text.count(growth_old) != 1:
        sys.exit('Nautilus.cpp: constructor anchor not found exactly once')
    text = text.replace(growth_old, growth_new)
    start = text.find('void Nautilus::draw(GLuint shaderProgram) const {')
    if start < 0 or text.count('void Nautilus::draw(') != 1:
        sys.exit('Nautilus.cpp: draw() not found exactly once')
    text = text[:start] + NEW_DRAW

    for path in paths.values():
        shutil.copy2(path, str(path) + '.before_nautilus_model')
    paths['cpp'].write_text(text, encoding='utf-8')
    paths['model_h'].write_text(MODEL_HPP, encoding='utf-8')
    paths['model_cpp'].write_text(MODEL_CPP, encoding='utf-8')
    print('Patched:', *paths.values())
    print('Rebuild:  cmake --build build -j')
    print('Press V in the water (Left Shift = baby). If the tentacles face the wrong way '
          'tell me; if the nautilus swims backwards (shell last) tell me too.')


if __name__ == '__main__':
    main()
