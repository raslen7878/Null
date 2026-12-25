#!/usr/bin/env python3
"""apply_thunder.py - يضيف العواصف الرعدية والبرق إلى Mini Voxel.

يعمل فوق نظام الطقس الموجود في main.cpp (المطر والثلج) ولا يحتاج أي
تكستشر أو صوت جديد في هذه المرحلة.

الاستخدام (من مجلد المشروع):
    python3 apply_thunder.py                 # يعدّل src/main.cpp
    python3 apply_thunder.py path/to/main.cpp

يحفظ نسخة احتياطية main.cpp.before_thunder ويمكن تشغيله مرتين بأمان.
"""
import shutil
import sys
from pathlib import Path

MARKER = "THUNDERSTORM"

target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("src/main.cpp")
if not target.exists():
    sys.exit(f"لم أجد الملف: {target}")

text = target.read_text(encoding="utf-8")
if MARKER in text:
    sys.exit("الباتش مطبّق من قبل (THUNDERSTORM موجود). لا شيء لفعله.")


def replace_once(source, old, new, label):
    count = source.count(old)
    if count != 1:
        sys.exit(f"فشل: المرساة '{label}' ظهرت {count} مرة (المتوقع 1). لم أعدّل شيئًا.")
    return source.replace(old, new, 1)


# 1) متغيرات عامة -----------------------------------------------------------
text = replace_once(
    text,
    "float worldWeatherIntensity = 0.0f;\n",
    "float worldWeatherIntensity = 0.0f;\n"
    "float worldThunderIntensity = 0.0f; // THUNDERSTORM: 0 = no storm, 1 = full thunderstorm\n"
    "float worldLightningFlash = 0.0f;   // THUNDERSTORM: sky flash after a strike\n",
    "global worldWeatherIntensity",
)

# 2) منطق العاصفة والبرق (يُدرج بعد حساب شدة الطقس) -------------------------
STORM_LOGIC = r"""            worldWeatherIntensity = snowIntensity;
            // THUNDERSTORM: some rain fronts turn into thunderstorms with lightning.
            {
                static bool stormFront = false;
                static bool lastSnowing = false;
                static float lightningTimer = 10.0f;
                const auto stormCold = [&](int x, int z) {
                    const BiomeType biome = world.biomeAtWorld(x, z);
                    return biome == BiomeType::SnowyPlains || biome == BiomeType::IceSpikes ||
                           biome == BiomeType::SnowySlopes || biome == BiomeType::Grove ||
                           biome == BiomeType::FrozenPeaks || biome == BiomeType::JaggedPeaks ||
                           biome == BiomeType::FrozenOcean ||
                           biome == BiomeType::DeepFrozenOcean ||
                           biome == BiomeType::FrozenRiver || biome == BiomeType::SnowyTaiga;
                };
                if (snowing != lastSnowing) {
                    lastSnowing = snowing;
                    stormFront = snowing && unit() < 0.35f; // 35% of fronts are storms
                    lightningTimer = 6.0f + unit() * 10.0f;
                }
                const bool stormHere =
                    stormFront && !stormCold(static_cast<int>(std::floor(eye.x)),
                                             static_cast<int>(std::floor(eye.z)));
                worldThunderIntensity +=
                    ((stormHere ? 1.0f : 0.0f) - worldThunderIntensity) *
                    std::min(1.0f, deltaTime * 0.35f);
                worldLightningFlash = std::max(0.0f, worldLightningFlash - deltaTime * 2.4f);
                if (worldThunderIntensity > 0.6f && worldWeatherIntensity > 0.5f) {
                    lightningTimer -= deltaTime;
                    if (lightningTimer <= 0.0f) {
                        lightningTimer = 7.0f + unit() * 18.0f;
                        const float angle = unit() * 6.28318530718f;
                        const float distance = 8.0f + unit() * 40.0f;
                        const int strikeX =
                            static_cast<int>(std::floor(eye.x + std::cos(angle) * distance));
                        const int strikeZ =
                            static_cast<int>(std::floor(eye.z + std::sin(angle) * distance));
                        int strikeY = -1;
                        for (int y = 191; y >= 1; --y) {
                            if (isSolidAt(strikeX, y, strikeZ)) {
                                strikeY = y + 1;
                                break;
                            }
                        }
                        if (strikeY > 0) {
                            // Jagged bolt from the clouds down to the ground, built from
                            // bright sprites that vanish after a fraction of a second.
                            float boltX = static_cast<float>(strikeX) + 0.5f;
                            float boltZ = static_cast<float>(strikeZ) + 0.5f;
                            for (int y = std::min(strikeY + 70, 198); y >= strikeY; --y) {
                                boltX += (unit() - 0.5f) * 0.9f;
                                boltZ += (unit() - 0.5f) * 0.9f;
                                for (int part = 0; part < 2; ++part) {
                                    spawnDescribedParticle(
                                        "smoke",
                                        Vec3{boltX, static_cast<float>(y) + part * 0.5f, boltZ},
                                        Vec3{0.0f, 0.0f, 0.0f}, 1.0f, 1.0f, 1.0f, 0.55f,
                                        0.30f + unit() * 0.12f, 0.0f, 0.0f, 0.0f, false, 0.0f,
                                        0.7f, false, false);
                                }
                            }
                            // Sparks where it hits the ground.
                            for (int spark = 0; spark < 14; ++spark) {
                                const float sparkAngle = unit() * 6.28318530718f;
                                spawnDescribedParticle(
                                    "smoke",
                                    Vec3{static_cast<float>(strikeX) + 0.5f,
                                         static_cast<float>(strikeY) + 0.2f,
                                         static_cast<float>(strikeZ) + 0.5f},
                                    Vec3{std::cos(sparkAngle) * 2.0f, 1.5f + unit() * 2.5f,
                                         std::sin(sparkAngle) * 2.0f},
                                    1.0f, 0.95f, 0.6f, 0.16f, 0.5f + unit() * 0.4f, 6.0f, 0.4f,
                                    8.0f, true, 0.2f, 0.7f, false, false);
                            }
                            // Nearby strikes flash the whole sky more strongly.
                            const float nearness = 1.0f - std::min(1.0f, distance / 60.0f);
                            worldLightningFlash = std::max(worldLightningFlash,
                                                           0.55f + 0.45f * nearness);
                        }
                    }
                }
            }
"""
text = replace_once(
    text,
    "            worldWeatherIntensity = snowIntensity;\n",
    STORM_LOGIC,
    "worldWeatherIntensity = snowIntensity",
)

