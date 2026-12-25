#include "entities/mobs/passive/fish/FishModel.hpp"

#include "TextureAtlas.hpp"
#include "biomes/Biome.hpp"

#include <array>
#include <iostream>
#include <memory>
#include <string>
#include <vector>

namespace {

constexpr std::size_t VariantCount = static_cast<std::size_t>(FishModel::Variant::Count);
std::array<std::unique_ptr<SkinModel>, VariantCount> models;
std::array<std::unique_ptr<SkinModel>, 2> pufferModels; // medium, big
constexpr float PixelScale = 1.0f / 16.0f;

struct Color {
    unsigned char red;
    unsigned char green;
    unsigned char blue;
};

constexpr std::array<Color, 6> TropicalBaseColors{{{238, 174, 45},
                                                   {44, 178, 176},
                                                   {208, 77, 52},
                                                   {76, 134, 218},
                                                   {190, 65, 162},
                                                   {228, 213, 94}}};
constexpr std::array<Color, 6> TropicalPatternColors{
    {{36, 83, 196}, {237, 65, 49}, {250, 229, 88}, {231, 231, 218}, {51, 184, 90}, {243, 125, 35}}};

// Builds a part from Minecraft model coordinates (y down, model faces -Z, ground at
// y = 24). Converted to this engine: y' = 24 - y, z' = -z. `lift` raises the whole fish
// so it sits in the middle of its hitbox.
ModelPart mcPart(float px, float py, float pz, float x, float y, float z, float w, float h, float d,
                 int u, int v, float lift) {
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
    constexpr float cz = -3.5f; // centres the 15 px long fish on the entity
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
    constexpr float cz = -9.5f; // front of the body; centres the 25 px fish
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
    struct Size {
        float half;
        float height;
        float pivotY;
        int u;
        int v;
    };
    constexpr std::array<Size, 3> sizes{
        {{1.5f, 2.0f, 1.0f, 0, 27}, {2.5f, 5.0f, 2.0f, 12, 22}, {4.0f, 8.0f, 2.0f, 0, 0}}};
    const Size size = sizes[static_cast<std::size_t>(state < 0 ? 0 : (state > 2 ? 2 : state))];
    constexpr float lift = 1.0f;
    std::vector<ModelPart> parts(FishModel::PartCount);
    parts[FishModel::Body] = {{0.0f, size.pivotY + lift, 0.0f},
                              {-size.half, 0.0f, -size.half},
                              {size.half, size.height, size.half},
                              size.u,
                              size.v};
    const float finY = size.pivotY + lift + size.height * 0.5f;
    parts[FishModel::SideFinRight] = {
        {-size.half, finY, 0.0f}, {-2.0f, -1.0f, 0.0f}, {0.0f, 1.0f, 0.0f}, 26, 0};
    parts[FishModel::SideFinLeft] = {
        {size.half, finY, 0.0f}, {0.0f, -1.0f, 0.0f}, {2.0f, 1.0f, 0.0f}, 26, 3};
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
        parts[FishModel::Body] = {
            {0.0f, 5.0f, 0.0f}, {-1.0f, -1.5f, -3.0f}, {1.0f, 1.5f, 3.0f}, 0, 0};
        parts[FishModel::Tail] = {
            {0.0f, 5.0f, -3.0f}, {0.0f, -1.5f, -6.0f}, {0.0f, 1.5f, 0.0f}, 22, -6};
        parts[FishModel::DorsalFin] = {
            {0.0f, 6.0f, 3.0f}, {0.0f, 0.0f, -6.0f}, {0.0f, 3.0f, 0.0f}, 10, -6};
    } else {
        parts[FishModel::Body] = {
            {0.0f, 5.0f, 0.0f}, {-1.0f, -3.0f, -3.0f}, {1.0f, 3.0f, 3.0f}, 0, 20};
        parts[FishModel::Tail] = {
            {0.0f, 5.0f, -3.0f}, {0.0f, -3.0f, -3.0f}, {0.0f, 3.0f, 0.0f}, 21, 16};
        parts[FishModel::DorsalFin] = {
            {0.0f, 8.0f, 3.0f}, {0.0f, 0.0f, -6.0f}, {0.0f, 4.0f, 0.0f}, 20, 11};
        parts[FishModel::BottomFin] = {
            {0.0f, 2.0f, 3.0f}, {0.0f, -4.0f, -6.0f}, {0.0f, 0.0f, 0.0f}, 20, 21};
    }
    const float finY = typeB ? 5.0f : 4.0f;
    parts[FishModel::SideFinLeft] = {
        {1.0f, finY, 0.0f}, {0.0f, -1.0f, 0.0f}, {2.0f, 1.0f, 0.0f}, 2, 12};
    parts[FishModel::SideFinRight] = {
        {-1.0f, finY, 0.0f}, {-2.0f, -1.0f, 0.0f}, {0.0f, 1.0f, 0.0f}, 2, 16};
    if (typeB) { // the taller body would sink its bottom fin into the ground
        for (ModelPart& part : parts)
            part.pivot.y += 2.0f;
    }
    return parts;
}

