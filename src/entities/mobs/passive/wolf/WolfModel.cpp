#include "entities/mobs/passive/wolf/WolfModel.hpp"

#include "TextureAtlas.hpp" // WOLF_TAME: loadPngRgba

#include <array>
#include <filesystem>
#include <iostream>
#include <map>
#include <memory>
#include <vector>

namespace {

constexpr float PixelScale = 1.0f / 16.0f;
constexpr std::size_t VariantCount = static_cast<std::size_t>(WolfModel::Variant::Count);
constexpr const char* SkinFolder = "assets/textures/entity/wolf/";
// أسماء الملفات (يُجرَّب كل اسم بالترتيب). الجرو يستخدم نفس texture الكبير
// لأن نموذج الجرو في ماين كرافت يستخدم نفس صناديق الكبير وتخطيط الـ UV نفسه (64x32).
constexpr std::array<std::array<const char*, 2>, VariantCount> SkinNames{{
    {{"wolf_pale.png", "wolf.png"}},
    {{"wolf_spotted.png", nullptr}},
    {{"wolf_snowy.png", nullptr}},
    {{"wolf_black.png", nullptr}},
    {{"wolf_ashen.png", nullptr}},
    {{"wolf_rusty.png", nullptr}},
    {{"wolf_woods.png", nullptr}},
    {{"wolf_chestnut.png", nullptr}},
    {{"wolf_striped.png", nullptr}},
}};

// Angry-eyes skins (wolf_<type>_angry.png); the pale wolf uses wolf_angry.png.
// Same order as WolfModel::Variant. A missing file just means: no angry look for that type.
constexpr std::array<std::array<const char*, 2>, VariantCount> AngrySkinNames{{
    {{"wolf_pale_angry.png", "wolf_angry.png"}},
    {{"wolf_spotted_angry.png", nullptr}},
    {{"wolf_snowy_angry.png", nullptr}},
    {{"wolf_black_angry.png", nullptr}},
    {{"wolf_ashen_angry.png", nullptr}},
    {{"wolf_rusty_angry.png", nullptr}},
    {{"wolf_woods_angry.png", nullptr}},
    {{"wolf_chestnut_angry.png", nullptr}},
    {{"wolf_striped_angry.png", nullptr}},
}};

std::array<std::unique_ptr<SkinModel>, VariantCount> adultModels;
std::array<std::unique_ptr<SkinModel>, VariantCount> babyBodyModels;
std::array<std::unique_ptr<SkinModel>, VariantCount> babyHeadModels;
std::array<std::unique_ptr<SkinModel>, VariantCount> angryModels;
// WOLF_TAME: tamed wolf (skin + red collar): standing, sitting, and the pup's body and head.
std::array<std::unique_ptr<SkinModel>, VariantCount> tameModels;
std::array<std::unique_ptr<SkinModel>, VariantCount> tameSitModels;
std::array<std::unique_ptr<SkinModel>, VariantCount> babyTameBodyModels;
std::array<std::unique_ptr<SkinModel>, VariantCount> babyTameSitModels;
std::array<std::unique_ptr<SkinModel>, VariantCount> babyTameHeadModels;

// ModelPart = {pivot, boxMin, boxMax, u, v}. الوحدات بالبكسل، y لأعلى، الأمام +Z.
// مأخوذ من WolfModel الرسمي (1.21.5): نفي y و z من إحداثيات ماين كرافت.
// Body و Mane يُخزَّنان واقفين ويُدارَان 90° في Wolf::draw (مثل جسم الخنزير).
// WOLF_TAME: sitting = true gives the pivots of vanilla's sitting wolf (the angles are set in
// Wolf::draw).
std::vector<ModelPart> makeParts(bool sitting = false) {
    std::vector<ModelPart> parts(WolfModel::PartCount);

    parts[WolfModel::Body] = {
        {0.0f, 10.0f, -2.0f}, {-3.0f, -7.0f, -3.0f}, {3.0f, 2.0f, 3.0f}, 18, 14}; // 6x9x6
    parts[WolfModel::Mane] = {
        {0.0f, 10.0f, 3.0f}, {-4.0f, -3.0f, -4.0f}, {4.0f, 3.0f, 3.0f}, 21, 0}; // 8x6x7
    parts[WolfModel::Tail] = {
        {0.0f, 12.0f, -8.0f}, {-1.0f, -8.0f, -1.0f}, {1.0f, 0.0f, 1.0f}, 9, 18}; // 2x8x2
    parts[WolfModel::RightHindLeg] = {
        {-1.5f, 8.0f, -7.0f}, {-1.0f, -8.0f, -1.0f}, {1.0f, 0.0f, 1.0f}, 0, 18};
    parts[WolfModel::LeftHindLeg] = {
        {1.5f, 8.0f, -7.0f}, {-1.0f, -8.0f, -1.0f}, {1.0f, 0.0f, 1.0f}, 0, 18};
    parts[WolfModel::RightFrontLeg] = {
        {-1.5f, 8.0f, 4.0f}, {-1.0f, -8.0f, -1.0f}, {1.0f, 0.0f, 1.0f}, 0, 18};
    parts[WolfModel::LeftFrontLeg] = {
        {1.5f, 8.0f, 4.0f}, {-1.0f, -8.0f, -1.0f}, {1.0f, 0.0f, 1.0f}, 0, 18};

    // الرأس 6x6x4، خطم 3x3x4، أذنان 2x2x1 (كلها على نفس pivot الرأس)
    const Vec3 headPivot{0.0f, 10.5f, 7.0f};
    parts[WolfModel::Head] = {headPivot, {-3.0f, -3.0f, -2.0f}, {3.0f, 3.0f, 2.0f}, 0, 0};
    parts[WolfModel::Nose] = {headPivot, {-1.5f, -3.0f, 1.0f}, {1.5f, 0.0f, 5.0f}, 0, 10};
    parts[WolfModel::RightEar] = {headPivot, {-3.0f, 3.0f, -1.0f}, {-1.0f, 5.0f, 0.0f}, 16, 14};
    parts[WolfModel::LeftEar] = {headPivot, {1.0f, 3.0f, -1.0f}, {3.0f, 5.0f, 0.0f}, 16, 14};
    if (sitting) { // vanilla (y down, from 24) -> here (y up): y = 24 - y, z = -z
        parts[WolfModel::Body].pivot = {0.0f, 6.0f, 0.0f};
        parts[WolfModel::Mane].pivot = {0.0f, 8.0f, 3.0f};
        parts[WolfModel::Tail].pivot = {0.0f, 3.0f, -6.0f};
        parts[WolfModel::RightHindLeg].pivot = {-1.5f, 1.3f, -2.0f};
        parts[WolfModel::LeftHindLeg].pivot = {1.5f, 1.3f, -2.0f};
        parts[WolfModel::RightFrontLeg].pivot = {-1.49f, 7.0f, 4.0f};
        parts[WolfModel::LeftFrontLeg].pivot = {1.51f, 7.0f, 4.0f};
    }
    return parts;
}

// جسم الجرو: نفس أجزاء الجسم، والنصف يأتي من pixelScale/2.
std::vector<ModelPart> makeBabyBodyParts(bool sitting = false) {
    std::vector<ModelPart> all = makeParts(sitting);
    return std::vector<ModelPart>(all.begin(), all.begin() + WolfModel::BodyPartCount);
}

// رأس الجرو: حجم كامل، pivot مزاح كما في BABY_TRANSFORMER (5 للأسفل، 2 للخلف).
std::vector<ModelPart> makeBabyHeadParts() {
    std::vector<ModelPart> all = makeParts();
    std::vector<ModelPart> head(all.begin() + WolfModel::Head, all.end());
    for (ModelPart& part : head) {
        part.pivot.y -= 5.0f;
        part.pivot.z -= 2.0f;
    }
    return head;
}

// أول ملف موجود من أسماء النوع، أو سلسلة فارغة.
std::string skinPathFor(std::size_t variant) {
    for (const char* name : SkinNames[variant]) {
        if (name == nullptr)
            continue;
        const std::string path = std::string(SkinFolder) + name;
        if (std::filesystem::exists(path))
            return path;
    }
    return {};
}

// First existing angry skin of a type, or an empty string.
std::string angrySkinPathFor(std::size_t variant) {
    for (const char* name : AngrySkinNames[variant]) {
        if (name == nullptr)
            continue;
        const std::string path = std::string(SkinFolder) + name;
        if (std::filesystem::exists(path))
            return path;
    }
    return {};
}

// WOLF_TAME: tamed skins: wolf_<type>_tame.png (the pale wolf: wolf_pale_tame.png or wolf_tame.png)
// with the collar (wolf_collar.png, white shading) multiplied by the default red collar colour and
// drawn over it.
constexpr std::array<std::array<const char*, 2>, VariantCount> TameSkinNames{{
    {{"wolf_pale_tame.png", "wolf_tame.png"}},
    {{"wolf_spotted_tame.png", nullptr}},
    {{"wolf_snowy_tame.png", nullptr}},
    {{"wolf_black_tame.png", nullptr}},
    {{"wolf_ashen_tame.png", nullptr}},
    {{"wolf_rusty_tame.png", nullptr}},
    {{"wolf_woods_tame.png", nullptr}},
    {{"wolf_chestnut_tame.png", nullptr}},
    {{"wolf_striped_tame.png", nullptr}},
}};
constexpr int CollarColor[3] = {176, 46, 38}; // red dye

std::string tameSkinPathFor(std::size_t variant) {
    for (const char* name : TameSkinNames[variant]) {
        if (name == nullptr)
            continue;
        const std::string path = std::string(SkinFolder) + name;
        if (std::filesystem::exists(path))
            return path;
    }
    return {};
}

// The tame skin with the collar painted on it. False if the skin cannot be read.
bool composeTameImage(const std::string& tamePath, LoadedImage& out,
                      const int* tint = CollarColor) { // WOLF_COLLAR_DYE
    if (tamePath.empty() || !loadPngRgba(tamePath, out))
        return false;
    LoadedImage collar;
    const std::string collarPath = std::string(SkinFolder) + "wolf_collar.png";
    if (std::filesystem::exists(collarPath) && loadPngRgba(collarPath, collar) &&
        collar.width == out.width && collar.height == out.height &&
        collar.rgba.size() == out.rgba.size()) {
        for (std::size_t i = 0; i + 3 < out.rgba.size(); i += 4) {
            if (collar.rgba[i + 3] < 128)
                continue;
            for (int c = 0; c < 3; ++c) {
                out.rgba[i + c] = static_cast<unsigned char>(collar.rgba[i + c] * tint[c] / 255);
            }
            out.rgba[i + 3] = 255;
        }
    }
    return true;
}

// WOLF_COLLAR_DYE: the 16 dye colours (vanilla values, DyeColor order) and the coloured tame skins,
// made when first used.
constexpr int DefaultCollar = 14;
constexpr int DyeRgbTable[16][3] = {
    {249, 255, 254}, {249, 128, 29}, {199, 78, 189},  {58, 179, 218},
    {254, 216, 61},  {128, 199, 31}, {243, 139, 170}, {71, 79, 82},
    {157, 157, 151}, {22, 156, 156}, {137, 50, 184},  {60, 68, 170},
    {131, 84, 50},   {94, 124, 22},  {176, 46, 38},   {29, 29, 33}};
struct TameSet {
    std::unique_ptr<SkinModel> stand, sit, pupBody, pupSit, pupHead;
};
std::map<int, TameSet> customTameSets; // key: variant * 16 + colour

const TameSet* customTameSet(std::size_t variant, int color) {
    const int key = static_cast<int>(variant) * 16 + color;
    auto found = customTameSets.find(key);
    if (found != customTameSets.end())
        return &found->second;
    TameSet set; // stays empty if the skin cannot be read: the red one is used instead
    LoadedImage image;
    if (composeTameImage(tameSkinPathFor(variant), image, DyeRgbTable[color])) {
        auto stand = std::make_unique<SkinModel>(image, makeParts(false), PixelScale);
        auto sit = std::make_unique<SkinModel>(image, makeParts(true), PixelScale);
        auto pupBody =
            std::make_unique<SkinModel>(image, makeBabyBodyParts(false), PixelScale * 0.5f);
        auto pupSit =
            std::make_unique<SkinModel>(image, makeBabyBodyParts(true), PixelScale * 0.5f);
        auto pupHead = std::make_unique<SkinModel>(image, makeBabyHeadParts(), PixelScale);
        if (stand->isValid() && sit->isValid()) {
            set.stand = std::move(stand);
            set.sit = std::move(sit);
        }
        if (pupBody->isValid() && pupSit->isValid() && pupHead->isValid()) {
            set.pupBody = std::move(pupBody);
            set.pupSit = std::move(pupSit);
            set.pupHead = std::move(pupHead);
        }
    }
    return &customTameSets.emplace(key, std::move(set)).first->second;
}

std::size_t resolve(WolfModel::Variant variant) {
    const std::size_t wanted = static_cast<std::size_t>(variant);
    if (wanted < VariantCount && adultModels[wanted] != nullptr)
        return wanted;
    const std::size_t woods = static_cast<std::size_t>(WolfModel::Variant::Woods);
    if (adultModels[woods] != nullptr)
        return woods;
    for (std::size_t i = 0; i < VariantCount; ++i) {
        if (adultModels[i] != nullptr)
            return i;
    }
    return VariantCount;
}

} // namespace

