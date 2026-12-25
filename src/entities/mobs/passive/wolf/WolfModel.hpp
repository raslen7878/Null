#pragma once

#include "biomes/Biome.hpp"
#include "entities/render/SkinModel.hpp"

namespace WolfModel {

// ترتيب الأجزاء مهم: أجزاء الجسم أولاً، ثم أجزاء الرأس.
// الجرو يرسم أول BodyPartCount جزء بنصف الحجم، وأجزاء الرأس بحجم كامل (مثل ماين كرافت).
enum Part {
    Body,
    Mane,
    Tail,
    RightHindLeg,
    LeftHindLeg,
    RightFrontLeg,
    LeftFrontLeg,
    BodyPartCount,
    Head = BodyPartCount,
    Nose,
    RightEar,
    LeftEar,
    PartCount
};

// أنواع الذئاب في ماين كرافت. الـ texture المفقود يُتجاوَز بصمت ويُستبدل بـ Woods.
enum class Variant { Pale, Spotted, Snowy, Black, Ashen, Rusty, Woods, Chestnut, Striped, Count };

// النوع الذي يظهر في كل biome (مثل ماين كرافت).
Variant variantForBiome(BiomeType biome);

bool initialize();
void shutdown();
// الكبير، أو جسم الجرو إذا baby == true وكان رأس الجرو جاهزاً.
// angry = the angry-eyes skin (adults only; falls back to the normal skin).
// WOLF_TAME: tame = the tamed skin with the collar; sitting = the sitting model (tamed only).
const SkinModel* get(bool baby = false, Variant variant = Variant::Woods, bool angry = false,
                     bool tame = false, bool sitting = false,
                     int collarColor = 14); // WOLF_COLLAR_DYE
// رأس الجرو (يُرسم مع get(true, variant)). nullptr إذا لم يُحمَّل.
const SkinModel* babyHead(Variant variant = Variant::Woods, bool tame = false,
                          int collarColor = 14); // WOLF_COLLAR_DYE

} // namespace WolfModel
