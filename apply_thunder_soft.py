#!/usr/bin/env python3
"""apply_thunder_soft.py - يجعل شكل البرق أنعم وأرفع.

بدل الخط المتعرّج الحاد: مسار يتمايل بنعومة (بزخم) ويتجه إلى نقطة الاصطدام،
مرسوم بجسيمات أصغر وأكثف بلون أبيض مزرق، مع هالة زرقاء خفيفة حوله.

يحتاج أن يكون apply_thunder.py مطبّقًا قبله.
الاستخدام:  python3 apply_thunder_soft.py [src/main.cpp]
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
if "THUNDER_SOFT" in text:
    sys.exit("الباتش مطبّق من قبل. لا شيء لفعله.")

START = "                            // Jagged bolt from the clouds down to the ground, built from\n"
END = "                            // Sparks where it hits the ground.\n"
if text.count(START) != 1 or text.count(END) != 1:
    sys.exit("فشل: لم أجد كود البرق الأصلي بالشكل المتوقع. لم أعدّل شيئًا.")
begin = text.index(START)
finish = text.index(END)
if finish < begin:
    sys.exit("فشل: ترتيب الكود غير متوقع. لم أعدّل شيئًا.")

NEW_BOLT = """                            // THUNDER_SOFT: a thin, smooth bolt. The path wanders gently (drift
                            // with momentum) and converges on the strike point; it is drawn with
                            // small dense sprites plus a faint bluish halo.
                            {
                                const float targetX = static_cast<float>(strikeX) + 0.5f;
                                const float targetZ = static_cast<float>(strikeZ) + 0.5f;
                                const int topY = std::min(strikeY + 70, 198);
                                const float span = static_cast<float>(std::max(1, topY - strikeY));
                                float wanderX = 0.0f;
                                float wanderZ = 0.0f;
                                float driftX = 0.0f;
                                float driftZ = 0.0f;
                                for (int y = topY; y >= strikeY; --y) {
                                    driftX = driftX * 0.82f + (unit() - 0.5f) * 0.20f;
                                    driftZ = driftZ * 0.82f + (unit() - 0.5f) * 0.20f;
                                    wanderX += driftX;
                                    wanderZ += driftZ;
                                    // 1 at the top of the bolt, 0 at the ground.
                                    const float height = static_cast<float>(y - strikeY) / span;
                                    const float boltX = targetX + wanderX * height;
                                    const float boltZ = targetZ + wanderZ * height;
                                    for (int part = 0; part < 3; ++part) {
                                        spawnDescribedParticle(
                                            "smoke",
                                            Vec3{boltX, static_cast<float>(y) + part * 0.34f,
                                                 boltZ},
                                            Vec3{0.0f, 0.0f, 0.0f}, 0.93f, 0.96f, 1.0f, 0.28f,
                                            0.30f + unit() * 0.12f, 0.0f, 0.0f, 0.0f, false,
                                            0.0f, 0.7f, false, false);
                                    }
                                    if (y % 3 == 0) {
                                        spawnDescribedParticle(
                                            "smoke", Vec3{boltX, static_cast<float>(y), boltZ},
                                            Vec3{0.0f, 0.0f, 0.0f}, 0.55f, 0.66f, 1.0f, 0.80f,
                                            0.22f + unit() * 0.10f, 0.0f, 0.0f, 0.0f, false,
                                            0.0f, 0.7f, false, false);
                                    }
                                }
                            }
"""
text = text[:begin] + NEW_BOLT + text[finish:]

backup = target.with_name(target.name + ".before_thunder_soft")
if not backup.exists():
    shutil.copy2(target, backup)
target.write_text(text, encoding="utf-8")
print(f"تم: البرق الآن أنعم في {target}")
print("إن ظهرت فجوات في عمود البرق فقد امتلأ حد الجسيمات؛ أخبرني وأقلّل العدد.")
