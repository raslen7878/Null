#!/usr/bin/env python3
"""apply_crossbow_item.py - عنصر الكروسبو في اللعبة + إسقاطه من المغير بنسبة عشوائية.

يضيف عنصرًا جديدًا CraftItem::Crossbow (يُلتقط، يظهر في الحقيبة، يُحمل في اليد، يسقط
على الأرض) بالطريقة نفسها التي عُرّف بها Trident:
  * Inventory.hpp:   CraftItem::Crossbow = 233 (Count يصبح 234) وحد التكديس 1.
  * Inventory.cpp:   الاسم "Crossbow".
  * TextureAtlas.hpp: UiTextureTile::Crossbow = 313 (خانة حرة).
  * TextureAtlas.cpp: الأيقونة تُحمَّل وقت التشغيل من assets/textures/items/crossbow_standby.png
                       (لا حاجة لإعادة توليد الأطلس).
  * DroppedItems.cpp / InventoryUI.cpp: ربط العنصر بالأيقونة.
  * Pillager.cpp:    عند موت المغير يُسقط الكروسبو بنسبة --chance (الافتراضي 0.085 = 8.5%)
                      إضافة إلى سهامه.
الكروسبو هنا عنصر فقط (يُحمل ويُرى)؛ إطلاقه من يد اللاعب مرحلة لاحقة.

الاستخدام (من مجلد المشروع):
    python3 apply_crossbow_item.py [مجلد المشروع] [--chance=0.085]
يمكن تشغيله مجددًا بـ --chance مختلف لتغيير النسبة فقط. يحفظ نسخة احتياطية
.before_crossbow_item لكل ملف يعدّله.
"""
import re
import shutil
import sys
from pathlib import Path

