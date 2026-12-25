#!/usr/bin/env python3
"""apply_thunder_fire.py - البرق يشعل النار، والمطر يطفئها.

  * عند كل ضربة برق: محاولة إشعال النار في نقطة الضربة و3 خلايا مجاورة عشوائية
    (كما يفعل ماين كرافت)، عبر FireManager::ignite الموجود عندك، فتحترق وتنتشر
    بقواعد نظام النار نفسه (تحتاج أرضًا صلبة أو وقودًا مجاورًا).
  * أثناء المطر في البيومات غير الباردة: كل ثانية، كل نار مكشوفة للسماء يُطفئها
    المطر باحتمال 30%.

يحتاج أن يكون apply_thunder.py مطبّقًا قبله.
الاستخدام:  python3 apply_thunder_fire.py [src/main.cpp]
"""
import shutil
import sys
from pathlib import Path

target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("src/main.cpp")
if not target.exists():
    sys.exit(f"لم أجد الملف: {target}")
text = target.read_text(encoding="utf-8")

if "THUNDERSTORM" not in text:
    sys.exit("طبّق apply_thunder.py أولًا.")
if "LIGHTNING_FIRE" in text:
    sys.exit("الباتش مطبّق من قبل. لا شيء لفعله.")


def replace_once(source, old, new, label):
    count = source.count(old)
    if count != 1:
        sys.exit(f"فشل: المرساة '{label}' ظهرت {count} مرة (المتوقع 1). لم أعدّل شيئًا.")
    return source.replace(old, new, 1)


# 1) البرق يشعل النار عند نقطة الضربة وحولها
text = replace_once(
    text,
    "0.55f + 0.45f * nearness);\n",
    """0.55f + 0.45f * nearness);
                            // LIGHTNING_FIRE: the strike tries to set fire to the ground it
                            // hits and to up to three cells around it, like Minecraft.
                            for (int attempt = 0; attempt < 4; ++attempt) {
                                const int spreadX =
                                    attempt == 0 ? 0 : static_cast<int>(std::floor(unit() * 3.0f)) - 1;
                                const int spreadY =
                                    attempt == 0 ? 0 : static_cast<int>(std::floor(unit() * 3.0f)) - 1;
                                const int spreadZ =
                                    attempt == 0 ? 0 : static_cast<int>(std::floor(unit() * 3.0f)) - 1;
                                BlockRayHit fireHit{};
                                fireHit.blockType = Block::Air;
                                fireHit.placement.x = strikeX + spreadX;
                                fireHit.placement.y = strikeY + spreadY;
                                fireHit.placement.z = strikeZ + spreadZ;
                                fireHit.block = fireHit.placement;
                                fires.ignite(world, fireHit);
                            }
""",
    "strike flash",
)

# 2) المطر يطفئ النار المكشوفة للسماء
text = replace_once(
    text,
    "                worldLightningFlash = std::max(0.0f, worldLightningFlash - deltaTime * 2.4f);\n",
    """                worldLightningFlash = std::max(0.0f, worldLightningFlash - deltaTime * 2.4f);
                // LIGHTNING_FIRE: rain puts out fires that are open to the sky.
                {
                    static float rainFireTimer = 0.0f;
                    rainFireTimer -= deltaTime;
                    if (rainFireTimer <= 0.0f) {
                        rainFireTimer = 1.0f;
                        if (worldWeatherIntensity > 0.5f &&
                            !stormCold(static_cast<int>(std::floor(eye.x)),
                                       static_cast<int>(std::floor(eye.z)))) {
                            for (const FireCell& rainFire : fires.cells()) {
                                bool openToSky = true;
                                for (int y = rainFire.y + 1; y < 192 && openToSky; ++y)
                                    openToSky = !isSolidAt(rainFire.x, y, rainFire.z);
                                if (openToSky && unit() < 0.3f)
                                    world.setBlockAtWorld(rainFire.x, rainFire.y, rainFire.z,
                                                          Block::Air);
                            }
                        }
                    }
                }
""",
    "flash decay line",
)

backup = target.with_name(target.name + ".before_thunder_fire")
if not backup.exists():
    shutil.copy2(target, backup)
target.write_text(text, encoding="utf-8")
print(f"تم: البرق يشعل النار والمطر يطفئها في {target}")