namespace WolfModel {

Variant variantForBiome(BiomeType biome) {
    switch (biome) {
    case BiomeType::Taiga:
        return Variant::Pale;
    case BiomeType::Savanna:
        return Variant::Spotted;
    case BiomeType::Grove:
    case BiomeType::SnowySlopes:
        return Variant::Snowy;
    case BiomeType::OldGrowthPineTaiga:
        return Variant::Black;
    case BiomeType::SnowyTaiga:
        return Variant::Ashen;
    case BiomeType::Jungle:
    case BiomeType::SparseJungle:
        return Variant::Rusty;
    case BiomeType::OldGrowthTaiga:
        return Variant::Chestnut;
    case BiomeType::Badlands:
        return Variant::Striped;
    default:
        return Variant::Woods;
    }
}

bool initialize() {
    shutdown();
    bool any = false;
    for (std::size_t i = 0; i < VariantCount; ++i) {
        const std::string path = skinPathFor(i);
        if (path.empty())
            continue; // هذا النوع غير موجود: يُستبدل بـ Woods
        auto adult = std::make_unique<SkinModel>(path, makeParts(), PixelScale);
        if (!adult->isValid()) {
            std::cerr << "Could not load wolf skin '" << path << "'\n";
            continue;
        }
        adultModels[i] = std::move(adult);
        any = true;
        auto body = std::make_unique<SkinModel>(path, makeBabyBodyParts(), PixelScale * 0.5f);
        auto head = std::make_unique<SkinModel>(path, makeBabyHeadParts(), PixelScale);
        if (body->isValid() && head->isValid()) {
            babyBodyModels[i] = std::move(body);
            babyHeadModels[i] = std::move(head);
        }
        const std::string angryPath = angrySkinPathFor(i);
        if (!angryPath.empty()) {
            auto angry = std::make_unique<SkinModel>(angryPath, makeParts(), PixelScale);
            if (angry->isValid())
                angryModels[i] = std::move(angry);
        }
        // WOLF_TAME: the tamed wolf (and pup), standing and sitting
        LoadedImage tameImage;
        if (composeTameImage(tameSkinPathFor(i), tameImage)) {
            auto stand = std::make_unique<SkinModel>(tameImage, makeParts(false), PixelScale);
            auto sit = std::make_unique<SkinModel>(tameImage, makeParts(true), PixelScale);
            if (stand->isValid() && sit->isValid()) {
                tameModels[i] = std::move(stand);
                tameSitModels[i] = std::move(sit);
            }
            auto pupStand =
                std::make_unique<SkinModel>(tameImage, makeBabyBodyParts(false), PixelScale * 0.5f);
            auto pupSit =
                std::make_unique<SkinModel>(tameImage, makeBabyBodyParts(true), PixelScale * 0.5f);
            auto pupHead = std::make_unique<SkinModel>(tameImage, makeBabyHeadParts(), PixelScale);
            if (pupStand->isValid() && pupSit->isValid() && pupHead->isValid()) {
                babyTameBodyModels[i] = std::move(pupStand);
                babyTameSitModels[i] = std::move(pupSit);
                babyTameHeadModels[i] = std::move(pupHead);
            }
        }
    }
    if (!any)
        std::cerr << "No wolf skins found in " << SkinFolder << "\n";
    return any;
}

void shutdown() {
    for (auto& model : adultModels)
        model.reset();
    for (auto& model : babyBodyModels)
        model.reset();
    for (auto& model : babyHeadModels)
        model.reset();
    for (auto& model : angryModels)
        model.reset();
    for (auto& model : tameModels)
        model.reset(); // WOLF_TAME
    for (auto& model : tameSitModels)
        model.reset();
    for (auto& model : babyTameBodyModels)
        model.reset();
    for (auto& model : babyTameSitModels)
        model.reset();
    for (auto& model : babyTameHeadModels)
        model.reset();
    customTameSets.clear(); // WOLF_COLLAR_DYE
}

const SkinModel* get(bool baby, Variant variant, bool angry, bool tame, bool sitting,
                     int collarColor) { // WOLF_COLLAR_DYE
    const std::size_t index = resolve(variant);
    if (index >= VariantCount)
        return nullptr;
    if (tame && collarColor != DefaultCollar && collarColor >= 0 &&
        collarColor < 16) { // WOLF_COLLAR_DYE
        const TameSet* set = customTameSet(index, collarColor);
        if (baby && set->pupBody && set->pupSit && set->pupHead) {
            return sitting ? set->pupSit.get() : set->pupBody.get();
        }
        if (!baby && set->stand && set->sit)
            return sitting ? set->sit.get() : set->stand.get();
    }
    if (tame) { // WOLF_TAME: the pup needs its body and its head from the same skin
        if (baby && babyTameBodyModels[index] != nullptr && babyTameSitModels[index] != nullptr &&
            babyTameHeadModels[index] != nullptr) {
            return sitting ? babyTameSitModels[index].get() : babyTameBodyModels[index].get();
        }
        if (!baby && tameModels[index] != nullptr && tameSitModels[index] != nullptr) {
            return sitting ? tameSitModels[index].get() : tameModels[index].get();
        }
    }
    if (angry && !baby && angryModels[index] != nullptr)
        return angryModels[index].get();
    if (baby && babyBodyModels[index] != nullptr && babyHeadModels[index] != nullptr) {
        return babyBodyModels[index].get();
    }
    return adultModels[index].get();
}

const SkinModel* babyHead(Variant variant, bool tame, int collarColor) { // WOLF_COLLAR_DYE
    const std::size_t index = resolve(variant);
    if (index >= VariantCount)
        return nullptr;
    if (tame && collarColor != DefaultCollar && collarColor >= 0 &&
        collarColor < 16) { // WOLF_COLLAR_DYE
        const TameSet* set = customTameSet(index, collarColor);
        if (set->pupBody && set->pupSit && set->pupHead)
            return set->pupHead.get();
    }
    if (tame && babyTameHeadModels[index] != nullptr && babyTameBodyModels[index] != nullptr &&
        babyTameSitModels[index] != nullptr) { // WOLF_TAME
        return babyTameHeadModels[index].get();
    }
    return babyHeadModels[index].get();
}

} // namespace WolfModel
