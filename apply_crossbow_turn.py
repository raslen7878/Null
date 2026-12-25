#!/usr/bin/env python3
"""apply_crossbow_turn.py - تصحيح اتجاه الكروسبو + مفتاح لتجربة الاتجاهات بدون إعادة بناء.

ما لاحظته في لقطتك: الذراعان تشيران للأمام لكن الكروسبو يشير نحو جانب المغير الأيمن
(مدار 90 درجة تقريبًا). لذلك:
  1) القيمة الافتراضية CrossbowTurnDegrees صارت +45 بدل -45.
  2) صارت متغيّرًا يمكن تبديله أثناء اللعب: المفتاح  [  يدور على
     +45 / -45 / +135 / -135 ويطبع القيمة في الطرفية. عند أن يبدو الكروسبو للأمام
     أخبرني بالقيمة وأثبّتها.

يحتاج apply_crossbow.py مطبّقًا قبله.
الاستخدام (من مجلد المشروع):
    python3 apply_crossbow_turn.py [مجلد المشروع]
يحفظ نسخة احتياطية .before_crossbow_turn.
"""
import shutil
import sys
from pathlib import Path

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
src = root / "src"
hpp_path = src / "entities" / "mobs" / "hostile" / "pillager" / "PillagerModel.hpp"
if not hpp_path.exists():
    sys.exit(f"لم أجد {hpp_path} - طبّق apply_pillager.py وapply_crossbow.py أولًا.")


def find_main():
    direct = src / "main.cpp"
    if direct.exists():
        return direct
    matches = [p for p in src.rglob("main.cpp") if "Decompiled" not in p.parts]
    if len(matches) == 1:
        return matches[0]
    sys.exit("لم أجد main.cpp (أو وجدت أكثر من واحد) تحت src")


def replace_once(source, old, new, label):
    count = source.count(old)
    if count != 1:
        sys.exit(f"فشل: المرساة '{label}' ظهرت {count} مرة (المتوقع 1). لم أعدّل شيئًا.")
    return source.replace(old, new, 1)


main_path = find_main()
hpp_text = hpp_path.read_text(encoding="utf-8")
main_text = main_path.read_text(encoding="utf-8")
if "CrossbowAim" not in hpp_text:
    sys.exit("طبّق apply_crossbow.py أولًا.")
if "CROSSBOW_TURN_KEY" in main_text:
    sys.exit("التعديل مطبّق من قبل. لا شيء لفعله.")

hpp_text = replace_once(
    hpp_text,
    "constexpr float CrossbowTurnDegrees = -45.0f;",
    "// (a variable now: the [ key cycles it while playing, see main.cpp CROSSBOW_TURN_KEY)\n"
    "inline float CrossbowTurnDegrees = 45.0f;",
    "CrossbowTurnDegrees",
)

KEY_BLOCK = (
    "        setNightKeyWasDown = setNightKeyDown;\n"
    "        // CROSSBOW_TURN_KEY: [ cycles the crossbow's direction (+45, -45, +135, -135).\n"
    "        {\n"
    "            static bool crossbowTurnKeyWasDown = false;\n"
    "            static int crossbowTurnIndex = 0;\n"
    "            const bool crossbowTurnKeyDown =\n"
    "                glfwGetKey(window, GLFW_KEY_LEFT_BRACKET) == GLFW_PRESS;\n"
    "            if (crossbowTurnKeyDown && !crossbowTurnKeyWasDown && !typingSearch) {\n"
    "                constexpr float Turns[4] = {45.0f, -45.0f, 135.0f, -135.0f};\n"
    "                crossbowTurnIndex = (crossbowTurnIndex + 1) % 4;\n"
    "                PillagerModel::CrossbowTurnDegrees = Turns[crossbowTurnIndex];\n"
    "                std::cout << \"Crossbow turn: \" << PillagerModel::CrossbowTurnDegrees\n"
    "                          << \" degrees\\n\";\n"
    "            }\n"
    "            crossbowTurnKeyWasDown = crossbowTurnKeyDown;\n"
    "        }\n"
)
main_text = replace_once(
    main_text, "        setNightKeyWasDown = setNightKeyDown;\n", KEY_BLOCK, "night key line"
)

for path, new_text in ((hpp_path, hpp_text), (main_path, main_text)):
    backup = path.with_name(path.name + ".before_crossbow_turn")
    if not backup.exists():
        shutil.copy2(path, backup)
    path.write_text(new_text, encoding="utf-8")

print("تم: الاتجاه الافتراضي +45، والمفتاح [ يدور على الاتجاهات الأربعة.")
print("ابنِ، أنشئ مغيرًا، وانظر إلى جانبه؛ اضغط [ حتى يشير الكروسبو للأمام مع الذراعين.")