positional = [a for a in sys.argv[1:] if not a.startswith("--")]
options = {a.split("=", 1)[0]: a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--") and "=" in a}
root = Path(positional[0]) if positional else Path(".")
try:
    chance = float(options.get("--chance", "0.085"))
except ValueError:
    sys.exit("--chance يجب أن يكون رقمًا بين 0 و 1، مثل 0.085")
if not 0.0 <= chance <= 1.0:
    sys.exit("--chance يجب أن يكون بين 0 و 1")
chance_text = f"{chance:.4f}".rstrip("0").rstrip(".")
if "." not in chance_text:
    chance_text += ".0"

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


names = ["Inventory.hpp", "Inventory.cpp", "TextureAtlas.hpp", "TextureAtlas.cpp",
         "DroppedItems.cpp", "InventoryUI.cpp", "Pillager.cpp"]
paths = {name: find_file(name) for name in names}
texts = {name: paths[name].read_text(encoding="utf-8") for name in names}

drop_marker = "PILLAGER_CROSSBOW_DROP"
if "Crossbow" in texts["Inventory.hpp"]:
    # العنصر مضاف: نغيّر نسبة الإسقاط فقط
    pillager = texts["Pillager.cpp"]
    pattern = re.compile(r"(<\s*)([0-9.]+)(f\) // PILLAGER_CROSSBOW_DROP_CHANCE)")
    if not pattern.search(pillager):
        sys.exit("العنصر مضاف لكن لم أجد سطر نسبة الإسقاط لتعديله.")
    pillager = pattern.sub(lambda m: m.group(1) + chance_text + m.group(3), pillager, count=1)
    backup = paths["Pillager.cpp"].with_name("Pillager.cpp.before_crossbow_item")
    if not backup.exists():
        shutil.copy2(paths["Pillager.cpp"], backup)
    paths["Pillager.cpp"].write_text(pillager, encoding="utf-8")
    print(f"تم: نسبة إسقاط الكروسبو الآن {chance_text} ({chance * 100:.1f}%). أعد البناء.")
    sys.exit(0)

# ------------------------------------------------------------------ Inventory.hpp
t = texts["Inventory.hpp"]
t = replace_once(
    t,
    "    Count = 233\n",
    "    Crossbow = 233,  // PILLAGER_CROSSBOW\n    Count = 234\n",
    "CraftItem Count",
)
t = replace_once(
    t,
    "item == CraftItem::FilledMap || item == CraftItem::EnchantedBook\n",
    "item == CraftItem::FilledMap || item == CraftItem::EnchantedBook ||\n"
    "                   item == CraftItem::Crossbow // PILLAGER_CROSSBOW: one per slot\n",
    "stack limit",
)
texts["Inventory.hpp"] = t

# ------------------------------------------------------------------ Inventory.cpp
texts["Inventory.cpp"] = replace_once(
    texts["Inventory.cpp"],
    '    case CraftItem::Trident: return "Trident";   // REDSTONE_TRIDENT_ITEM\n',
    '    case CraftItem::Trident: return "Trident";   // REDSTONE_TRIDENT_ITEM\n'
    '    case CraftItem::Crossbow: return "Crossbow"; // PILLAGER_CROSSBOW\n',
    "item name",
)

# ------------------------------------------------------------------ TextureAtlas.hpp
texts["TextureAtlas.hpp"] = replace_once(
    texts["TextureAtlas.hpp"],
    "    Trident = 341   // REDSTONE_TRIDENT_ITEM\n};",
    "    Trident = 341,  // REDSTONE_TRIDENT_ITEM\n"
    "    Crossbow = 313  // PILLAGER_CROSSBOW: icon loaded at runtime (items/crossbow_standby.png)\n};",
    "UiTextureTile Trident",
)

# ------------------------------------------------------------------ TextureAtlas.cpp
texts["TextureAtlas.cpp"] = replace_once(
    texts["TextureAtlas.cpp"],
    '            {static_cast<int>(UiTextureTile::Beetroot), "beetroot.png"},\n',
    '            {static_cast<int>(UiTextureTile::Beetroot), "beetroot.png"},\n'
    '            {static_cast<int>(UiTextureTile::Crossbow), "crossbow_standby.png"}, // PILLAGER_CROSSBOW\n',
    "runtime item icons",
)

# ------------------------------------------------------------------ DroppedItems.cpp
texts["DroppedItems.cpp"] = replace_once(
    texts["DroppedItems.cpp"],
    "    case CraftItem::Trident: return static_cast<int>(UiTextureTile::Trident);   // REDSTONE_TRIDENT_ITEM\n",
    "    case CraftItem::Trident: return static_cast<int>(UiTextureTile::Trident);   // REDSTONE_TRIDENT_ITEM\n"
    "    case CraftItem::Crossbow: return static_cast<int>(UiTextureTile::Crossbow); // PILLAGER_CROSSBOW\n",
    "dropped item tile",
)

# ------------------------------------------------------------------ InventoryUI.cpp
ui = texts["InventoryUI.cpp"]
ui = replace_once(
    ui,
    "item == CraftItem::Trident /* REDSTONE_TRIDENT_ITEM */ // REDSTONE_SPLASH_POTIONS\n",
    "item == CraftItem::Trident /* REDSTONE_TRIDENT_ITEM */ ||\n"
    "               item == CraftItem::Crossbow /* PILLAGER_CROSSBOW */ // REDSTONE_SPLASH_POTIONS\n",
    "UI icon condition",
)
ui = replace_once(
    ui,
    "            : item == CraftItem::Trident ? UiTextureTile::Trident   // REDSTONE_TRIDENT_ITEM\n",
    "            : item == CraftItem::Trident ? UiTextureTile::Trident   // REDSTONE_TRIDENT_ITEM\n"
    "            : item == CraftItem::Crossbow ? UiTextureTile::Crossbow // PILLAGER_CROSSBOW\n",
    "UI icon tile",
)
texts["InventoryUI.cpp"] = ui

# ------------------------------------------------------------------ Pillager.cpp: الإسقاط
pillager = texts["Pillager.cpp"]
CROSSBOW_DROP = (
    "        // PILLAGER_CROSSBOW_DROP: Minecraft's drop chance for a mob's held weapon is 8.5%.\n"
    "        if (std::uniform_real_distribution<float>(0.0f, 1.0f)(lootRandom) <\n"
    f"            {chance_text}f) // PILLAGER_CROSSBOW_DROP_CHANCE\n"
    "            pendingDrops.push_back({Block::Air, 1, ToolType::None, 0, CraftItem::Crossbow});\n"
)
arrows_line = (
    "        if (arrows > 0)\n"
    "            pendingDrops.push_back({Block::Air, arrows, ToolType::None, 0, CraftItem::Arrow});\n"
)
if "PILLAGER_DROPS" in pillager:
    pillager = replace_once(pillager, arrows_line, arrows_line + CROSSBOW_DROP, "arrow drop lines")
else:
    old = (
        "void Pillager::onHurt(bool died) {\n"
        "    pendingSounds.push_back(died ? MobSound::PillagerDeath : MobSound::PillagerHurt);\n"
        "}\n"
    )
    new = (
        "void Pillager::onHurt(bool died) {\n"
        "    pendingSounds.push_back(died ? MobSound::PillagerDeath : MobSound::PillagerHurt);\n"
        "    if (died) {\n"
        "        static std::mt19937 lootRandom{std::random_device{}()};\n"
        + CROSSBOW_DROP +
        "    }\n"
        "}\n"
    )
    pillager = replace_once(pillager, old, new, "Pillager::onHurt")
texts["Pillager.cpp"] = pillager

# ------------------------------------------------------------------ الكتابة
for name in names:
    path = paths[name]
    backup = path.with_name(path.name + ".before_crossbow_item")
    if not backup.exists():
        shutil.copy2(path, backup)
    path.write_text(texts[name], encoding="utf-8")

print("تم: أضفت عنصر الكروسبو وإسقاطه من المغير.")
print(f"  نسبة السقوط: {chance_text} ({chance * 100:.1f}%)  - غيّرها بـ --chance=0.2 مثلًا")
print("  تأكد أن assets/textures/items/crossbow_standby.png موجود، ثم ابنِ المشروع.")
