#!/usr/bin/env python3
"""apply_grass_particles.py - يجعل جسيمات كسر العشب تظهر.

السبب: صورة العشب أغلبها شفاف، فقطعة 4x4 بكسل العشوائية تخرج شفافة فلا ترى شيئًا.
الحل: في جسيمات العشب (ShortGrass / TallGrass / TallGrassTop) تتحول البكسلات الشفافة
إلى قطع خضراء (بلون العشب حسب البيوم)، والبكسلات الأصلية تبقى كما هي.

الاستخدام (من مجلد المشروع):
    python3 apply_grass_particles.py [src/BlockBreakParticles.cpp]
"""
import shutil
import sys
from pathlib import Path

target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("src/BlockBreakParticles.cpp")
if not target.exists():
    sys.exit(f"لم أجد الملف: {target}")
text = target.read_text(encoding="utf-8")
if "GRASS_PARTICLES" in text:
    sys.exit("الباتش مطبّق من قبل. لا شيء لفعله.")


def replace_once(source, old, new, label):
    count = source.count(old)
    if count != 1:
        sys.exit(f"فشل: المرساة '{label}' ظهرت {count} مرة (المتوقع 1). لم أعدّل شيئًا.")
    return source.replace(old, new, 1)


# 1) الشيدر: وضع التلوين >= 3 يعني "جسيم عشب" (التلوين الأصلي = القيمة - 3)
text = replace_once(
    text,
    "void main() {\n"
    "    vec4 texel = texture(textureAtlas, uv);\n"
    "    if (particleTintMode.x > 1.5) texel.rgb = tintGrassFringe(texel.rgb, particleTint.rgb);\n"
    "    else if (particleTintMode.x > 0.5) texel.rgb *= particleTint.rgb;\n"
    "    fragmentColor = vec4(texel.rgb * particleTintMode.y,\n"
    "                         texel.a * particleTint.a);\n"
    "})\";",
    "void main() {\n"
    "    vec4 texel = texture(textureAtlas, uv);\n"
    "    float tintMode = particleTintMode.x;\n"
    "    // GRASS_PARTICLES: grass plants are mostly transparent; show those pixels as green bits.\n"
    "    if (tintMode > 2.5) {\n"
    "        tintMode -= 3.0;\n"
    "        if (texel.a < 0.5) texel = vec4(0.78, 0.78, 0.78, 1.0);\n"
    "    }\n"
    "    if (tintMode > 1.5) texel.rgb = tintGrassFringe(texel.rgb, particleTint.rgb);\n"
    "    else if (tintMode > 0.5) texel.rgb *= particleTint.rgb;\n"
    "    fragmentColor = vec4(texel.rgb * particleTintMode.y,\n"
    "                         texel.a * particleTint.a);\n"
    "})\";",
    "fragment shader main",
)

# 2) spawnBurst: علّم جسيمات العشب بإضافة 3 إلى وضع التلوين
text = replace_once(
    text,
    "        particle.tintMode = tint[3];\n",
    "        // GRASS_PARTICLES: +3 marks grass plants (see the fragment shader).\n"
    "        particle.tintMode = tint[3] + ((type == Block::ShortGrass || type == Block::TallGrass ||\n"
    "                                        type == Block::TallGrassTop)\n"
    "                                           ? 3.0f\n"
    "                                           : 0.0f);\n",
    "spawnBurst tint mode",
)

backup = target.with_name(target.name + ".before_grass_particles")
if not backup.exists():
    shutil.copy2(target, backup)
target.write_text(text, encoding="utf-8")
print(f"تم: جسيمات العشب ستظهر الآن في {target}")