bool makeTropicalSkin(bool typeB, std::size_t patternIndex, LoadedImage& result) {
    const std::string basePath = typeB ? "assets/textures/entity/fish/tropical_b.png"
                                       : "assets/textures/entity/fish/tropical_a.png";
    const std::string patternPath = basePath.substr(0, basePath.size() - 4) + "_pattern_" +
                                    std::to_string(patternIndex + 1) + ".png";
    LoadedImage base;
    LoadedImage pattern;
    if (!loadPngRgba(basePath, base) || !loadPngRgba(patternPath, pattern))
        return false;
    if (base.width != pattern.width || base.height != pattern.height || base.width != 32 ||
        base.height != 32) {
        std::cerr << "Fish skin and pattern dimensions do not match: '" << basePath << "' and '"
                  << patternPath << "'\n";
        return false;
    }

    const Color primary = TropicalBaseColors[patternIndex];
    const Color accent = TropicalPatternColors[(patternIndex + (typeB ? 2 : 0)) % 6];
    result = base;
    for (std::size_t pixel = 0; pixel < base.rgba.size(); pixel += 4) {
        const unsigned char alpha = base.rgba[pixel + 3];
        if (alpha == 0)
            continue;
        const unsigned int brightness = (static_cast<unsigned int>(base.rgba[pixel]) +
                                         base.rgba[pixel + 1] + base.rgba[pixel + 2]) /
                                        3U;
        const std::size_t patternPixel = pixel;
        const unsigned int maskBrightness =
            (static_cast<unsigned int>(pattern.rgba[patternPixel]) +
             pattern.rgba[patternPixel + 1] + pattern.rgba[patternPixel + 2]) /
            3U;
        const bool accented = pattern.rgba[patternPixel + 3] != 0 && maskBrightness >= 128U;
        const Color color = accented ? accent : primary;
        const unsigned int shade = accented ? maskBrightness : brightness;
        result.rgba[pixel] =
            static_cast<unsigned char>(static_cast<unsigned int>(color.red) * shade / 255U);
        result.rgba[pixel + 1] =
            static_cast<unsigned char>(static_cast<unsigned int>(color.green) * shade / 255U);
        result.rgba[pixel + 2] =
            static_cast<unsigned char>(static_cast<unsigned int>(color.blue) * shade / 255U);
        result.rgba[pixel + 3] = alpha;
    }
    return true;
}

} // namespace

