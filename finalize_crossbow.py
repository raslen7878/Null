#!/usr/bin/env python3
"""finalize_crossbow.py - يثبّت اتجاه الكروسبو ويرفعه.

  * CrossbowTurnDegrees = -45 (القيمة التي اخترتها).
  * يرفع الكروسبو: CenterY من 21 إلى القيمة المطلوبة (الافتراضي 22.5 = أعلى بـ1.5 بكسل).
  * مفتاح التدوير يبقى للتجربة (يبدأ من -45)، أو يُحذف بالخيار --remove-key.

الاستخدام (من مجلد المشروع):
    python3 finalize_crossbow.py                      # اتجاه -45، ارتفاع 22.5
    python3 finalize_crossbow.py --height=23.5        # أعلى قليلًا
    python3 finalize_crossbow.py --height=22.5 --remove-key
(الارتفاع الأصلي كان 21؛ كل 1.0 = بكسل واحد من الموديل.)
يمكن تشغيله مرات لتغيير الارتفاع. يحفظ نسخة احتياطية .before_finalize.
"""
import re
import shutil
import sys
from pathlib import Path

positional = [a for a in sys.argv[1:] if not a.startswith("--")]
flags = {a.split("=", 1)[0]: (a.split("=", 1)[1] if "=" in a else "") for a in sys.argv[1:] if a.startswith("--")}
root = Path(positional[0]) if positional else Path(".")
try:
    height = float(flags.get("--height", "22.5"))
except ValueError:
    sys.exit("--height يجب أن يكون رقمًا، مثل 22.5")
remove_key = "--remove-key" in flags

folder = root / "src" / "entities" / "mobs" / "hostile" / "pillager"
hpp_path = folder / "PillagerModel.hpp"
cpp_path = folder / "PillagerModel.cpp"
main_path = root / "src" / "main.cpp"
for path in (hpp_path, cpp_path):
    if not path.exists():
        sys.exit(f"لم أجد {path} - طبّق apply_pillager.py وapply_crossbow.py أولًا.")

hpp = hpp_path.read_text(encoding="utf-8")
cpp = cpp_path.read_text(encoding="utf-8")
if "CrossbowAim" not in hpp:
    sys.exit("طبّق apply_crossbow.py أولًا.")

changes = []

# الاتجاه: قد يكون constexpr (قبل apply_crossbow_turn.py) أو inline (بعده)
turn_pattern = re.compile(r"(?:inline|constexpr) float CrossbowTurnDegrees = (-?[0-9.]+)f;")
match = turn_pattern.search(hpp)
if match is None:
    sys.exit("لم أجد CrossbowTurnDegrees في PillagerModel.hpp.")
if match.group(1) != "-45.0":
    hpp = turn_pattern.sub("inline float CrossbowTurnDegrees = -45.0f;", hpp, count=1)
    changes.append(f"اتجاه الكروسبو: {match.group(1)} -> -45.0")
else:
    changes.append("اتجاه الكروسبو أصلًا -45")

# الارتفاع
height_pattern = re.compile(r"constexpr float CenterY = (-?[0-9.]+)f;")
match = height_pattern.search(cpp)
if match is None:
    sys.exit("لم أجد CenterY في PillagerModel.cpp.")
new_height = f"{height:.2f}".rstrip("0").rstrip(".")
if "." not in new_height:
    new_height += ".0"
if float(match.group(1)) != height:
    cpp = height_pattern.sub(f"constexpr float CenterY = {new_height}f;", cpp, count=1)
    changes.append(f"ارتفاع الكروسبو CenterY: {match.group(1)} -> {new_height}")
else:
    changes.append(f"ارتفاع الكروسبو أصلًا {new_height}")

# main.cpp: مفتاح التدوير يبدأ من -45 أو يُحذف
new_main = None
if main_path.exists():
    main = main_path.read_text(encoding="utf-8")
    block_pattern = re.compile(
        r"        // CROSSBOW_TURN_KEY:.*?crossbowTurnKeyWasDown = crossbowTurnKeyDown;\n        \}\n",
        re.S,
    )
    if "CROSSBOW_TURN_KEY" in main:
        if remove_key:
            main, count = block_pattern.subn("", main, count=1)
            if count:
                changes.append("حذفت مفتاح تدوير الكروسبو من main.cpp")
        else:
            main, count = re.subn(r"static int crossbowTurnIndex = \d;", "static int crossbowTurnIndex = 1;", main, count=1)
            if count:
                changes.append("مفتاح التدوير يبدأ من -45")
        new_main = main

for path, new_text in ((hpp_path, hpp), (cpp_path, cpp)) + (((main_path, new_main),) if new_main else ()):
    backup = path.with_name(path.name + ".before_finalize")
    if not backup.exists():
        shutil.copy2(path, backup)
    path.write_text(new_text, encoding="utf-8")

print("تم:")
for line in changes:
    print("  " + line)
print("أعد بناء المشروع.")
