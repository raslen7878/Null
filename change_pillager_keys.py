#!/usr/bin/env python3
"""change_pillager_keys.py - يغيّر مفاتيح الاختبار الخاصة بالمغير.

  --turn-key=J     مفتاح تدوير اتجاه الكروسبو (الحالي [ ، الجديد الافتراضي J)
  --spawn-key=F8   مفتاح إنشاء المغير (اختياري؛ الحالي هو مفتاح البغل F7)

الاسم هو ما بعد GLFW_KEY_ مثل: J  K  F8  RIGHT_BRACKET  GRAVE_ACCENT  SLASH
يرفض مفتاحًا مستعملًا في main.cpp فعلًا، حتى لا يتعارض مع شيء آخر.

الاستخدام (من مجلد المشروع):
    python3 change_pillager_keys.py                       # مفتاح التدوير -> J
    python3 change_pillager_keys.py --turn-key=RIGHT_BRACKET
    python3 change_pillager_keys.py --spawn-key=J --turn-key=K
يمكن تشغيله أكثر من مرة لتغيير المفتاح مجددًا. يحفظ نسخة احتياطية .before_keys.
"""
import re
import shutil
import sys
from pathlib import Path

positional = [a for a in sys.argv[1:] if not a.startswith("--")]
options = {a.split("=", 1)[0]: a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--") and "=" in a}
root = Path(positional[0]) if positional else Path(".")
turn_key = options.get("--turn-key", "J").upper()
spawn_key = options.get("--spawn-key", "").upper()

main_path = root / "src" / "main.cpp"
if not main_path.exists():
    sys.exit(f"لم أجد {main_path} - شغّل السكربت من مجلد المشروع.")
text = main_path.read_text(encoding="utf-8")

for name in (turn_key, spawn_key):
    if name and not re.fullmatch(r"[A-Z0-9_]+", name):
        sys.exit(f"اسم مفتاح غير صالح: {name}")

turn_pattern = re.compile(
    r"(crossbowTurnKeyDown =\s*glfwGetKey\(window, GLFW_KEY_)([A-Z0-9_]+)(\) == GLFW_PRESS;)"
)
spawn_pattern = re.compile(
    r"(glfwGetKey\(window, GLFW_KEY_)([A-Z0-9_]+)(\) == GLFW_PRESS;\n"
    r"\s*if \(spawn\w+KeyDown && !spawn\w+KeyWasDown && hasTarget && !inventoryOpen &&\n"
    r"\s*!craftingOpen && !signEditorOpen\) \{\n"
    r"\s*entityManager\.spawn\(std::make_unique<Pillager>\(spawnPoint\(\)\)\);)"
)


def used_elsewhere(source, name, current):
    """عدد المرات التي يظهر فيها GLFW_KEY_<name> (ما عدا المفتاح الحالي نفسه)."""
    if name == current:
        return 0
    return len(re.findall(r"GLFW_KEY_" + re.escape(name) + r"\b", source))


changed = []
turn_match = turn_pattern.search(text)
if turn_match is None:
    print("تنبيه: لم أجد كتلة مفتاح تدوير الكروسبو (apply_crossbow_turn.py غير مطبّق؟)")
else:
    current = turn_match.group(2)
    if used_elsewhere(text, turn_key, current):
        sys.exit(f"المفتاح {turn_key} مستعمل في main.cpp فعلًا؛ اختر مفتاحًا آخر.")
    if current != turn_key:
        text = turn_pattern.sub(lambda m: m.group(1) + turn_key + m.group(3), text, count=1)
        text = text.replace(
            "// CROSSBOW_TURN_KEY: [ cycles the crossbow's direction",
            f"// CROSSBOW_TURN_KEY: {turn_key} cycles the crossbow's direction",
            1,
        )
        changed.append(f"مفتاح تدوير الكروسبو: {current} -> {turn_key}")
    else:
        changed.append(f"مفتاح تدوير الكروسبو أصلًا {turn_key}")

if spawn_key:
    spawn_match = spawn_pattern.search(text)
    if spawn_match is None:
        print("تنبيه: لم أجد كتلة إنشاء المغير بالشكل المتوقع؛ لم أغيّر مفتاح الإنشاء.")
    else:
        current = spawn_match.group(2)
        if used_elsewhere(text, spawn_key, current):
            sys.exit(f"المفتاح {spawn_key} مستعمل في main.cpp فعلًا؛ اختر مفتاحًا آخر.")
        if current != spawn_key:
            text = spawn_pattern.sub(lambda m: m.group(1) + spawn_key + m.group(3), text, count=1)
            changed.append(f"مفتاح إنشاء المغير: {current} -> {spawn_key}")
        else:
            changed.append(f"مفتاح إنشاء المغير أصلًا {spawn_key}")

if not changed:
    sys.exit("لم يتغير شيء.")

backup = main_path.with_name(main_path.name + ".before_keys")
if not backup.exists():
    shutil.copy2(main_path, backup)
main_path.write_text(text, encoding="utf-8")
print("تم:")
for line in changed:
    print("  " + line)
print("أعد بناء المشروع.")