namespace FishModel {

bool initialize() {
    shutdown();
    constexpr std::array<const char*, 3> paths{{"assets/textures/entity/fish/cod.png",
                                                "assets/textures/entity/fish/salmon.png",
                                                "assets/textures/entity/fish/pufferfish.png"}};
    bool loaded = true;
    for (std::size_t index = 0; index < paths.size(); ++index) {
        std::vector<ModelPart> parts;
        if (index == static_cast<std::size_t>(Variant::Salmon))
            parts = makeSalmonParts();
        else if (index == static_cast<std::size_t>(Variant::Pufferfish))
            parts = makePufferParts(0);
        else
            parts = makeCodParts();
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
            if (!pufferModels[state]->isValid())
                pufferModels[state].reset();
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
        const std::size_t variantIndex = static_cast<std::size_t>(Variant::TropicalA1) + index;
        models[variantIndex] =
            std::make_unique<SkinModel>(skin, makeTropicalParts(typeB), PixelScale);
        if (!models[variantIndex]->isValid()) {
            std::cerr << "Could not upload tropical fish skin " << index + 1 << '\n';
            models[variantIndex].reset();
            loaded = false;
        }
    }
    return loaded;
}

void shutdown() {
    for (auto& model : models)
        model.reset();
    for (auto& model : pufferModels)
        model.reset();
}

const SkinModel* get(Variant variant) {
    const std::size_t index = static_cast<std::size_t>(variant);
    if (index < models.size() && models[index] != nullptr)
        return models[index].get();
    return models[static_cast<std::size_t>(Variant::Cod)].get();
}

const SkinModel* getPuffer(int puffState) {
    if (puffState >= 1 && puffState <= 2 &&
        pufferModels[static_cast<std::size_t>(puffState - 1)] != nullptr) {
        return pufferModels[static_cast<std::size_t>(puffState - 1)].get();
    }
    return get(Variant::Pufferfish);
}

Variant variantForBiome(BiomeType biome, std::mt19937& random, bool river) {
    // FISH_WORLD: the plain water biomes (roughly vanilla).
    if (!river) {
        const int roll = std::uniform_int_distribution<int>(0, 99)(random);
        const auto tropical = [&random]() {
            return static_cast<Variant>(static_cast<std::size_t>(Variant::TropicalA1) +
                                        std::uniform_int_distribution<int>(0, 11)(random));
        };
        switch (biome) {
        case BiomeType::Ocean:
        case BiomeType::DeepOcean:
            return Variant::Cod;
        case BiomeType::ColdOcean:
        case BiomeType::DeepColdOcean:
            return roll < 80 ? Variant::Salmon : Variant::Cod;
        case BiomeType::LukewarmOcean:
        case BiomeType::DeepLukewarmOcean:
            return roll < 45 ? Variant::Cod : (roll < 80 ? tropical() : Variant::Pufferfish);
        case BiomeType::WarmOcean:
            return roll < 65 ? tropical() : Variant::Pufferfish;
        case BiomeType::River:
            return Variant::Salmon;
        default:
            break;
        }
    }
    if (river || biome == BiomeType::FrozenRiver || biome == BiomeType::FrozenOcean ||
        biome == BiomeType::DeepFrozenOcean)
        return Variant::Salmon;
    if (biome == BiomeType::Jungle || biome == BiomeType::Savanna || biome == BiomeType::Desert ||
        biome == BiomeType::Badlands) {
        const int choice = std::uniform_int_distribution<int>(0, 11)(random);
        return static_cast<Variant>(static_cast<std::size_t>(Variant::TropicalA1) + choice);
    }
    if (biome == BiomeType::Taiga || biome == BiomeType::SnowyTaiga ||
        biome == BiomeType::SnowyPlains || biome == BiomeType::Mountains ||
        biome == BiomeType::OldGrowthTaiga || biome == BiomeType::OldGrowthPineTaiga ||
        biome == BiomeType::Grove || biome == BiomeType::SnowySlopes ||
        biome == BiomeType::FrozenPeaks || biome == BiomeType::JaggedPeaks ||
        biome == BiomeType::FrozenRiver || biome == BiomeType::FrozenOcean ||
        biome == BiomeType::DeepFrozenOcean) {
        return std::bernoulli_distribution(0.7)(random) ? Variant::Salmon : Variant::Cod;
    }
    const int choice = std::uniform_int_distribution<int>(0, 99)(random);
    if (choice < 65)
        return Variant::Cod;
    if (choice < 88)
        return Variant::Salmon;
    if (choice < 95)
        return Variant::Pufferfish;
    return static_cast<Variant>(static_cast<std::size_t>(Variant::TropicalA1) +
                                std::uniform_int_distribution<int>(0, 11)(random));
}

} // namespace FishModel
