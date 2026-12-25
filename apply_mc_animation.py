#!/usr/bin/env python3
"""Minecraft-style models and swim animations for cod, salmon, pufferfish, tropical fish
and squid. Run from the project root. Every changed file is first copied to
<file>.before_mc_anim.

  * ModelPart gets an optional `parent` (child parts follow their parent's rotation)
  * SkinModel::draw honours it
  * Fish / FishModel / Squid are rewritten (cod, salmon, pufferfish models from the skin
    layouts; tail/body wiggle, squid jet pulses and leaning like Minecraft)
Note: this also contains the tropical-fish changes, so apply_tropical_fish_fix.py is not
needed before it.
"""
import os, shutil

def backup(path):
    if not os.path.exists(path + ".before_mc_anim"):
        shutil.copyfile(path, path + ".before_mc_anim")

def write(path, text):
    backup(path)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    print("wrote", path)

def patch(path, old, new):
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    if new in text:
        print("already patched:", path); return
    assert old in text, "anchor not found in " + path + ": " + old[:50]
    backup(path)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text.replace(old, new, 1))
    print("patched", path)

# ---- ModelPart: optional parent
patch("src/entities/render/ModelPart.hpp",
      "    float uvScale = 1.0f;\n};",
      "    float uvScale = 1.0f;\n"
      "    int parent = -1;  // index of a part this one follows (must come earlier in the list)\n};")

# ---- SkinModel::draw: child parts inherit the parent's transform
sm = "src/entities/render/SkinModel.cpp"
patch(sm,
      "    for (std::size_t index = 0; index < parts.size(); ++index) {\n        const float angle = index < angleCount",
      "    std::vector<Mat4> locals(parts.size(), Mat4::identity());\n"
      "    for (std::size_t index = 0; index < parts.size(); ++index) {\n        const float angle = index < angleCount")
patch(sm,
      "        Mat4 local = translationMatrix(parts[index].pivot * scale);\n",
      "        Mat4 local = translationMatrix(parts[index].pivot * scale);\n"
      "        const int parentIndex = parts[index].parent;\n"
      "        if (parentIndex >= 0 && static_cast<std::size_t>(parentIndex) < index) {\n"
      "            const Vec3 parentPivot = parts[static_cast<std::size_t>(parentIndex)].pivot;\n"
      "            const Vec3 relative{parts[index].pivot.x - parentPivot.x,\n"
      "                                parts[index].pivot.y - parentPivot.y,\n"
      "                                parts[index].pivot.z - parentPivot.z};\n"
      "            local = multiply(locals[static_cast<std::size_t>(parentIndex)],\n"
      "                             translationMatrix(relative * scale));\n"
      "        }\n")
patch(sm,
      "        local = multiply(local, rotationXMatrix(angle));\n        const Mat4 model = multiply(base, local);",
      "        local = multiply(local, rotationXMatrix(angle));\n        locals[index] = local;\n"
      "        const Mat4 model = multiply(base, local);")

