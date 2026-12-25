#!/usr/bin/env python3
"""apply_crossbow.py - الكروسبو في يد المغير (المرحلة 1، المظهر فقط).

  * الكروسبو يُبنى من بكسلات أيقونته (مكعب لكل بكسل) بنفس طريقة قوس الهيكل العظمي،
    ويُعرض كما يُرى من الأعلى: الفوّهة للأمام والقوس معترض.
  * 5 حالات: عادي، ثلاث مراحل شحن (pulling_0/1/2)، ومحمَّل بسهم (crossbow_arrow).
    تتبع حالة المغير (crossbowChargeTicks / crossbowCharged) التي كتبتها قاعدة الهجوم.
  * ذراعا المغير دائمًا في وضع حمل الكروسبو، ويميل الكروسبو مع نظر رأسه.

الأصول المطلوبة (استخرجتها):
    assets/textures/items/crossbow_standby.png, crossbow_pulling_0/1/2.png, crossbow_arrow.png
(بدونها يعمل المغير بلا كروسبو ولا أخطاء.)

الاستخدام (من مجلد المشروع):
    python3 apply_crossbow.py [مجلد المشروع]
يحتاج apply_pillager.py مطبّقًا قبله. يحفظ نسخة احتياطية .before_crossbow.

إن بدا الكروسبو مائلًا بالاتجاه الخاطئ: غيّر إشارة CrossbowTurnDegrees في PillagerModel.hpp.
"""
import shutil
import sys
from pathlib import Path

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
folder = root / "src" / "entities" / "mobs" / "hostile" / "pillager"
paths = {name: folder / name for name in ("Pillager.cpp", "Pillager.hpp", "PillagerModel.cpp", "PillagerModel.hpp")}
for name, path in paths.items():
    if not path.exists():
        sys.exit(f"لم أجد {path} - طبّق apply_pillager.py أولًا.")

model_hpp_old = paths["PillagerModel.hpp"].read_text(encoding="utf-8")
if "CrossbowAim" in model_hpp_old:
    sys.exit("الكروسبو مضاف من قبل. لا شيء لفعله.")

MODEL_HPP = r"""#pragma once

#include "entities/render/SkinModel.hpp"

// PILLAGER: the illager model (64 x 64 skin, assets/textures/entity/illager/pillager.png)
// with the crossbow built from one small cube per opaque pixel of the crossbow icon (like the
// skeleton's bow). The crossbow has five looks (CrossbowFrame), each its own model.
namespace PillagerModel {

// CrossbowAim: a node at the shoulders, pitched with the head like the arms.
// CrossbowTurn: a node in the middle of the crossbow that lays the icon flat and points it
// forward (the icon is seen from above). Both are invisible; the cubes follow them.
enum Part {
    Head,
    Nose,
    Body,
    Jacket,
    RightArm,
    LeftArm,
    RightLeg,
    LeftLeg,
    CrossbowAim,
    CrossbowTurn,
    PartCount
};

enum CrossbowFrame { Standby, Pulling0, Pulling1, Pulling2, Loaded, CrossbowFrameCount };

// Yaw of CrossbowTurn: the icon's muzzle points up-left, so it is turned 45 degrees to point
// forward. If it points diagonally the wrong way in game, flip the sign (45.0f).
constexpr float CrossbowTurnDegrees = -45.0f;
// The arms hold the crossbow 5.7 degrees below horizontal (Minecraft's hold pose).
constexpr float CrossbowTiltDegrees = 5.7f;

// Call while the OpenGL context is current.
bool initialize();
void shutdown();
// A frame that could not be built falls back to the pillager without a crossbow.
const SkinModel* get(int crossbowFrame = Standby);

} // namespace PillagerModel
"""

