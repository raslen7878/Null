#!/usr/bin/env python3
"""check_crossbow.py - يفحص لماذا لا يظهر الكروسبو، دون أن يعدّل أي شيء.

يتحقق من: تطبيق السكربتات، وجود صور الكروسبو (16x16)، وجود الأصوات، وأن اللعبة بُنيت
بعد آخر تعديل في ملفات المغير.

الاستخدام (من مجلد المشروع):
    python3 check_crossbow.py [مجلد المشروع]
"""
import struct
import sys
from pathlib import Path

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
folder = root / "src" / "entities" / "mobs" / "hostile" / "pillager"
problems = []


def say(ok, text):
    print(("[ok]   " if ok else "[خطأ] ") + text)
    if not ok:
        problems.append(text)


def png_size(path):
    try:
        with open(path, "rb") as f:
            header = f.read(24)
        if header[:8] != b"\x89PNG\r\n\x1a\n":
            return None
        return struct.unpack(">II", header[16:24])
    except OSError:
        return None


print(f"مجلد المشروع: {root.resolve()}\n")

# 1) السكربتات
model_hpp = folder / "PillagerModel.hpp"
model_cpp = folder / "PillagerModel.cpp"
pillager_cpp = folder / "Pillager.cpp"
for path in (model_hpp, model_cpp, pillager_cpp):
    if not path.exists():
        say(False, f"الملف غير موجود: {path} (طبّق apply_pillager.py)")
if model_hpp.exists() and model_cpp.exists() and pillager_cpp.exists():
    applied_model = "CrossbowAim" in model_hpp.read_text(encoding="utf-8")
    say(applied_model, "apply_crossbow.py مطبّق على PillagerModel"
        if applied_model else "apply_crossbow.py غير مطبّق: PillagerModel.hpp لا يحتوي CrossbowAim")
    applied_draw = "crossbowFrame" in pillager_cpp.read_text(encoding="utf-8")
    say(applied_draw, "Pillager::draw يختار حالة الكروسبو"
        if applied_draw else "Pillager::draw قديم (لا يحتوي crossbowFrame)")
    sound_ok = "PillagerCrossbowShoot" in pillager_cpp.read_text(encoding="utf-8")
    print(("[ok]   " if sound_ok else "[تنبيه] ") +
          ("أصوات الكروسبو مربوطة" if sound_ok else "أصوات الكروسبو غير مربوطة (apply_crossbow_sound.py)"))

# 2) صور الكروسبو
print()
for name in ("crossbow_standby", "crossbow_pulling_0", "crossbow_pulling_1",
             "crossbow_pulling_2", "crossbow_arrow"):
    path = root / "assets" / "textures" / "items" / f"{name}.png"
    size = png_size(path)
    if size is None:
        say(False, f"الصورة غير موجودة أو ليست PNG: {path}")
    else:
        say(size == (16, 16), f"{path.name}: {size[0]}x{size[1]}"
            + ("" if size == (16, 16) else " (المتوقع 16x16)"))
skin = root / "assets" / "textures" / "entity" / "illager" / "pillager.png"
size = png_size(skin)
say(size == (64, 64), f"pillager.png: {size[0]}x{size[1]}" if size else f"الصورة غير موجودة: {skin}")

# 3) الأصوات (اختيارية)
print()
audio = root / "assets" / "audio" / "item" / "crossbow"
for name in ("loading_start.ogg", "loading_middle1.ogg", "loading_end.ogg", "shoot1.ogg"):
    exists = (audio / name).exists()
    print(("[ok]   " if exists else "[تنبيه] ") + (f"{name}" if exists else f"{name} غير موجود في {audio}"))

# 4) هل بُنيت اللعبة بعد التعديل؟
print()
sources = [p for p in (model_hpp, model_cpp, pillager_cpp) if p.exists()]
newest = max((p.stat().st_mtime for p in sources), default=0)
binaries = [
    p for p in list(root.glob("**/mini_voxel")) + list(root.glob("**/mini_voxel.exe"))
    if p.is_file() and "CMakeFiles" not in p.parts
]
if not binaries:
    print("[تنبيه] لم أجد ملف اللعبة (mini_voxel) تحت المشروع؛ تأكد أنك أعدت البناء.")
else:
    binary = max(binaries, key=lambda p: p.stat().st_mtime)
    fresh = binary.stat().st_mtime >= newest
    say(fresh, f"{binary} أحدث من ملفات المغير"
        if fresh else f"{binary} أقدم من ملفات المغير: أعد البناء (cmake --build) ثم شغّل اللعبة")

print()
if problems:
    print(f"وجدت {len(problems)} مشكلة؛ أصلحها بالترتيب المذكور ثم جرّب.")
else:
    print("كل شيء سليم من جهة الملفات. أرسل لي لقطة من جانب المغير وسجل الطرفية بعد التشغيل.")