write('src/entities/mobs/passive/fish/FishModel.hpp', r'''#pragma once

#include "entities/render/SkinModel.hpp"

#include <cstddef>
#include <random>

enum class BiomeType;

namespace FishModel {

enum class Variant : std::size_t {
    Cod,
    Salmon,
    Pufferfish,
    TropicalA1,
    TropicalA2,
    TropicalA3,
    TropicalA4,
    TropicalA5,
    TropicalA6,
    TropicalB1,
    TropicalB2,
    TropicalB3,
    TropicalB4,
    TropicalB5,
    TropicalB6,
    Count
};

// Order matters: a part's parent (ModelPart::parent) must come before it.
enum Part {
    Body, BodyBack, Head, Nose, Tail, DorsalFin, SideFinLeft, SideFinRight, BottomFin,
    PartCount
};

bool initialize();
void shutdown();
const SkinModel* get(Variant variant);
// Pufferfish come in three sizes: 0 = small, 1 = medium, 2 = fully puffed.
const SkinModel* getPuffer(int puffState);
Variant variantForBiome(BiomeType biome, std::mt19937& random, bool river = false);

}
''')
write('src/entities/mobs/passive/fish/FishModel.cpp', r'''#include "entities/mobs/passive/fish/FishModel.hpp"

#include "TextureAtlas.hpp"
#include "biomes/Biome.hpp"

#include <array>
#include <iostream>
#include <memory>
#include <string>
#include <vector>

namespace {

constexpr std::size_t VariantCount =
    static_cast<std::size_t>(FishModel::Variant::Count);
std::array<std::unique_ptr<SkinModel>, VariantCount> models;
std::array<std::unique_ptr<SkinModel>, 2> pufferModels;  // medium, big
constexpr float PixelScale = 1.0f / 16.0f;

struct Color {
    unsigned char red;
    unsigned char green;
    unsigned char blue;
};

constexpr std::array<Color, 6> TropicalBaseColors{{
    {238, 174, 45}, {44, 178, 176}, {208, 77, 52},
    {76, 134, 218}, {190, 65, 162}, {228, 213, 94}
}};
constexpr std::array<Color, 6> TropicalPatternColors{{
    {36, 83, 196}, {237, 65, 49}, {250, 229, 88},
    {231, 231, 218}, {51, 184, 90}, {243, 125, 35}
}};

// Builds a part from Minecraft model coordinates (y down, model faces -Z, ground at
// y = 24). Converted to this engine: y' = 24 - y, z' = -z. `lift` raises the whole fish
// so it sits in the middle of its hitbox.
ModelPart mcPart(float px, float py, float pz, float x, float y, float z,
                 float w, float h, float d, int u, int v, float lift) {
    ModelPart part{};
    part.pivot = Vec3{px, 24.0f - py + lift, -pz};
    part.boxMin = Vec3{x, -(y + h), -(z + d)};
    part.boxMax = Vec3{x + w, -y, -z};
    part.u = u;
    part.v = v;
    return part;
}

// Cod: skin 32x32. body 2x4x7 @(0,0), head 2x4x3 @(11,0), nose 2x3x1 @(0,0),
// fins 2x0x2 @(22,1)/(22,4), tail 0x4x4 @(22,3), dorsal 0x1x6 @(20,-6).
std::vector<ModelPart> makeCodParts() {
    constexpr float lift = 1.5f;
    constexpr float cz = -3.5f;  // centres the 15 px long fish on the entity
    std::vector<ModelPart> parts(FishModel::PartCount);
    parts[FishModel::Body] = mcPart(0, 22, cz, -1, -2, 0, 2, 4, 7, 0, 0, lift);
    parts[FishModel::Head] = mcPart(0, 22, cz, -1, -2, -3, 2, 4, 3, 11, 0, lift);
    parts[FishModel::Nose] = mcPart(0, 22, cz, -1, -2, -4, 2, 3, 1, 0, 0, lift);
    parts[FishModel::SideFinRight] = mcPart(-1, 23, cz, -2, 0, -1, 2, 0, 2, 22, 1, lift);
    parts[FishModel::SideFinLeft] = mcPart(1, 23, cz, 0, 0, -1, 2, 0, 2, 22, 4, lift);
    parts[FishModel::Tail] = mcPart(0, 22, cz + 7, 0, -2, 0, 0, 4, 4, 22, 3, lift);
    parts[FishModel::DorsalFin] = mcPart(0, 20, cz, 0, -1, -1, 0, 1, 6, 20, -6, lift);
    return parts;
}

// Salmon: skin 32x32. front body 3x5x8 @(0,0), back body 3x5x8 @(0,13),
// head 2x4x3 @(22,0), tail 0x5x6 @(20,10). The back body, tail and dorsal fin swing
// together (ModelPart::parent).
std::vector<ModelPart> makeSalmonParts() {
    constexpr float lift = 1.5f;
    constexpr float cz = -9.5f;  // front of the body; centres the 25 px fish
    std::vector<ModelPart> parts(FishModel::PartCount);
    parts[FishModel::Body] = mcPart(0, 20, cz, -1.5f, -2.5f, 0, 3, 5, 8, 0, 0, lift);
    parts[FishModel::Head] = mcPart(0, 20, cz, -1, -2, -3, 2, 4, 3, 22, 0, lift);
    parts[FishModel::BodyBack] = mcPart(0, 20, cz + 8, -1.5f, -2.5f, 0, 3, 5, 8, 0, 13, lift);
    parts[FishModel::Tail] = mcPart(0, 20, cz + 16, 0, -2.5f, 0, 0, 5, 6, 20, 10, lift);
    parts[FishModel::Tail].parent = FishModel::BodyBack;
    parts[FishModel::DorsalFin] = mcPart(0, 17.5f, cz + 10.5f, 0, -3, 0, 0, 3, 3, 19, -3, lift);
    parts[FishModel::DorsalFin].parent = FishModel::BodyBack;
    parts[FishModel::SideFinRight] = mcPart(-1.5f, 21.5f, cz + 2, -2, 0, 0, 2, 2, 0, 0, 0, lift);
    parts[FishModel::SideFinLeft] = mcPart(1.5f, 21.5f, cz + 2, 0, 0, 0, 2, 2, 0, 4, 0, lift);
    return parts;
}

// Pufferfish: skin 32x32 holds three bodies: big 8x8x8 @(0,0), medium 5x5x5 @(12,22),
// small 3x2x3 @(0,27). The eyes are painted on the body; blue fins are 2x2 @(26,0)/(26,3).
std::vector<ModelPart> makePufferParts(int state) {
    struct Size { float half; float height; float pivotY; int u; int v; };
    constexpr std::array<Size, 3> sizes{{
        {1.5f, 2.0f, 1.0f, 0, 27}, {2.5f, 5.0f, 2.0f, 12, 22}, {4.0f, 8.0f, 2.0f, 0, 0}
    }};
    const Size size = sizes[static_cast<std::size_t>(state < 0 ? 0 : (state > 2 ? 2 : state))];
    constexpr float lift = 1.0f;
    std::vector<ModelPart> parts(FishModel::PartCount);
    parts[FishModel::Body] = {{0.0f, size.pivotY + lift, 0.0f},
                              {-size.half, 0.0f, -size.half},
                              {size.half, size.height, size.half}, size.u, size.v};
    const float finY = size.pivotY + lift + size.height * 0.5f;
    parts[FishModel::SideFinRight] = {{-size.half, finY, 0.0f}, {-2.0f, -1.0f, 0.0f},
                                      {0.0f, 1.0f, 0.0f}, 26, 0};
    parts[FishModel::SideFinLeft] = {{size.half, finY, 0.0f}, {0.0f, -1.0f, 0.0f},
                                     {2.0f, 1.0f, 0.0f}, 26, 3};
    return parts;
}

// Tropical fish, converted from Minecraft's models (y down, facing -Z) to this engine
// (y up, facing +Z): y' = 24 - y, z' = -z. Skins are 32x32:
//   type A (kob):     body 2x3x6 @ (0,0),  tail 0x3x6 @ (22,-6), dorsal 0x3x6 @ (10,-6)
//   type B (flopper): body 2x6x6 @ (0,20), tail 0x6x3 @ (21,16), dorsal 0x4x6 @ (20,11),
//                     bottom fin 0x4x6 @ (20,21)
//   both: left fin 2x2x0 @ (2,12), right fin 2x2x0 @ (2,16)
std::vector<ModelPart> makeTropicalParts(bool typeB) {
    std::vector<ModelPart> parts(FishModel::PartCount);
    if (!typeB) {
        parts[FishModel::Body] = {{0.0f, 5.0f, 0.0f}, {-1.0f, -1.5f, -3.0f},
                                  {1.0f, 1.5f, 3.0f}, 0, 0};
        parts[FishModel::Tail] = {{0.0f, 5.0f, -3.0f}, {0.0f, -1.5f, -6.0f},
                                  {0.0f, 1.5f, 0.0f}, 22, -6};
        parts[FishModel::DorsalFin] = {{0.0f, 6.0f, 3.0f}, {0.0f, 0.0f, -6.0f},
                                       {0.0f, 3.0f, 0.0f}, 10, -6};
    } else {
        parts[FishModel::Body] = {{0.0f, 5.0f, 0.0f}, {-1.0f, -3.0f, -3.0f},
                                  {1.0f, 3.0f, 3.0f}, 0, 20};
        parts[FishModel::Tail] = {{0.0f, 5.0f, -3.0f}, {0.0f, -3.0f, -3.0f},
                                  {0.0f, 3.0f, 0.0f}, 21, 16};
        parts[FishModel::DorsalFin] = {{0.0f, 8.0f, 3.0f}, {0.0f, 0.0f, -6.0f},
                                       {0.0f, 4.0f, 0.0f}, 20, 11};
        parts[FishModel::BottomFin] = {{0.0f, 2.0f, 3.0f}, {0.0f, -4.0f, -6.0f},
                                       {0.0f, 0.0f, 0.0f}, 20, 21};
    }
    const float finY = typeB ? 5.0f : 4.0f;
    parts[FishModel::SideFinLeft] = {{1.0f, finY, 0.0f}, {0.0f, -1.0f, 0.0f},
                                     {2.0f, 1.0f, 0.0f}, 2, 12};
    parts[FishModel::SideFinRight] = {{-1.0f, finY, 0.0f}, {-2.0f, -1.0f, 0.0f},
                                      {0.0f, 1.0f, 0.0f}, 2, 16};
    if (typeB) {  // the taller body would sink its bottom fin into the ground
        for (ModelPart& part : parts) part.pivot.y += 2.0f;
    }
    return parts;
}

bool makeTropicalSkin(bool typeB, std::size_t patternIndex, LoadedImage& result) {
    const std::string basePath = typeB
        ? "assets/textures/entity/fish/tropical_b.png"
        : "assets/textures/entity/fish/tropical_a.png";
    const std::string patternPath = basePath.substr(0, basePath.size() - 4)
        + "_pattern_" + std::to_string(patternIndex + 1) + ".png";
    LoadedImage base;
    LoadedImage pattern;
    if (!loadPngRgba(basePath, base) || !loadPngRgba(patternPath, pattern)) return false;
    if (base.width != pattern.width || base.height != pattern.height
        || base.width != 32 || base.height != 32) {
        std::cerr << "Fish skin and pattern dimensions do not match: '"
                  << basePath << "' and '" << patternPath << "'\n";
        return false;
    }

    const Color primary = TropicalBaseColors[patternIndex];
    const Color accent = TropicalPatternColors[(patternIndex + (typeB ? 2 : 0)) % 6];
    result = base;
    for (std::size_t pixel = 0; pixel < base.rgba.size(); pixel += 4) {
        const unsigned char alpha = base.rgba[pixel + 3];
        if (alpha == 0) continue;
        const unsigned int brightness =
            (static_cast<unsigned int>(base.rgba[pixel])
             + base.rgba[pixel + 1] + base.rgba[pixel + 2]) / 3U;
        const std::size_t patternPixel = pixel;
        const unsigned int maskBrightness =
            (static_cast<unsigned int>(pattern.rgba[patternPixel])
             + pattern.rgba[patternPixel + 1] + pattern.rgba[patternPixel + 2]) / 3U;
        const bool accented = pattern.rgba[patternPixel + 3] != 0
            && maskBrightness >= 128U;
        const Color color = accented ? accent : primary;
        const unsigned int shade = accented ? maskBrightness : brightness;
        result.rgba[pixel] = static_cast<unsigned char>(
            static_cast<unsigned int>(color.red) * shade / 255U);
        result.rgba[pixel + 1] = static_cast<unsigned char>(
            static_cast<unsigned int>(color.green) * shade / 255U);
        result.rgba[pixel + 2] = static_cast<unsigned char>(
            static_cast<unsigned int>(color.blue) * shade / 255U);
        result.rgba[pixel + 3] = alpha;
    }
    return true;
}

}

namespace FishModel {

bool initialize() {
    shutdown();
    constexpr std::array<const char*, 3> paths{{
        "assets/textures/entity/fish/cod.png",
        "assets/textures/entity/fish/salmon.png",
        "assets/textures/entity/fish/pufferfish.png"
    }};
    bool loaded = true;
    for (std::size_t index = 0; index < paths.size(); ++index) {
        std::vector<ModelPart> parts;
        if (index == static_cast<std::size_t>(Variant::Salmon)) parts = makeSalmonParts();
        else if (index == static_cast<std::size_t>(Variant::Pufferfish)) parts = makePufferParts(0);
        else parts = makeCodParts();
        models[index] = std::make_unique<SkinModel>(paths[index], std::move(parts), PixelScale);
        if (!models[index]->isValid()) {
            std::cerr << "Could not load fish skin '" << paths[index] << "'\n";
            models[index].reset();
            loaded = false;
        }
    }
    if (models[static_cast<std::size_t>(Variant::Pufferfish)] != nullptr) {
        for (std::size_t state = 0; state < pufferModels.size(); ++state) {
            pufferModels[state] = std::make_unique<SkinModel>(
                paths[2], makePufferParts(static_cast<int>(state) + 1), PixelScale);
            if (!pufferModels[state]->isValid()) pufferModels[state].reset();
        }
    }
    for (std::size_t index = 0; index < 12; ++index) {
        const bool typeB = index >= 6;
        const std::size_t patternIndex = index % 6;
        LoadedImage skin;
        if (!makeTropicalSkin(typeB, patternIndex, skin)) {
            loaded = false;
            continue;
        }
        const std::size_t variantIndex =
            static_cast<std::size_t>(Variant::TropicalA1) + index;
        models[variantIndex] = std::make_unique<SkinModel>(
            skin, makeTropicalParts(typeB), PixelScale);
        if (!models[variantIndex]->isValid()) {
            std::cerr << "Could not upload tropical fish skin " << index + 1 << '\n';
            models[variantIndex].reset();
            loaded = false;
        }
    }
    return loaded;
}

void shutdown() {
    for (auto& model : models) model.reset();
    for (auto& model : pufferModels) model.reset();
}

const SkinModel* get(Variant variant) {
    const std::size_t index = static_cast<std::size_t>(variant);
    if (index < models.size() && models[index] != nullptr) return models[index].get();
    return models[static_cast<std::size_t>(Variant::Cod)].get();
}

const SkinModel* getPuffer(int puffState) {
    if (puffState >= 1 && puffState <= 2
        && pufferModels[static_cast<std::size_t>(puffState - 1)] != nullptr) {
        return pufferModels[static_cast<std::size_t>(puffState - 1)].get();
    }
    return get(Variant::Pufferfish);
}

Variant variantForBiome(BiomeType biome, std::mt19937& random, bool river) {
    if (river) {
        return std::bernoulli_distribution(0.45)(random) ? Variant::Salmon : Variant::Cod;
    }
    if (biome == BiomeType::Jungle || biome == BiomeType::Savanna
        || biome == BiomeType::Desert || biome == BiomeType::Badlands) {
        const int choice = std::uniform_int_distribution<int>(0, 11)(random);
        return static_cast<Variant>(
            static_cast<std::size_t>(Variant::TropicalA1) + choice);
    }
    if (biome == BiomeType::Taiga || biome == BiomeType::SnowyTaiga
        || biome == BiomeType::SnowyTundra || biome == BiomeType::Mountains
        || biome == BiomeType::OldGrowthTaiga) {
        return std::bernoulli_distribution(0.7)(random) ? Variant::Salmon : Variant::Cod;
    }
    const int choice = std::uniform_int_distribution<int>(0, 99)(random);
    if (choice < 65) return Variant::Cod;
    if (choice < 88) return Variant::Salmon;
    if (choice < 95) return Variant::Pufferfish;
    return static_cast<Variant>(
        static_cast<std::size_t>(Variant::TropicalA1)
        + std::uniform_int_distribution<int>(0, 11)(random));
}

}
''')
write('src/entities/mobs/passive/fish/Fish.hpp', r'''#pragma once

#include "entities/core/Entity.hpp"
#include "entities/mobs/passive/fish/FishModel.hpp"

class Fish : public Entity {
public:
    explicit Fish(Vec3 feetPosition, FishModel::Variant fishVariant);

    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    MobType mobType() const override { return MobType::Fish; }

private:
    FishModel::Variant variant;
    Vec3 swimDirection{0.0f, 0.0f, 1.0f};
    float directionTimer{0.0f};
    float soundTimer{0.0f};
    float animationPhase{0.0f};
    float swimBlend{0.0f};
    float puffAmount{0.0f};
    float flopTimer{0.0f};
    bool inWater{true};
};
''')
write('src/entities/mobs/passive/fish/Fish.cpp', r'''#include "entities/mobs/passive/fish/Fish.hpp"

#include "World.hpp"
#include "entities/core/EntityPhysics.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

constexpr float Pi = 3.14159265f;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

bool submergedAt(const World& world, Vec3 position, float height) {
    const int x = static_cast<int>(std::floor(position.x));
    const int z = static_cast<int>(std::floor(position.z));
    const int footY = static_cast<int>(std::floor(position.y + 0.08f));
    const int headY = static_cast<int>(std::floor(position.y + height * 0.85f));
    Block foot = Block::Air;
    Block head = Block::Air;
    return world.tryGetBlockAtWorld(x, footY, z, foot)
        && world.tryGetBlockAtWorld(x, headY, z, head)
        && isWaterBlock(foot) && isWaterBlock(head);
}

}

Fish::Fish(Vec3 feetPosition, FishModel::Variant fishVariant)
    : Entity(feetPosition, fishVariant == FishModel::Variant::Pufferfish ? 0.7f : 0.55f,
             fishVariant == FishModel::Variant::Pufferfish ? 0.65f : 0.45f, 3.0f),
      variant(fishVariant), directionTimer(randomRange(0.5f, 2.5f)),
      soundTimer(randomRange(3.0f, 7.0f)), flopTimer(randomRange(0.2f, 0.8f)) {
    yaw = randomRange(-180.0f, 180.0f);
}

void Fish::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::FishDeath : MobSound::FishHurt);
}

void Fish::update(World& world, Vec3 playerPosition, float deltaTime) {
    const float dx = position.x - playerPosition.x;
    const float dz = position.z - playerPosition.z;
    if (dx * dx + dz * dz > 80.0f * 80.0f) {
        dead = true;
        return;
    }
    if (dying) {
        velocity.x = 0.0f;
        velocity.z = 0.0f;
        EntityPhysics::step(world, *this, deltaTime);
        return;
    }

    const bool submerged = submergedAt(world, position, height);
    if (!submerged) {
        velocity.x *= 0.94f;
        velocity.z *= 0.94f;
        flopTimer -= deltaTime;
        if (grounded && flopTimer <= 0.0f) {
            velocity.y = 3.2f;
            velocity.x = randomRange(-1.3f, 1.3f);
            velocity.z = randomRange(-1.3f, 1.3f);
            flopTimer = randomRange(0.55f, 1.0f);
            pendingSounds.push_back(MobSound::FishFlop);
        }
        EntityPhysics::step(world, *this, deltaTime);
        inWater = false;
        animationPhase += deltaTime * 12.0f * 1.7f;
        return;
    }
    inWater = true;

    directionTimer -= deltaTime;
    const float distanceSquared = dx * dx + dz * dz;
    if (directionTimer <= 0.0f || distanceSquared < 25.0f) {
        if (distanceSquared < 25.0f) {
            const float distance = std::max(std::sqrt(distanceSquared), 0.001f);
            swimDirection = {dx / distance, randomRange(-0.2f, 0.2f), dz / distance};
        } else {
            const float angle = randomRange(-Pi, Pi);
            swimDirection = {std::sin(angle), randomRange(-0.35f, 0.35f),
                             std::cos(angle)};
        }
        const float length = std::sqrt(swimDirection.x * swimDirection.x
            + swimDirection.y * swimDirection.y + swimDirection.z * swimDirection.z);
        swimDirection.x /= length;
        swimDirection.y /= length;
        swimDirection.z /= length;
        directionTimer = randomRange(1.0f, 3.0f);
    }

    const float speed = variant == FishModel::Variant::Salmon ? 1.15f : 0.9f;
    const float blend = std::min(1.0f, deltaTime * 2.5f);
    velocity.x += (swimDirection.x * speed - velocity.x) * blend;
    velocity.y += (swimDirection.y * speed - velocity.y) * blend;
    velocity.z += (swimDirection.z * speed - velocity.z) * blend;

    const Vec3 previous = position;
    const float dt = std::clamp(deltaTime, 0.0f, 0.05f);
    EntityPhysics::moveAxis(world, position, 0, velocity.x * dt, width, height);
    EntityPhysics::moveAxis(world, position, 1, velocity.y * dt, width, height);
    EntityPhysics::moveAxis(world, position, 2, velocity.z * dt, width, height);
    if (!submergedAt(world, position, height)) {
        position = previous;
        swimDirection = {-swimDirection.x, -swimDirection.y, -swimDirection.z};
        velocity.x = swimDirection.x * speed;
        velocity.y = swimDirection.y * speed;
        velocity.z = swimDirection.z * speed;
        directionTimer = 0.4f;
    }
    // Turn smoothly towards the swimming direction instead of snapping.
    if (velocity.x * velocity.x + velocity.z * velocity.z > 0.0004f) {
        const float targetYaw = std::atan2(velocity.x, velocity.z) * 57.29577951f;
        float difference = targetYaw - yaw;
        while (difference > 180.0f) difference -= 360.0f;
        while (difference < -180.0f) difference += 360.0f;
        yaw += difference * std::min(1.0f, deltaTime * 8.0f);
    }
    // Minecraft: sin(0.6 * ageInTicks) with 20 ticks per second = 12 rad/s.
    animationPhase += deltaTime * 12.0f;
    swimBlend = 1.0f;

    soundTimer -= deltaTime;
    if (soundTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::FishSwim);
        soundTimer = randomRange(6.0f, 11.0f);
    }
    if (variant == FishModel::Variant::Pufferfish) {
        const float targetPuff = distanceSquared < 36.0f ? 1.0f : 0.0f;
        puffAmount += (targetPuff - puffAmount) * std::min(1.0f, deltaTime * 2.0f);
    }
}

void Fish::draw(GLuint shaderProgram) const {
    const bool puffer = variant == FishModel::Variant::Pufferfish;
    const bool salmon = variant == FishModel::Variant::Salmon;
    const bool tropical = variant >= FishModel::Variant::TropicalA1;
    const int puffState = puffAmount > 0.66f ? 2 : (puffAmount > 0.33f ? 1 : 0);
    const SkinModel* model = puffer ? FishModel::getPuffer(puffState)
                                    : FishModel::get(variant);
    if (model == nullptr) return;

    constexpr float RadToDeg = 57.29577951f;
    // If the side fins point INTO the body instead of drooping outwards, flip FinRoll
    // (cod/salmon/puffer) or FinSplay (tropical) to a negative number.
    constexpr float FinRoll = 45.0f;
    constexpr float FinSplay = 40.0f;

    std::array<float, FishModel::PartCount> angles{};
    std::array<float, FishModel::PartCount> partYaw{};
    std::array<float, FishModel::PartCount> partRoll{};
    const float animate = dying ? 0.0f : 1.0f;
    const float phase = animationPhase;

    if (salmon) {
        // Minecraft: bodyBack.yRot = -f * 0.25 * sin(f1 * 0.6 * age); the tail and the
        // dorsal fin are children of the back body and follow it.
        const float amplitude = inWater ? 1.0f : 1.3f;
        const float rate = inWater ? 1.0f : 1.7f;
        partYaw[FishModel::BodyBack] =
            -amplitude * 0.25f * RadToDeg * std::sin(rate * phase) * animate;
        partRoll[FishModel::SideFinRight] = FinRoll;
        partRoll[FishModel::SideFinLeft] = -FinRoll;
    } else if (puffer) {
        // Minecraft: fin.zRot = -0.2 + 0.4 * sin(0.2 * age); 0.2 rad per tick = 4 rad/s.
        const float flap = (-0.2f + 0.4f * std::sin(phase / 3.0f)) * RadToDeg * animate;
        partRoll[FishModel::SideFinRight] = FinRoll * 0.5f + flap;
        partRoll[FishModel::SideFinLeft] = -FinRoll * 0.5f - flap;
    } else {
        // Minecraft: tail.yRot = -f * 0.45 * sin(0.6 * age), f = 1.5 out of water.
        const float amplitude = inWater ? 1.0f : 1.5f;
        partYaw[FishModel::Tail] =
            -amplitude * 0.45f * RadToDeg * std::sin(phase) * animate;
        if (tropical) {
            partYaw[FishModel::SideFinLeft] = -FinSplay;
            partYaw[FishModel::SideFinRight] = FinSplay;
        } else {
            partRoll[FishModel::SideFinRight] = FinRoll;
            partRoll[FishModel::SideFinLeft] = -FinRoll;
        }
    }

    // Minecraft also yaws the whole fish by 4.3 * sin(0.6 * age) while it swims.
    const float wiggle = puffer ? 0.0f : 4.3f * std::sin(phase) * animate;
    const float pitch = std::clamp(-velocity.y * 12.0f, -25.0f, 25.0f);
    const float progress = deathProgress();
    const float roll = -90.0f * std::sqrt(std::min(1.0f, progress * 1.6f));
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress)
                              : hurtTimer / Entity::HurtDuration;
    model->draw(shaderProgram, position, yaw + wiggle, angles.data(), angles.size(), flash,
                roll, partYaw.data(), partRoll.data(), pitch, Vec3{0.0f, 0.15f, 0.0f},
                Vec3{0.0f, 0.0f, 0.0f}, Vec3{1.0f, 1.0f, 1.0f});
}
''')
write('src/entities/mobs/passive/squid/Squid.hpp', r'''#pragma once

#include "entities/core/Entity.hpp"

class Squid : public Entity {
public:
    explicit Squid(Vec3 feetPosition, bool baby = false);

    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    MobType mobType() const override { return MobType::Squid; }

private:
    Vec3 swimDirection{0.0f, 0.0f, 1.0f};
    float directionTimer{0.0f};
    float animationPhase{0.0f};
    float outOfWaterTimer{0.0f};
    // Minecraft's jet-propulsion cycle: the tentacles swing out and the squid pushes
    // forward during each pulse, then it relaxes and glides.
    float tentacleMovement{0.0f};  // 0 .. 2*pi
    float tentacleSpeed{0.15f};    // radians per tick (20 ticks per second)
    float tentacleAngle{0.0f};     // radians
    float thrust{0.0f};            // 0 .. 1
    float bodyPitch{0.0f};         // degrees
};
''')
write('src/entities/mobs/passive/squid/Squid.cpp', r'''#include "entities/mobs/passive/squid/Squid.hpp"

#include "World.hpp"
#include "entities/core/EntityPhysics.hpp"
#include "entities/mobs/passive/squid/SquidModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

constexpr float Pi = 3.14159265f;
constexpr float TwoPi = 6.28318531f;
constexpr float RadToDeg = 57.29577951f;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

bool submergedAt(const World& world, Vec3 position, float height) {
    const int x = static_cast<int>(std::floor(position.x));
    const int z = static_cast<int>(std::floor(position.z));
    const int footY = static_cast<int>(std::floor(position.y + 0.08f));
    const int headY = static_cast<int>(std::floor(position.y + height * 0.85f));
    Block foot = Block::Air;
    Block head = Block::Air;
    return world.tryGetBlockAtWorld(x, footY, z, foot)
        && world.tryGetBlockAtWorld(x, headY, z, head)
        && isWaterBlock(foot) && isWaterBlock(head);
}

}

Squid::Squid(Vec3 feetPosition, bool baby)
    : Entity(feetPosition, 0.95f, 1.5f, 10.0f),
      directionTimer(randomRange(0.5f, 2.0f)) {
    if (baby) startAsBaby();
    yaw = randomRange(-180.0f, 180.0f);
    tentacleMovement = randomRange(0.0f, TwoPi);
    tentacleSpeed = 0.2f / (randomRange(0.0f, 1.0f) + 1.0f);
}

void Squid::update(World& world, Vec3 playerPosition, float deltaTime) {
    const float dx = position.x - playerPosition.x;
    const float dz = position.z - playerPosition.z;
    if (dx * dx + dz * dz > 80.0f * 80.0f) {
        dead = true;
        return;
    }
    if (dying) {
        velocity.x = 0.0f;
        velocity.z = 0.0f;
        EntityPhysics::step(world, *this, deltaTime);
        return;
    }
    advanceGrowth(deltaTime);

    if (!submergedAt(world, position, height)) {
        outOfWaterTimer += deltaTime;
        velocity.x *= 0.9f;
        velocity.z *= 0.9f;
        tentacleAngle = 0.0f;
        EntityPhysics::step(world, *this, deltaTime);
        if (outOfWaterTimer > 5.0f) dead = true;
        return;
    }
    outOfWaterTimer = 0.0f;

    directionTimer -= deltaTime;
    if (directionTimer <= 0.0f) {
        const float angle = randomRange(-Pi, Pi);
        swimDirection = {std::sin(angle), randomRange(-0.3f, 0.3f), std::cos(angle)};
        const float length = std::sqrt(swimDirection.x * swimDirection.x
            + swimDirection.y * swimDirection.y + swimDirection.z * swimDirection.z);
        swimDirection.x /= length;
        swimDirection.y /= length;
        swimDirection.z /= length;
        directionTimer = randomRange(3.0f, 8.0f);
    }

    // ---- Minecraft's squid pulse (Squid.aiStep) ----
    const float ticks = deltaTime * 20.0f;
    tentacleMovement += tentacleSpeed * ticks;
    if (tentacleMovement >= TwoPi) {
        tentacleMovement -= TwoPi;
        tentacleSpeed = 0.2f / (randomRange(0.0f, 1.0f) + 1.0f);
    }
    if (tentacleMovement < Pi) {
        const float phase = tentacleMovement / Pi;
        tentacleAngle = std::sin(phase * phase * Pi) * Pi * 0.25f;
        if (phase > 0.75f) {
            thrust = 1.0f;
        } else {
            thrust *= std::pow(0.8f, ticks);
        }
    } else {
        tentacleAngle = 0.0f;
        thrust *= std::pow(0.9f, ticks);
    }

    constexpr float PeakSpeed = 2.2f;  // blocks per second at full thrust
    const float speed = thrust * PeakSpeed;
    velocity.x = swimDirection.x * speed;
    velocity.y = swimDirection.y * speed;
    velocity.z = swimDirection.z * speed;

    const Vec3 previous = position;
    const float dt = std::clamp(deltaTime, 0.0f, 0.05f);
    EntityPhysics::moveAxis(world, position, 0, velocity.x * dt, width, height);
    EntityPhysics::moveAxis(world, position, 1, velocity.y * dt, width, height);
    EntityPhysics::moveAxis(world, position, 2, velocity.z * dt, width, height);
    if (!submergedAt(world, position, height)) {
        position = previous;
        swimDirection = {-swimDirection.x, -swimDirection.y, -swimDirection.z};
        directionTimer = randomRange(1.0f, 3.0f);
    }

    // Face the swimming direction smoothly, and lean forward while pushing
    // (Minecraft tilts the body towards its movement).
    const float targetYaw = std::atan2(swimDirection.x, swimDirection.z) * RadToDeg;
    float difference = targetYaw - yaw;
    while (difference > 180.0f) difference -= 360.0f;
    while (difference < -180.0f) difference += 360.0f;
    yaw += difference * std::min(1.0f, deltaTime * 3.0f);

    const float horizontal = std::sqrt(swimDirection.x * swimDirection.x
                                       + swimDirection.z * swimDirection.z);
    const float lean = std::min(100.0f,
        std::atan2(horizontal, swimDirection.y) * RadToDeg);
    const float targetPitch = lean * std::clamp(thrust * 3.0f, 0.0f, 1.0f);
    bodyPitch += (targetPitch - bodyPitch) * std::min(1.0f, deltaTime * 2.0f);
    animationPhase += deltaTime * 5.0f;
}

void Squid::draw(GLuint shaderProgram) const {
    const SkinModel* model = SquidModel::get(isBaby());
    if (model == nullptr) return;

    std::array<float, SquidModel::PartCount> angles{};
    std::array<float, SquidModel::PartCount> partYaw{};
    // If the tentacles lean INTO the body instead of out, change this to +1.0f.
    constexpr float OutwardSign = -1.0f;
    for (std::size_t leg = 0; leg < 8; ++leg) {
        // Each tentacle is yawed so its local +Z points away from the body centre.
        // Minecraft gives every tentacle the same swing angle.
        partYaw[SquidModel::Tentacle0 + leg] = 90.0f - static_cast<float>(leg) * 45.0f;
        angles[SquidModel::Tentacle0 + leg] = OutwardSign * tentacleAngle * RadToDeg;
    }

    const float progress = deathProgress();
    const float roll = -90.0f * std::sqrt(std::min(1.0f, progress * 1.6f));
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress)
                              : hurtTimer / Entity::HurtDuration;
    // The baby model is already built at baby size.
    const float scale = isBaby() ? 1.0f : modelScale();
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                partYaw.data(), nullptr, bodyPitch,
                Vec3{0.0f, isBaby() ? 0.6f : 1.25f, 0.0f},
                Vec3{0.0f, 0.0f, 0.0f}, Vec3{scale, scale, scale});
}
''')
print("OK: Minecraft-style fish and squid animation installed")