# 3) مطر أغزر أثناء العاصفة ----------------------------------------------------
text = replace_once(
    text,
    "const int drops = 3 + static_cast<int>(worldWeatherIntensity * 4.0f);",
    "const int drops = 3 + static_cast<int>(worldWeatherIntensity * 4.0f) +\n"
    "                                          static_cast<int>(worldThunderIntensity * 4.0f);",
    "rain drops",
)

# 4) تعتيم السماء أثناء العاصفة + وميض البرق (يؤثر أيضًا على الضباب) ----------
SKY_LOGIC = r"""            skyColors.day *= 1.0f - worldWeatherIntensity * 0.18f;
            // THUNDERSTORM: a darker, heavier sky, plus the lightning flash.
            {
                const float stormDarkness = worldThunderIntensity * 0.45f;
                for (int i = 0; i < 3; ++i) {
                    skyColors.zenith[i] *= 1.0f - stormDarkness;
                    skyColors.horizon[i] *= 1.0f - stormDarkness * 0.8f;
                }
                skyColors.day *= 1.0f - worldThunderIntensity * 0.25f;
                constexpr float FlashSky[3] = {0.86f, 0.89f, 1.0f};
                const float flash = std::min(1.0f, worldLightningFlash) * 0.85f;
                for (int i = 0; i < 3; ++i) {
                    skyColors.zenith[i] += (FlashSky[i] - skyColors.zenith[i]) * flash;
                    skyColors.horizon[i] += (FlashSky[i] - skyColors.horizon[i]) * flash;
                }
            }
"""
text = replace_once(
    text,
    "            skyColors.day *= 1.0f - worldWeatherIntensity * 0.18f;\n",
    SKY_LOGIC,
    "sky day darkening",
)

backup = target.with_name(target.name + ".before_thunder")
if not backup.exists():
    shutil.copy2(target, backup)
target.write_text(text, encoding="utf-8")
print(f"تم: أضفت العواصف الرعدية والبرق إلى {target}")
print(f"نسخة احتياطية: {backup}")
