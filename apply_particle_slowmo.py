#!/usr/bin/env python3
"""apply_particle_slowmo.py - اختبار مؤقت: جسيمات الكسر أكبر وتبقى أطول.

يضرب عمر الجسيم x4 وحجمه x2.5 في كسر البلوكات فقط، لترى بوضوح هل تظهر
جسيمات العشب وكيف تتصرف مقارنة بالحجر والتراب.

للتراجع: انسخ BlockBreakParticles.cpp.before_slowmo فوق الملف
(أو غيّر LIFETIME_SCALE و SIZE_SCALE في الملف إلى 1.0f).

الاستخدام:  python3 apply_particle_slowmo.py [src/BlockBreakParticles.cpp]
"""
import shutil
import sys
from pathlib import Path

target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("src/BlockBreakParticles.cpp")
if not target.exists():
    sys.exit(f"لم أجد الملف: {target}")
text = target.read_text(encoding="utf-8")
if "PARTICLE_SLOWMO" in text:
    sys.exit("الاختبار مضاف من قبل. لا شيء لفعله.")


def replace_once(source, old, new, label):
    count = source.count(old)
    if count != 1:
        sys.exit(f"فشل: المرساة '{label}' ظهرت {count} مرة (المتوقع 1). لم أعدّل شيئًا.")
    return source.replace(old, new, 1)


text = replace_once(
    text,
    "constexpr float Gravity = 12.0f;\n",
    "constexpr float Gravity = 12.0f;\n"
    "constexpr float LIFETIME_SCALE = 4.0f; // PARTICLE_SLOWMO: temporary test values\n"
    "constexpr float SIZE_SCALE = 2.5f;\n",
    "gravity constant",
)
text = replace_once(
    text,
    "        const float sampledSize = 0.055f + unit() * 0.075f;\n",
    "        const float sampledSize = (0.055f + unit() * 0.075f) * SIZE_SCALE;\n",
    "burst size",
)
text = replace_once(
    text,
    "        particle.lifetime = 0.35f + unit() * 0.45f;\n",
    "        particle.lifetime = (0.35f + unit() * 0.45f) * LIFETIME_SCALE;\n",
    "burst lifetime",
)

backup = target.with_name(target.name + ".before_slowmo")
if not backup.exists():
    shutil.copy2(target, backup)
target.write_text(text, encoding="utf-8")
print(f"تم: جسيمات الكسر الآن أكبر وأطول عمرًا في {target}")
print("اكسر عشبًا ثم حجرًا وتراب، وأخبرني ما الذي يظهر في كل حالة.")
