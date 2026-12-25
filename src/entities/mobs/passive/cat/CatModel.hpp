#pragma once

// CAT model (header-only). The cat uses the ocelot shape (same boxes, same 64x32 / 32x32 skin
// layout) with its own 11 coat skins. Tamed cats get the collar painted over the skin (tinted
// with the dye colour); every (coat, kitten, collar colour) combination is built the first time it
// is drawn, so draw only while the OpenGL context is current.

#include "TextureAtlas.hpp" // loadPngRgba, LoadedImage
#include "entities/render/SkinModel.hpp"

#include <array>
#include <cstddef>
#include <filesystem>
#include <map>
#include <memory>
#include <string>
#include <vector>

namespace CatModel {

// Same part order as the ocelot. The cub has no Tail2.
enum Part {
    Body, Head, Nose, RightEar, LeftEar,
    BackRightLeg, BackLeftLeg, FrontRightLeg, FrontLeftLeg,
    Tail1, Tail2, PartCount
};

enum class Variant : std::size_t {
    Tabby, Black, Red, Siamese, BritishShorthair, Calico, Persian, Ragdoll, White, Jellie,
    AllBlack, Count
};

inline constexpr float PixelScale = 1.0f / 16.0f;
inline constexpr const char* Folder = "assets/textures/entity/cat/";
inline constexpr std::array<const char*, static_cast<std::size_t>(Variant::Count)> Names{
    "tabby", "black", "red", "siamese", "british_shorthair", "calico", "persian", "ragdoll",
    "white", "jellie", "all_black"};
// The 16 dye colours (DyeColor order); 14 = red, the default collar.
inline constexpr int DyeRgb[16][3] = {
    {249, 255, 254}, {249, 128, 29}, {199, 78, 189},  {58, 179, 218},
    {254, 216, 61},  {128, 199, 31}, {243, 139, 170}, {71, 79, 82},
    {157, 157, 151}, {22, 156, 156}, {137, 50, 184},  {60, 68, 170},
    {131, 84, 50},   {94, 124, 22},  {176, 46, 38},   {29, 29, 33}};

// Adult (64 x 32), the ocelot layout converted with (x, y, z) -> (x, 24 - y, -z): y up, front =
// +z. The body box is stored upright and turned by 90 degrees when drawn.
inline std::vector<ModelPart> makeAdultParts() {
    const Vec3 head{0.0f, 9.0f, 9.0f};
    const Vec3 tailLo{-0.5f, -8.0f, -1.0f}, tailHi{0.5f, 0.0f, 0.0f};
    std::vector<ModelPart> p(PartCount);
    p[Body] = {{0.0f, 12.0f, 10.0f}, {-2.0f, -19.0f, 2.0f}, {2.0f, -3.0f, 8.0f}, 20, 0};
    p[Head] = {head, {-2.5f, -2.5f, -2.0f}, {2.5f, 2.5f, 3.0f}, 0, 0};
    p[Nose] = {head, {-1.5f, -2.0f, 2.0f}, {1.5f, 0.0f, 4.0f}, 0, 24};
    p[RightEar] = {head, {-2.0f, 2.0f, -2.0f}, {-1.0f, 3.0f, 0.0f}, 0, 10};
    p[LeftEar] = {head, {1.0f, 2.0f, -2.0f}, {2.0f, 3.0f, 0.0f}, 6, 10};
    const Vec3 backLo{-1.0f, -6.0f, -3.0f}, backHi{1.0f, 0.0f, -1.0f};
    p[BackRightLeg] = {{-1.1f, 6.0f, -5.0f}, backLo, backHi, 8, 13};
    p[BackLeftLeg] = {{1.1f, 6.0f, -5.0f}, backLo, backHi, 8, 13};
    const Vec3 frontLo{-1.0f, -10.0f, -2.0f}, frontHi{1.0f, 0.0f, 0.0f};
    p[FrontRightLeg] = {{-1.2f, 9.9f, 5.0f}, frontLo, frontHi, 40, 0};
    p[FrontLeftLeg] = {{1.2f, 9.9f, 5.0f}, frontLo, frontHi, 40, 0};
    p[Tail1] = {{0.0f, 9.0f, -8.0f}, tailLo, tailHi, 0, 15};
    p[Tail2] = {{0.0f, 4.0f, -14.0f}, tailLo, tailHi, 4, 15};
    return p;
}

// Kitten (32 x 32). Same part order as the adult, without the second tail.
inline std::vector<ModelPart> makeKittenParts() {
    const Vec3 head{0.0f, 5.0f, 4.5f};
    std::vector<ModelPart> p(PartCount - 1);
    p[Body] = {{0.0f, 3.5f, 0.0f}, {-2.0f, -1.5f, -3.5f}, {2.0f, 1.5f, 3.5f}, 0, 8};
    p[Head] = {head, {-2.5f, -2.0f, -2.0f}, {2.5f, 2.0f, 2.0f}, 0, 0};
    p[Nose] = {head, {-1.5f, -1.5f, 2.0f}, {1.5f, 0.5f, 3.0f}, 18, 3};
    p[RightEar] = {head, {-2.0f, 2.0f, -1.0f}, {-1.0f, 3.0f, 1.0f}, 18, 0};
    p[LeftEar] = {head, {1.0f, 2.0f, -1.0f}, {2.0f, 3.0f, 1.0f}, 24, 0};
    const Vec3 lo{-0.5f, -2.0f, -1.0f}, hi{0.5f, 0.0f, 1.0f};
    p[BackRightLeg] = {{-1.5f, 2.0f, -2.5f}, lo, hi, 12, 18};
    p[BackLeftLeg] = {{1.5f, 2.0f, -2.5f}, lo, hi, 18, 18};
    p[FrontRightLeg] = {{-1.5f, 2.0f, 2.5f}, lo, hi, 12, 22};
    p[FrontLeftLeg] = {{1.5f, 2.0f, 2.5f}, lo, hi, 18, 22};
    p[Tail1] = {{0.0f, 4.5f, -3.5f}, {-0.5f, -0.5f, -5.0f}, {0.5f, 0.5f, 0.0f}, 0, 18};
    return p;
}

// key = ((coat * 2 + kitten) * 17) + (tamed ? 1 + collar colour : 0); nullptr = could not build
inline std::map<int, std::unique_ptr<SkinModel>> cache;

inline bool readImage(const std::string& path, LoadedImage& out) {
    return std::filesystem::exists(path) && loadPngRgba(path, out);
}

inline std::unique_ptr<SkinModel> build(Variant variant, bool kitten, bool tamed, int color) {
    const std::string base = std::string(Folder) + "cat_" +
                             Names[static_cast<std::size_t>(variant)] + (kitten ? "_baby" : "") +
                             ".png";
    LoadedImage image;
    if (!readImage(base, image))
        return nullptr;
    if (tamed) { // the collar (white shading) multiplied by the dye colour, painted over the skin
        LoadedImage collar;
        const std::string collarPath =
            std::string(Folder) + (kitten ? "cat_collar_baby.png" : "cat_collar.png");
        if (readImage(collarPath, collar) && collar.width == image.width &&
            collar.height == image.height && collar.rgba.size() == image.rgba.size()) {
            for (std::size_t i = 0; i + 3 < image.rgba.size(); i += 4) {
                if (collar.rgba[i + 3] < 128)
                    continue;
                for (int c = 0; c < 3; ++c) {
                    image.rgba[i + c] =
                        static_cast<unsigned char>(collar.rgba[i + c] * DyeRgb[color][c] / 255);
                }
                image.rgba[i + 3] = 255;
            }
        }
    }
    auto model = std::make_unique<SkinModel>(image, kitten ? makeKittenParts() : makeAdultParts(),
                                             PixelScale);
    return model->isValid() ? std::move(model) : nullptr;
}

inline const SkinModel* getExact(Variant variant, bool kitten, bool tamed, int color) {
    const int key = ((static_cast<int>(variant) * 2 + (kitten ? 1 : 0)) * 17) +
                    (tamed ? 1 + color : 0);
    auto found = cache.find(key);
    if (found == cache.end())
        found = cache.emplace(key, build(variant, kitten, tamed, color)).first;
    return found->second.get();
}

// A missing coat falls back to black, then tabby.
inline const SkinModel* get(Variant variant, bool kitten, bool tamed, int collarColor) {
    const int color = collarColor >= 0 && collarColor < 16 ? collarColor : 14;
    for (const Variant candidate : {variant, Variant::Black, Variant::Tabby}) {
        if (const SkinModel* model = getExact(candidate, kitten, tamed, color))
            return model;
    }
    return nullptr;
}

inline void shutdown() {
    cache.clear();
}

inline bool initialize() {
    shutdown();
    return std::filesystem::exists(Folder);
}

} // namespace CatModel
