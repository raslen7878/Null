#!/usr/bin/env python3
"""apply_particle_debug.py - تشخيص مؤقت لجسيمات كسر البلوكات.

يضيف سطر طباعة في الطرفية عند كل كسر يُنشئ جسيمات، ليظهر لنا:
نوع البلوك، عدد الجسيمات المقبولة، الفتحات المتاحة، لون التلوين، ورقم الـtexture.

الاستخدام (من مجلد المشروع):
    python3 apply_particle_debug.py [src/BlockBreakParticles.cpp]
للتراجع: انسخ BlockBreakParticles.cpp.before_debug فوق الملف.
"""
import shutil
import sys
from pathlib import Path

target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("src/BlockBreakParticles.cpp")
if not target.exists():
    sys.exit(f"لم أجد الملف: {target}")
text = target.read_text(encoding="utf-8")
if "PARTICLE_DEBUG" in text:
    sys.exit("التشخيص مضاف من قبل. لا شيء لفعله.")


def replace_once(source, old, new, label):
    count = source.count(old)
    if count != 1:
        sys.exit(f"فشل: المرساة '{label}' ظهرت {count} مرة (المتوقع 1). لم أعدّل شيئًا.")
    return source.replace(old, new, 1)


text = replace_once(
    text,
    "#include <cstdint>\n#include <utility>\n",
    "#include <cstdint>\n#include <iostream> // PARTICLE_DEBUG\n#include <utility>\n",
    "includes",
)

text = replace_once(
    text,
    "        accepted += queueParticle(std::move(particle)) ? 1U : 0U;\n"
    "    }\n"
    "    return accepted > 0;\n"
    "}\n"
    "\n"
    "// EATING_PARTICLES: small pieces of the food icon",
    "        accepted += queueParticle(std::move(particle)) ? 1U : 0U;\n"
    "    }\n"
    "    // PARTICLE_DEBUG: temporary diagnostics for break bursts.\n"
    "    std::cerr << \"[particles] burst block=\" << static_cast<int>(type)\n"
    "              << \" plant=\" << (isPlantBlock(type) ? 1 : 0) << \" asked=\" << amount\n"
    "              << \" accepted=\" << accepted << \" freeSlots=\" << available\n"
    "              << \" tint=(\" << tint[0] << ',' << tint[1] << ',' << tint[2] << \" mode \"\n"
    "              << tint[3] << \") tile=\"\n"
    "              << static_cast<int>(Chunk::textureForBlock(type, static_cast<int>(BlockFace::Left)))\n"
    "              << '\\n';\n"
    "    return accepted > 0;\n"
    "}\n"
    "\n"
    "// EATING_PARTICLES: small pieces of the food icon",
    "spawnBurst end",
)

backup = target.with_name(target.name + ".before_debug")
if not backup.exists():
    shutil.copy2(target, backup)
target.write_text(text, encoding="utf-8")
print(f"تم: أضفت سطر التشخيص في {target}")
print("شغّل اللعبة من الطرفية، اكسر عشبًا ثم حجرًا، وانسخ لي سطور [particles].")