MODEL_CPP = r"""#include "entities/mobs/hostile/pillager/PillagerModel.hpp"

#include "TextureAtlas.hpp"

#include <array>
#include <cstddef>
#include <iostream>
#include <memory>
#include <vector>

namespace {

constexpr float PixelScale = 0.9375f / 16.0f; // same as ZombieModel / VillagerModel
constexpr const char* SkinPath = "assets/textures/entity/illager/pillager.png";
constexpr const char* CrossbowPaths[PillagerModel::CrossbowFrameCount] = {
    "assets/textures/items/crossbow_standby.png", "assets/textures/items/crossbow_pulling_0.png",
    "assets/textures/items/crossbow_pulling_1.png", "assets/textures/items/crossbow_pulling_2.png",
    "assets/textures/items/crossbow_arrow.png"};

// Where the middle of the crossbow sits between the two hands (skin pixels, Y up, +Z forward),
// and how big one icon pixel is (Minecraft shows a held item at 0.9 of its size).
constexpr float CenterX = -1.3f;
constexpr float CenterY = 21.0f;
constexpr float CenterZ = 10.0f;
constexpr float CrossbowPixel = 0.9f;
constexpr float VoxelGap = 0.05f; // inflate -0.05 on each side: cubes of exactly 0.9 px

// Every cube gets a 4 x 2 px area of the skin (the box layout of a 1 x 1 x 1 cube) filled with
// its colour. The skin is made 64 x 128: the pillager on top, the cubes from v = 64 down.
constexpr int VoxelFirstV = 64;
constexpr int VoxelsPerRow = 16;
constexpr int MaxVoxels = ((128 - VoxelFirstV) / 2) * VoxelsPerRow;

struct Voxel {
    int column{0};
    int row{0};
    unsigned char rgba[4]{0, 0, 0, 0};
};

std::unique_ptr<SkinModel> plainModel; // no crossbow
std::array<std::unique_ptr<SkinModel>, PillagerModel::CrossbowFrameCount> crossbowModels;

// The opaque pixels of a 16 x 16 icon. False if the file cannot be read.
bool loadVoxels(const char* path, std::vector<Voxel>& out) {
    LoadedImage icon;
    if (!loadPngRgba(path, icon) || icon.width != 16 || icon.height != 16)
        return false;
    out.clear();
    for (int row = 0; row < 16; ++row) {
        for (int column = 0; column < 16; ++column) {
            const unsigned char* pixel =
                &icon.rgba[(static_cast<std::size_t>(row) * 16 + column) * 4];
            if (pixel[3] < 128)
                continue;
            if (static_cast<int>(out.size()) >= MaxVoxels)
                break;
            Voxel voxel;
            voxel.column = column;
            voxel.row = row;
            for (int c = 0; c < 4; ++c)
                voxel.rgba[c] = pixel[c];
            voxel.rgba[3] = 255;
            out.push_back(voxel);
        }
    }
    return !out.empty();
}

// Skin pixels, Y up, the model faces +Z (see ModelPart.hpp). Vanilla IllagerModel values
// (Y down, faces -Z) converted like VillagerModel: y' = -y, z' = -z.
std::vector<ModelPart> pillagerParts(const std::vector<Voxel>* voxels) {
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

    // The two crossbow nodes: zero size (inflate -0.5 on a 1 px box); they only carry rotations.
    parts[PillagerModel::CrossbowAim] = {
        {0.0f, 22.0f, 0.0f}, {-0.5f, -0.5f, -0.5f}, {0.5f, 0.5f, 0.5f}, 0, 0, -0.5f};
    parts[PillagerModel::CrossbowTurn] = {
        {CenterX, CenterY, CenterZ}, {-0.5f, -0.5f, -0.5f}, {0.5f, 0.5f, 0.5f}, 0, 0, -0.5f,
        false, 1.0f, PillagerModel::CrossbowAim};
    if (voxels == nullptr)
        return parts;

    // One cube per pixel, laid out like the icon seen from above (the icon's right is the
    // model's right = -X, its up is forward = +Z), centred on the middle of the pixels.
    float centreU = 0.0f;
    float centreV = 0.0f;
    for (const Voxel& voxel : *voxels) {
        centreU += static_cast<float>(voxel.column) - 7.5f;
        centreV += 7.5f - static_cast<float>(voxel.row);
    }
    centreU /= static_cast<float>(voxels->size());
    centreV /= static_cast<float>(voxels->size());
    for (std::size_t i = 0; i < voxels->size(); ++i) {
        const Voxel& voxel = (*voxels)[i];
        const float u = static_cast<float>(voxel.column) - 7.5f - centreU;
        const float v = 7.5f - static_cast<float>(voxel.row) - centreV;
        const int skinU = static_cast<int>(i % VoxelsPerRow) * 4;
        const int skinV = VoxelFirstV + static_cast<int>(i / VoxelsPerRow) * 2;
        ModelPart cube = {{CenterX - u * CrossbowPixel, CenterY, CenterZ + v * CrossbowPixel},
                          {-0.5f, -0.5f, -0.5f},
                          {0.5f, 0.5f, 0.5f},
                          skinU,
                          skinV};
        cube.inflate = -VoxelGap;
        cube.parent = PillagerModel::CrossbowTurn;
        parts.push_back(cube);
    }
    return parts;
}

// The pillager skin on top (64 x 64), the colour of each cube below it (64 x 128).
bool buildSkinWithVoxels(const std::vector<Voxel>& voxels, LoadedImage& out) {
    LoadedImage skin;
    if (!loadPngRgba(SkinPath, skin) || skin.width != 64 || skin.height != 64)
        return false;
    out.width = 64;
    out.height = 128;
    out.rgba.assign(static_cast<std::size_t>(64) * 128 * 4, 0);
    for (std::size_t i = 0; i < static_cast<std::size_t>(64) * 64 * 4; ++i)
        out.rgba[i] = skin.rgba[i];
    for (std::size_t i = 0; i < voxels.size(); ++i) {
        const int u = static_cast<int>(i % VoxelsPerRow) * 4;
        const int v = VoxelFirstV + static_cast<int>(i / VoxelsPerRow) * 2;
        for (int y = 0; y < 2; ++y) {
            for (int x = 0; x < 4; ++x) {
                unsigned char* target =
                    &out.rgba[(static_cast<std::size_t>(v + y) * 64 + (u + x)) * 4];
                for (int c = 0; c < 4; ++c)
                    target[c] = voxels[i].rgba[c];
            }
        }
    }
    return true;
}

std::unique_ptr<SkinModel> makeCrossbowModel(const char* iconPath) {
    std::vector<Voxel> voxels;
    LoadedImage image;
    if (!loadVoxels(iconPath, voxels) || !buildSkinWithVoxels(voxels, image))
        return nullptr;
    auto model = std::make_unique<SkinModel>(image, pillagerParts(&voxels), PixelScale);
    if (!model->isValid())
        return nullptr;
    return model;
}

} // namespace

namespace PillagerModel {

bool initialize() {
    shutdown();
    plainModel = std::make_unique<SkinModel>(SkinPath, pillagerParts(nullptr), PixelScale);
    if (!plainModel->isValid()) {
        std::cerr << "Could not load pillager skin '" << SkinPath << "'\n";
        plainModel.reset();
        return false;
    }
    for (int frame = 0; frame < CrossbowFrameCount; ++frame) {
        crossbowModels[static_cast<std::size_t>(frame)] = makeCrossbowModel(CrossbowPaths[frame]);
        if (crossbowModels[static_cast<std::size_t>(frame)] == nullptr) {
            std::cerr << "Pillager crossbow icon unavailable: '" << CrossbowPaths[frame]
                      << "' (the pillager has no crossbow in that state)\n";
        }
    }
    return true;
}

void shutdown() {
    plainModel.reset();
    for (auto& model : crossbowModels)
        model.reset();
}

const SkinModel* get(int crossbowFrame) {
    if (crossbowFrame >= 0 && crossbowFrame < CrossbowFrameCount) {
        const SkinModel* model = crossbowModels[static_cast<std::size_t>(crossbowFrame)].get();
        if (model != nullptr)
            return model;
    }
    return plainModel.get();
}

} // namespace PillagerModel
"""

