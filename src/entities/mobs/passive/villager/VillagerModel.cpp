#include "entities/mobs/passive/villager/VillagerModel.hpp"

#include "TextureAtlas.hpp"

#include <array>
#include <cstddef>
#include <iostream>
#include <memory>
#include <string>
#include <utility>
#include <vector>

namespace {

// One adult model per profession (index = VillagerModel::Profession).
constexpr std::size_t slot(VillagerModel::Profession p) {
    return static_cast<std::size_t>(p);
}
std::array<std::unique_ptr<SkinModel>, slot(VillagerModel::Profession::Count)> adultModels;
// VILLAGER_LEVELS: the same skins with the level 2..5 badges
std::array<std::array<std::unique_ptr<SkinModel>, 4>, slot(VillagerModel::Profession::Count)>
    levelModels;
std::unique_ptr<SkinModel> babyModel;
std::unique_ptr<SkinModel> traderModel; // WANDERING_TRADER

constexpr float PixelScale = 0.9375f / 16.0f; // same as ZombieModel

// Skin pixels, Y up, the model faces +Z (see ModelPart.hpp).
// Vanilla values (Y down, faces -Z) were converted with y' = -y, z' = -z.
// Do NOT use visible=false here: SkinModel::initializeMesh skips hidden parts but
// SkinModel::draw still addresses the VBO by part index, which shifts every later part.

std::vector<ModelPart> villagerParts() {
    std::vector<ModelPart> parts(VillagerModel::PartCount);

    // Head  texOffs(0, 0)  8x10x8
    parts[VillagerModel::Head] = {
        {0.0f, 24.0f, 0.0f}, {-4.0f, 0.0f, -4.0f}, {4.0f, 10.0f, 4.0f}, 0, 0};

    // Nose  texOffs(24, 0)  2x4x2, on the face side (+Z), hangs 1 px below the chin
    parts[VillagerModel::Nose] = {
        {0.0f, 26.0f, 0.0f}, {-1.0f, -3.0f, 4.0f}, {1.0f, 1.0f, 6.0f}, 24, 0, 0.0f, false, 1.0f,
        VillagerModel::Head // parent
    };

    // Hat  texOffs(32, 0)  inflate 0.51 like vanilla
    parts[VillagerModel::Hat] = {
        {0.0f, 24.0f, 0.0f}, {-4.0f, 0.0f, -4.0f}, {4.0f, 10.0f, 4.0f}, 32, 0, 0.51f};

    // Body  texOffs(16, 20)
    parts[VillagerModel::Body] = {
        {0.0f, 12.0f, 0.0f}, {-4.0f, 0.0f, -3.0f}, {4.0f, 12.0f, 3.0f}, 16, 20};

    // Jacket  texOffs(0, 38)  8x20x6: spans y 4..24 (down to the knees), pivot on the body
    parts[VillagerModel::Jacket] = {
        {0.0f, 12.0f, 0.0f}, {-4.0f, -8.0f, -3.0f}, {4.0f, 12.0f, 3.0f}, 0, 38, 0.5f};

    // Folded arms: three cuboids, one shared pivot, one shared pose (tilted in draw()).
    // Pivot = vanilla (0, 3, -1) -> (0, 21, +1).
    parts[VillagerModel::Arms] = {// middle bar  texOffs(40, 38)
                                  {0.0f, 21.0f, 1.0f},
                                  {-4.0f, -6.0f, -2.0f},
                                  {4.0f, -2.0f, 2.0f},
                                  40,
                                  38};
    parts[VillagerModel::RightArm] = {// texOffs(44, 22)
                                      {0.0f, 21.0f, 1.0f},
                                      {-8.0f, -6.0f, -2.0f},
                                      {-4.0f, 2.0f, 2.0f},
                                      44,
                                      22};
    parts[VillagerModel::LeftArm] = {// texOffs(44, 22), vanilla mirrors the UV
                                     {0.0f, 21.0f, 1.0f},
                                     {4.0f, -6.0f, -2.0f},
                                     {8.0f, 2.0f, 2.0f},
                                     44,
                                     22};

    // Right leg  texOffs(0, 22)
    parts[VillagerModel::RightLeg] = {
        {-2.0f, 12.0f, 0.0f}, {-2.0f, -12.0f, -2.0f}, {2.0f, 0.0f, 2.0f}, 0, 22};

    // Left leg
    parts[VillagerModel::LeftLeg] = {
        {2.0f, 12.0f, 0.0f}, {-2.0f, -12.0f, -2.0f}, {2.0f, 0.0f, 2.0f}, 0, 22};

    // Hat brim: 16x16x1 plate texOffs(30, 47), child of the hat, tilted -90 deg in
    // Villager::draw so it lies flat 5-6 px above the neck (straw hat, fisherman hat...).
    parts[VillagerModel::HatRim] = {
        {0.0f, 24.0f, 0.0f}, {-8.0f, -8.0f, 5.0f}, {8.0f, 8.0f, 6.0f}, 30, 47, 0.0f, false, 1.0f,
        VillagerModel::Hat // parent
    };

    return parts;
}

// Vanilla BabyVillagerModel (own boxes and a compact 64x64 UV layout).
std::vector<ModelPart> babyVillagerParts() {
    std::vector<ModelPart> parts(VillagerModel::PartCount);

    // Head  texOffs(0, 0)  8x8x7
    parts[VillagerModel::Head] = {
        {0.0f, 8.0f, 0.0f}, {-4.0f, 0.0f, -3.5f}, {4.0f, 8.0f, 3.5f}, 0, 0};

    // Nose  texOffs(23, 0)  2x2x1, on the face side
    parts[VillagerModel::Nose] = {
        {0.0f, 10.0f, 4.0f}, {-1.0f, -2.0f, -0.5f}, {1.0f, 0.0f, 0.5f}, 23, 0, 0.0f, false, 1.0f,
        VillagerModel::Head // parent
    };

    // Hat  texOffs(0, 30)  inflate 0.3
    parts[VillagerModel::Hat] = {
        {0.0f, 8.0f, 0.0f}, {-4.0f, 0.0f, -3.5f}, {4.0f, 8.0f, 3.5f}, 0, 30, 0.3f};

    // Body  texOffs(0, 15)  4x5x3
    parts[VillagerModel::Body] = {
        {0.0f, 5.25f, 0.0f}, {-2.0f, -2.25f, -1.5f}, {2.0f, 2.75f, 1.5f}, 0, 15};

    // Outer coat (vanilla "bb_main")  texOffs(16, 21)  4x6x3, inflate 0.2
    parts[VillagerModel::Jacket] = {
        {0.0f, 0.0f, 0.0f}, {-2.0f, 2.0f, -1.5f}, {2.0f, 8.0f, 1.5f}, 16, 21, 0.2f};

    // Folded arms (all three tilted by the same angle in draw()).
    parts[VillagerModel::Arms] = {// middle bar  texOffs(24, 17)
                                  {0.0f, 5.5976f, 1.8175f},
                                  {-2.0f, -1.0076f, -1.0175f},
                                  {2.0f, 0.9924f, 0.9825f},
                                  24,
                                  17};
    parts[VillagerModel::RightArm] = {// texOffs(36, 15)
                                      {0.0f, 5.0975f, 0.9599f},
                                      {-4.0f, -1.5075f, -0.1599f},
                                      {-2.0f, 2.4925f, 1.8401f},
                                      36,
                                      15};
    parts[VillagerModel::LeftArm] = {// texOffs(16, 15)
                                     {0.0f, 5.0975f, 0.9599f},
                                     {2.0f, -1.5075f, -0.1599f},
                                     {4.0f, 2.4925f, 1.8401f},
                                     16,
                                     15};

    // Right leg  texOffs(8, 23)  2x3x2
    parts[VillagerModel::RightLeg] = {
        {-1.0f, 2.5f, 0.0f}, {-1.0f, -2.5f, -1.0f}, {1.0f, 0.5f, 1.0f}, 8, 23};

    // Left leg  texOffs(0, 23)
    parts[VillagerModel::LeftLeg] = {
        {1.0f, 2.5f, 0.0f}, {-1.0f, -2.5f, -1.0f}, {1.0f, 0.5f, 1.0f}, 0, 23};

    return parts;
}

} // namespace

