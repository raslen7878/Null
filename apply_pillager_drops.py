#!/usr/bin/env python3
"""apply_pillager_drops.py - المغير يُسقط من 5 إلى 8 سهام عند موته.

نفس آلية سقوط الأغراض عند الهيكل العظمي (pendingDrops / CraftItem::Arrow).
(سقوط الكروسبو نفسه يحتاج تعريف عنصر كروسبو في اللعبة، وهذا لاحقًا.)

الاستخدام (من مجلد المشروع):
    python3 apply_pillager_drops.py [مجلد المشروع] [--min=5] [--max=8]
يمكن تشغيله مجددًا بأرقام أخرى لتغيير المدى. يحفظ نسخة احتياطية .before_drops.
"""
import re
import shutil
import sys
from pathlib import Path

positional = [a for a in sys.argv[1:] if not a.startswith("--")]
options = {a.split("=", 1)[0]: a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--") and "=" in a}
root = Path(positional[0]) if positional else Path(".")
try:
    low = int(options.get("--min", "5"))
    high = int(options.get("--max", "8"))
except ValueError:
    sys.exit("--min و --max يجب أن يكونا عددين صحيحين")
if low < 0 or high < low:
    sys.exit("يجب أن يكون 0 <= min <= max")

cpp_path = root / "src" / "entities" / "mobs" / "hostile" / "pillager" / "Pillager.cpp"
if not cpp_path.exists():
    sys.exit(f"لم أجد {cpp_path} - طبّق apply_pillager.py أولًا.")
text = cpp_path.read_text(encoding="utf-8")

DROP_CODE = """        // PILLAGER_DROPS: {low} to {high} arrows, like the skeleton's drops.
        static std::mt19937 lootRandom{{std::random_device{{}}()}};
        const int arrows = std::uniform_int_distribution<int>({low}, {high})(lootRandom);
        if (arrows > 0)
            pendingDrops.push_back({{Block::Air, arrows, ToolType::None, 0, CraftItem::Arrow}});
"""

if "PILLAGER_DROPS" in text:
    # تغيير المدى فقط
    pattern = re.compile(r"(std::uniform_int_distribution<int>\()(\d+), (\d+)(\)\(lootRandom\);)")
    text, count = pattern.subn(rf"\g<1>{low}, {high}\g<4>", text, count=1)
    if count != 1:
        sys.exit("فشل: لم أجد سطر المدى لتعديله.")
    text = re.sub(
        r"// PILLAGER_DROPS: \d+ to \d+ arrows", f"// PILLAGER_DROPS: {low} to {high} arrows", text, count=1
    )
    message = f"تم: مدى سهام المغير الآن من {low} إلى {high}."
else:
    old = (
        "void Pillager::onHurt(bool died) {\n"
        "    pendingSounds.push_back(died ? MobSound::PillagerDeath : MobSound::PillagerHurt);\n"
        "}\n"
    )
    if text.count(old) != 1:
        sys.exit("فشل: لم أجد Pillager::onHurt بالشكل المتوقع. لم أعدّل شيئًا.")
    new = (
        "void Pillager::onHurt(bool died) {\n"
        "    pendingSounds.push_back(died ? MobSound::PillagerDeath : MobSound::PillagerHurt);\n"
        "    if (died) {\n" + DROP_CODE.format(low=low, high=high) + "    }\n"
        "}\n"
    )
    text = text.replace(old, new, 1)
    message = f"تم: المغير يُسقط من {low} إلى {high} سهام عند موته."

backup = cpp_path.with_name(cpp_path.name + ".before_drops")
if not backup.exists():
    shutil.copy2(cpp_path, backup)
cpp_path.write_text(text, encoding="utf-8")
print(message)
print("أعد بناء المشروع.")