NEW_DRAW = r"""void Pillager::draw(GLuint shaderProgram) const {
    // CROSSBOW: standby, the three loading looks (Minecraft: pulling_1 from 58% and pulling_2
    // at 100% of the charge) and loaded with an arrow.
    int crossbowFrame = PillagerModel::Standby;
    if (!dying) {
        if (crossbowCharged) {
            crossbowFrame = PillagerModel::Loaded;
        } else if (crossbowChargeTicks > 0) {
            const float charge = static_cast<float>(crossbowChargeTicks) / 25.0f;
            crossbowFrame = charge >= 1.0f ? PillagerModel::Pulling2
                                           : (charge >= 0.58f ? PillagerModel::Pulling1
                                                              : PillagerModel::Pulling0);
        }
    }
    const SkinModel* model = PillagerModel::get(crossbowFrame);
    if (model == nullptr)
        return;

    std::array<float, PillagerModel::PartCount> angles{};
    std::array<float, PillagerModel::PartCount> yawAngles{};
    const float blend = dying ? 0.0f : walkBlend;
    const float swing = std::sin(walkPhase) * 45.0f * blend;
    angles[PillagerModel::RightLeg] = swing;
    angles[PillagerModel::LeftLeg] = -swing;

    // A pillager always carries its crossbow up: Minecraft's crossbow hold pose (yaw signs
    // flipped for our engine). Both arms point where the head looks.
    const float pitch = dying ? 0.0f : modelHeadPitch();
    angles[PillagerModel::RightArm] = -84.3f + pitch;
    angles[PillagerModel::LeftArm] = -86.0f + pitch;
    yawAngles[PillagerModel::RightArm] = 17.2f;
    yawAngles[PillagerModel::LeftArm] = -34.4f;
    // The crossbow follows the arms: pitched around the shoulders, laid flat and pointed
    // forward by the CrossbowTurn node.
    angles[PillagerModel::CrossbowAim] = pitch + PillagerModel::CrossbowTiltDegrees;
    yawAngles[PillagerModel::CrossbowTurn] = PillagerModel::CrossbowTurnDegrees;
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

cpp_path = paths["Pillager.cpp"]
cpp_text = cpp_path.read_text(encoding="utf-8")
start_marker = "void Pillager::draw(GLuint shaderProgram) const {"
if cpp_text.count(start_marker) != 1:
    sys.exit("فشل: لم أجد Pillager::draw بالشكل المتوقع. لم أعدّل شيئًا.")
new_cpp = cpp_text[: cpp_text.index(start_marker)] + NEW_DRAW

for name in ("Pillager.cpp", "PillagerModel.cpp", "PillagerModel.hpp"):
    path = paths[name]
    backup = path.with_name(path.name + ".before_crossbow")
    if not backup.exists():
        shutil.copy2(path, backup)
paths["PillagerModel.hpp"].write_text(MODEL_HPP, encoding="utf-8")
paths["PillagerModel.cpp"].write_text(MODEL_CPP, encoding="utf-8")
cpp_path.write_text(new_cpp, encoding="utf-8")

print("تم: أضفت الكروسبو إلى المغير (المظهر والشحن).")
print("  لا حاجة لتعديل CMakeLists (نفس الملفات). ابنِ المشروع.")
print("  الأصوات الحقيقية للكروسبو تأتي في الخطوة التالية بعد استخراجها.")
