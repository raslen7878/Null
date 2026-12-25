#!/usr/bin/env python3
"""apply_crossbow_sound.py - أصوات الكروسبو الحقيقية للمغير.

  * بداية الشحن (بعد 20% منه): loading_start
  * منتصف الشحن (عند 50%):    loading_middle (4 أصوات عشوائية)
  * اكتمال الشحن:               loading_end
  * الإطلاق:                    shoot (3 أصوات)  بدل صوت القوس المؤقت

الملفات (استخرجتها): assets/audio/item/crossbow/
    loading_start.ogg, loading_middle1-4.ogg, loading_end.ogg, shoot1-3.ogg
(بدونها لا يصدر صوت ولا يحدث خطأ. quick_charge غير مستعمل.)

يحتاج apply_pillager.py وapply_crossbow.py مطبّقين قبله.
الاستخدام (من مجلد المشروع):
    python3 apply_crossbow_sound.py [مجلد المشروع]
يحفظ نسخة احتياطية .before_crossbow_sound لكل ملف يعدّله.
"""
import shutil
import sys
from pathlib import Path

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
src = root / "src"
if not src.is_dir():
    sys.exit(f"لم أجد مجلد src في {root.resolve()} - شغّل السكربت من مجلد المشروع.")


def find_file(name):
    direct = src / name
    if direct.exists():
        return direct
    matches = [p for p in src.rglob(name) if "Decompiled" not in p.parts and not p.name.endswith("bak")]
    if len(matches) == 1:
        return matches[0]
    sys.exit(f"لم أجد {name} (أو وجدت أكثر من ملف) تحت {src}")


def replace_once(source, old, new, label):
    count = source.count(old)
    if count != 1:
        sys.exit(f"فشل: المرساة '{label}' ظهرت {count} مرة (المتوقع 1). لم أعدّل شيئًا.")
    return source.replace(old, new, 1)


def insert_before_last(source, marker, addition, label):
    index = source.rfind(marker)
    if index < 0:
        sys.exit(f"فشل: لم أجد '{marker.strip()}' ({label}). لم أعدّل شيئًا.")
    return source[:index] + addition + source[index:]


def insert_before_in_region(source, region_start, marker, addition, label):
    start = source.find(region_start)
    if start < 0:
        sys.exit(f"فشل: لم أجد '{region_start}' ({label}). لم أعدّل شيئًا.")
    index = source.find(marker, start)
    if index < 0:
        sys.exit(f"فشل: لم أجد '{marker.strip()}' بعد '{region_start}' ({label}). لم أعدّل شيئًا.")
    return source[:index] + addition + source[index:]


mobsound_path = find_file("MobSound.hpp")
sound_cpp_path = find_file("SoundManager.cpp")
pillager_cpp_path = find_file("Pillager.cpp")
texts = {p: p.read_text(encoding="utf-8") for p in (mobsound_path, sound_cpp_path, pillager_cpp_path)}

if "PillagerDeath" not in texts[mobsound_path] or "CrossbowAttackGoal" not in texts[pillager_cpp_path]:
    sys.exit("طبّق apply_pillager.py أولًا.")
if "PillagerCrossbowShoot" in texts[mobsound_path]:
    sys.exit("أصوات الكروسبو مضافة من قبل. لا شيء لفعله.")
if "CrossbowAim" not in find_file("PillagerModel.hpp").read_text(encoding="utf-8"):
    print("تنبيه: apply_crossbow.py غير مطبّق؛ الأصوات ستعمل لكن بلا كروسبو مرئي.")

# ------------------------------------------------------------------ MobSound.hpp
texts[mobsound_path] = insert_before_last(
    texts[mobsound_path],
    "    Count\n};",
    "    // PILLAGER_CROSSBOW\n"
    "    PillagerCrossbowLoadStart,\n"
    "    PillagerCrossbowLoadMiddle,\n"
    "    PillagerCrossbowLoadEnd,\n"
    "    PillagerCrossbowShoot,\n",
    "MobSound Count",
)

# ------------------------------------------------------------------ SoundManager.cpp
texts[sound_cpp_path] = insert_before_in_region(
    texts[sound_cpp_path],
    "float mobBaseGain(MobSound sound) {",
    "    case MobSound::Count:",
    "    // PILLAGER_CROSSBOW\n"
    "    case MobSound::PillagerCrossbowLoadStart: return 0.8f;\n"
    "    case MobSound::PillagerCrossbowLoadMiddle: return 0.8f;\n"
    "    case MobSound::PillagerCrossbowLoadEnd: return 0.9f;\n"
    "    case MobSound::PillagerCrossbowShoot: return 1.0f;\n",
    "mob gain table",
)
texts[sound_cpp_path] = replace_once(
    texts[sound_cpp_path],
    "    };\n    for (const Source& source : sources) {\n",
    "        // PILLAGER_CROSSBOW\n"
    '        {MobSound::PillagerCrossbowLoadStart, "item/crossbow", {"loading_start.ogg"}},\n'
    '        {MobSound::PillagerCrossbowLoadMiddle, "item/crossbow", numberedNames("loading_middle", 4)},\n'
    '        {MobSound::PillagerCrossbowLoadEnd, "item/crossbow", {"loading_end.ogg"}},\n'
    '        {MobSound::PillagerCrossbowShoot, "item/crossbow", numberedNames("shoot", 3)},\n'
    "    };\n    for (const Source& source : sources) {\n",
    "mob sound sources",
)

# ------------------------------------------------------------------ Pillager.cpp
p = texts[pillager_cpp_path]
p = replace_once(
    p,
    "        case State::Charging:\n"
    "            ++chargeTicks;\n"
    "            if (chargeTicks >= ChargeTicks) {\n"
    "                state = State::Charged;\n"
    "                attackDelay = 20 + AiMath::randomInt(20);\n"
    "            }\n"
    "            break;\n",
    "        case State::Charging:\n"
    "            ++chargeTicks;\n"
    "            // PILLAGER_CROSSBOW: like Minecraft, the start click at 20% and the middle at 50%.\n"
    "            if (chargeTicks == ChargeTicks / 5)\n"
    "                mob.pendingSounds.push_back(MobSound::PillagerCrossbowLoadStart);\n"
    "            if (chargeTicks == (ChargeTicks + 1) / 2)\n"
    "                mob.pendingSounds.push_back(MobSound::PillagerCrossbowLoadMiddle);\n"
    "            if (chargeTicks >= ChargeTicks) {\n"
    "                state = State::Charged;\n"
    "                attackDelay = 20 + AiMath::randomInt(20);\n"
    "                mob.pendingSounds.push_back(MobSound::PillagerCrossbowLoadEnd);\n"
    "            }\n"
    "            break;\n",
    "charging state",
)
p = replace_once(
    p,
    "    pendingSounds.push_back(MobSound::BowShoot); // the crossbow sound comes with the crossbow\n",
    "    pendingSounds.push_back(MobSound::PillagerCrossbowShoot); // PILLAGER_CROSSBOW\n",
    "shoot sound",
)
texts[pillager_cpp_path] = p

for path, new_text in texts.items():
    backup = path.with_name(path.name + ".before_crossbow_sound")
    if not backup.exists():
        shutil.copy2(path, backup)
    path.write_text(new_text, encoding="utf-8")

print("تم: أضفت أصوات الكروسبو للمغير.")
print("  تأكد أن الملفات في assets/audio/item/crossbow/ ثم ابنِ المشروع.")