namespace VillagerModel {

const char* professionName(Profession profession) {
    static const char* const names[] = {
        "",       "armorer",   "butcher",  "cartographer",  "cleric",
        "farmer", "fisherman", "fletcher", "leatherworker", "librarian",
        "mason",  "nitwit",    "shepherd", "toolsmith",     "weaponsmith"};
    const std::size_t index = slot(profession);
    return index < slot(Profession::Count) ? names[index] : "";
}

bool initialize() {
    LoadedImage adultSkin;
    LoadedImage plainsClothes;
    LoadedImage babySkin;
    LoadedImage babyPlainsClothes;
    const char* adultPath = "assets/textures/entity/villager/villager.png";
    const char* typePath = "assets/textures/entity/villager/type/plains.png";
    const char* babyPath = "assets/textures/entity/villager/villager_baby.png";
    if (!loadPngRgba(adultPath, adultSkin) || !loadPngRgba(typePath, plainsClothes) ||
        adultSkin.width != plainsClothes.width || adultSkin.height != plainsClothes.height) {
        std::cerr << "Could not load villager skin layers\n";
        return false;
    }
    const auto applyOverlay = [](LoadedImage& base, const LoadedImage& overlay) {
        for (std::size_t i = 0; i + 3 < base.rgba.size(); i += 4) {
            const unsigned int alpha = overlay.rgba[i + 3];
            if (alpha == 0)
                continue;
            const unsigned int inverse = 255 - alpha;
            for (int channel = 0; channel < 3; ++channel) {
                base.rgba[i + channel] = static_cast<unsigned char>(
                    (overlay.rgba[i + channel] * alpha + base.rgba[i + channel] * inverse + 127) /
                    255);
            }
            base.rgba[i + 3] =
                static_cast<unsigned char>(alpha + (base.rgba[i + 3] * inverse + 127) / 255);
        }
    };
    applyOverlay(adultSkin, plainsClothes);
    const std::size_t noJob = slot(VillagerModel::Profession::None);
    adultModels[noJob] = std::make_unique<SkinModel>(adultSkin, villagerParts(), PixelScale);
    if (!adultModels[noJob] || !adultModels[noJob]->isValid()) {
        std::cerr << "Could not create villager model from '" << adultPath << "'\n";
        shutdown();
        return false;
    }

    // One model per profession whose skin exists: base + plains + profession + level badge.
    // A missing png just leaves the slot empty and get() falls back to the plain villager.
    LoadedImage levelBadge;
    const bool haveBadge =
        loadPngRgba("assets/textures/entity/villager/profession_level/stone.png", levelBadge) &&
        levelBadge.width == adultSkin.width && levelBadge.height == adultSkin.height;
    for (std::size_t i = 1; i < slot(VillagerModel::Profession::Count); ++i) {
        const auto profession = static_cast<VillagerModel::Profession>(i);
        const std::string path = std::string("assets/textures/entity/villager/profession/") +
                                 VillagerModel::professionName(profession) + ".png";
        LoadedImage jobSkin;
        if (!loadPngRgba(path.c_str(), jobSkin) || jobSkin.width != adultSkin.width ||
            jobSkin.height != adultSkin.height) {
            continue;
        }
        LoadedImage skin = adultSkin;
        applyOverlay(skin, jobSkin);
        if (haveBadge && profession != VillagerModel::Profession::Nitwit) {
            applyOverlay(skin, levelBadge); // novice (stone) badge
        }
        auto model = std::make_unique<SkinModel>(skin, villagerParts(), PixelScale);
        if (model->isValid())
            adultModels[i] = std::move(model);
    }

    // Levels 2..5 of every profession: the same skin with the iron / gold / emerald / diamond
    // badge instead of the stone one. A missing badge file keeps the level-1 skin for that level.
    {
        static const char* const badgeFiles[4] = {"iron", "gold", "emerald", "diamond"};
        std::array<LoadedImage, 4> badges;
        std::array<bool, 4> haveBadge{};
        for (std::size_t level = 0; level < 4; ++level) {
            const std::string badgePath = std::string("assets/textures/entity/villager/"
                                                      "profession_level/") + badgeFiles[level] + ".png";
            haveBadge[level] = loadPngRgba(badgePath.c_str(), badges[level])
                && badges[level].width == adultSkin.width
                && badges[level].height == adultSkin.height;
        }
        for (std::size_t i = 1; i < slot(VillagerModel::Profession::Count); ++i) {
            const auto profession = static_cast<VillagerModel::Profession>(i);
            if (profession == VillagerModel::Profession::Nitwit || !adultModels[i]) continue;
            const std::string jobPath = std::string("assets/textures/entity/villager/profession/")
                + VillagerModel::professionName(profession) + ".png";
            LoadedImage jobSkin;
            if (!loadPngRgba(jobPath.c_str(), jobSkin) || jobSkin.width != adultSkin.width
                || jobSkin.height != adultSkin.height) {
                continue;
            }
            for (std::size_t level = 0; level < 4; ++level) {
                if (!haveBadge[level]) continue;
                LoadedImage skin = adultSkin;
                applyOverlay(skin, jobSkin);
                applyOverlay(skin, badges[level]);
                auto model = std::make_unique<SkinModel>(skin, villagerParts(), PixelScale);
                if (model->isValid()) levelModels[i][level] = std::move(model);
            }
        }
    }

    // The baby has its own 64x64 layout and its own type overlay (baby/plains.png).
    const char* babyTypePath = "assets/textures/entity/villager/baby/plains.png";
    if (loadPngRgba(babyPath, babySkin)) {
        if (loadPngRgba(babyTypePath, babyPlainsClothes) &&
            babySkin.width == babyPlainsClothes.width &&
            babySkin.height == babyPlainsClothes.height) {
            applyOverlay(babySkin, babyPlainsClothes);
        } else {
            std::cerr << "Warning: baby villager type overlay missing, using base skin\n";
        }
        babyModel = std::make_unique<SkinModel>(babySkin, babyVillagerParts(), PixelScale);
    }
    if (!babyModel || !babyModel->isValid()) {
        std::cerr << "Warning: could not create baby villager model\n";
    }

    return true;
}

void shutdown() {
    traderModel.reset();
    for (auto& model : adultModels)
        model.reset();
    for (auto& models : levelModels) {
        for (auto& model : models) model.reset();
    }
    babyModel.reset();
}

const SkinModel* get(Profession profession, int level) {
    if (level >= 2) {   // VILLAGER_LEVELS: the badge of the level (2 = iron ... 5 = diamond)
        const std::size_t index = static_cast<std::size_t>(std::min(level, 5) - 2);
        const SkinModel* leveled = levelModels[slot(profession)][index].get();
        if (leveled != nullptr) return leveled;
    }
    const SkinModel* model = adultModels[slot(profession)].get();
    return model ? model : adultModels[slot(Profession::None)].get();
}

const SkinModel* getTrader() {
    static bool tried = false;
    if (!tried) {
        tried = true;
        for (const char* path : {"assets/textures/entity/wandering_trader/wandering_trader.png",
                                 "assets/textures/entity/wandering_trader.png"}) {
            LoadedImage skin;
            if (!loadPngRgba(path, skin))
                continue;
            auto model = std::make_unique<SkinModel>(skin, villagerParts(), PixelScale);
            if (model->isValid())
                traderModel = std::move(model);
            break;
        }
        if (!traderModel)
            std::cerr << "Could not load wandering_trader.png\n";
    }
    return traderModel.get();
}

const SkinModel* getBaby() {
    return babyModel ? babyModel.get() : adultModels[slot(Profession::None)].get();
}

} // namespace VillagerModel
