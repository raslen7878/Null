#!/usr/bin/env python3
"""revert_particle_slowmo.py - يعيد حجم جسيمات الكسر وعمرها إلى الوضع الطبيعي.

يغيّر فقط LIFETIME_SCALE و SIZE_SCALE إلى 1.0 ويُبقي إصلاح العشب كما هو.
الاستخدام:  python3 revert_particle_slowmo.py [src/BlockBreakParticles.cpp]
"""
import shutil
import sys
from pathlib import Path

target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("src/BlockBreakParticles.cpp")
if not target.exists():
    sys.exit(f"لم أجد الملف: {target}")
text = target.read_text(encoding="utf-8")

for old, new in (
    ("constexpr float LIFETIME_SCALE = 4.0f;", "constexpr float LIFETIME_SCALE = 1.0f;"),
    ("constexpr float SIZE_SCALE = 2.5f;", "constexpr float SIZE_SCALE = 1.0f;"),
):
    if text.count(old) != 1:
        sys.exit("لم أجد قيم الاختبار (ربما أُعيدت من قبل). لم أعدّل شيئًا.")
    text = text.replace(old, new, 1)

backup = target.with_name(target.name + ".before_revert_slowmo")
if not backup.exists():
    shutil.copy2(target, backup)
target.write_text(text, encoding="utf-8")
print(f"تم: عادت جسيمات الكسر إلى الحجم والعمر الطبيعيين في {target}")
