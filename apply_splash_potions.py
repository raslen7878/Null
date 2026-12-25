#!/usr/bin/env python3
"""REDSTONE_SPLASH_POTIONS - جرعات الـ Splash.

* 11 عنصر جديد (Splash لكل جرعة موجودة) + دوال مساعدة في Inventory.hpp
* التحضير: بارود في خانة المكوّن + جرعة في حامل التخمير -> جرعة splash
* الرمي: زر أيمن بجرعة splash في اليد (تثقل أسرع من كرة الثلج)
* الارتطام: نصف قطر 4 بلوكات، الشدة = 1 - المسافة/4، المدة x0.75 (مثل ماينكرافت)
  - اللاعب: كل التأثيرات؛ الضرر/الشفاء فوري
  - المخلوقات: الضرر يصيبها، والشفاء يؤذي الأحياء الأموات (زومبي/هيكل/فانتوم)
* الأيقونات: تستعمل نفس أيقونة الجرعة الشاربة (يمكنك لاحقاً إضافة أيقونات خاصة)

التشغيل من جذر المشروع:  python3 apply_splash_potions.py [--dry-run]
"""
import re, sys, shutil
from pathlib import Path

MARK = "REDSTONE_SPLASH_POTIONS"
DRY = "--dry-run" in sys.argv
ROOT = Path.cwd()
SRC = ROOT / "src"

# (جرعة، اسم splash)
POTIONS = [
    ("SpeedPotion", "SplashSpeedPotion"),
    ("FireResistancePotion", "SplashFireResistancePotion"),
    ("NightVisionPotion", "SplashNightVisionPotion"),
    ("RegenerationPotion", "SplashRegenerationPotion"),
    ("WaterBreathingPotion", "SplashWaterBreathingPotion"),
    ("JumpBoostPotion", "SplashJumpBoostPotion"),
    ("SlownessPotion", "SplashSlownessPotion"),
    ("InvisibilityPotion", "SplashInvisibilityPotion"),
    ("WeaknessPotion", "SplashWeaknessPotion"),
    ("HarmingPotion", "SplashHarmingPotion"),
    ("HealingPotion", "SplashHealingPotion"),
]
FALLBACK_NAMES = {
    "SpeedPotion": "Swiftness", "FireResistancePotion": "Fire Resistance",
    "NightVisionPotion": "Night Vision", "RegenerationPotion": "Regeneration",
    "WaterBreathingPotion": "Water Breathing", "JumpBoostPotion": "Leaping",
    "SlownessPotion": "Slowness", "InvisibilityPotion": "Invisibility",
    "WeaknessPotion": "Weakness", "HarmingPotion": "Harming", "HealingPotion": "Healing",
}


def stop(msg):
    print(f"{MARK}: nothing changed. {msg}")
    sys.exit(1)


def find_file(name):
    hits = [p for p in SRC.rglob(name) if p.is_file() and ".before_" not in p.name]
    if len(hits) != 1:
        stop(f"file {name} found {len(hits)} times under src/ (expected 1). Run from the project root.")
    return hits[0]


files = {n: find_file(n) for n in
         ["main.cpp", "Inventory.hpp", "Inventory.cpp", "DroppedItems.cpp",
          "HandRenderer.hpp", "InventoryUI.cpp"]}
texts = {n: p.read_text(encoding="utf-8") for n, p in files.items()}

if MARK in texts["main.cpp"] and MARK in texts["Inventory.hpp"]:
    print(f"{MARK}: already applied.")
    sys.exit(0)

new = dict(texts)


def sub_once(name, pattern, repl, what, flags=0, count_ok=(1,)):
    t = new[name]
    ms = list(re.finditer(pattern, t, flags))
    if len(ms) not in count_ok:
        stop(f"anchor '{what}' found {len(ms)} times in {files[name]} (expected {count_ok}).")
    m = ms[0]
    new[name] = t[:m.start()] + (repl(m) if callable(repl) else repl) + t[m.end():]


# ---------------------------------------------------------------- Inventory.hpp
def enum_repl(m):
    indent, n = m.group(1), int(m.group(2))
    out = ""
    for i, (_, sp) in enumerate(POTIONS):
        out += f"{indent}{sp} = {n + i},   // {MARK}\n"
    out += f"{indent}Count = {n + len(POTIONS)}\n"
    return out

sub_once("Inventory.hpp", r"^([ \t]*)Count = (\d+)[ \t]*(?://[^\n]*)?\n", enum_repl,
         "CraftItem Count = N", re.M)

helpers = f"""
// {MARK}: a splash potion is a drinkable potion + gunpowder (brewing stand).
inline CraftItem splashFromPotion(CraftItem potion) {{
    switch (potion) {{
""" + "".join(f"    case CraftItem::{b}: return CraftItem::{s};\n" for b, s in POTIONS) + """    default: return CraftItem::None;
    }
}
inline CraftItem potionFromSplash(CraftItem splash) {
    switch (splash) {
""" + "".join(f"    case CraftItem::{s}: return CraftItem::{b};\n" for b, s in POTIONS) + """    default: return CraftItem::None;
    }
}
inline bool isSplashPotion(CraftItem item) {
    return potionFromSplash(item) != CraftItem::None;
}
"""
sub_once("Inventory.hpp", r"inline bool isBrewingBottle\(CraftItem item\) \{.*?\n\}\n",
         lambda m: m.group(0) + helpers, "isBrewingBottle()", re.S)

# ---------------------------------------------------------------- Inventory.cpp (names)
names = dict(FALLBACK_NAMES)
for b, _ in POTIONS:
    mm = re.search(rf'case CraftItem::{b}:\s*return "Potion of ([^"]+)";', texts["Inventory.cpp"])
    if mm:
        names[b] = mm.group(1)
name_cases = "".join(
    f'    case CraftItem::{s}: return "Splash Potion of {names[b]}";   // {MARK}\n'
    for b, s in POTIONS)
sub_once("Inventory.cpp",
         r'case CraftItem::InvisibilityPotion:\s*return "Potion of Invisibility";[^\n]*\n',
         lambda m: m.group(0) + name_cases, "name of InvisibilityPotion")

# ---------------------------------------------------------------- icon switches
def add_case_labels(name, pattern_tpl, need):
    t = new[name]
    done = 0
    for b, s in POTIONS:
        pat = pattern_tpl.format(b=b)
        t, k = re.subn(pat, lambda m: f"case CraftItem::{s}:   // {MARK}\n    {m.group(1)}{m.group(2)}", t)
        done += 1 if k else 0
    if done < need:
        stop(f"icon switch in {files[name]}: only {done}/{len(POTIONS)} potions found (need {need}).")
    new[name] = t

add_case_labels("DroppedItems.cpp",
                r"(case CraftItem::{b}:)(\s*return static_cast<int>\(UiTextureTile::)", 8)
add_case_labels("HandRenderer.hpp",
                r"(case CraftItem::{b}:)(\s*return static_cast<int>\(UiTextureTile::)", 8)

# DroppedItems: 3D icon overrides + gravity
t = new["DroppedItems.cpp"]
start = t.find("const IconModel overrides[] = {")
if start < 0:
    stop("anchor 'IconModel overrides[]' not found in DroppedItems.cpp")
end = t.find("\n        };", start)
if end < 0:
    stop("end of IconModel overrides[] not found in DroppedItems.cpp")
block = t[start:end]
extra = ""
for b, s in POTIONS:
    mm = re.search(r"\{CraftItem::%s,\s*(\{[^{}]*\})\}" % b, block)
    if mm:
        extra += f"\n            {{CraftItem::{s}, {mm.group(1)}}},   // {MARK}"
t = t[:end] + extra + t[end:]
new["DroppedItems.cpp"] = t

sub_once("DroppedItems.cpp", r"item\.velocity\.y -= 12\.0f \* dt;",
         f"item.velocity.y -= (isSplashPotion(item.craftItem) ? 20.0f : 12.0f) * dt; // {MARK}",
         "projectile gravity")

# ---------------------------------------------------------------- InventoryUI.cpp
t = new["InventoryUI.cpp"]
cond_done = False
for base in ("HarmingPotion", "SlownessPotion", "FireResistancePotion"):
    ms = list(re.finditer(r"([ \t]*)\|\|\s*item == CraftItem::%s\b" % base, t))
    if len(ms) == 1:
        m = ms[0]
        t = t[:m.start()] + f"{m.group(1)}|| isSplashPotion(item)   // {MARK}\n" + t[m.start():]
        cond_done = True
        break
if not cond_done:
    stop("anchor 'item == CraftItem::HarmingPotion' (icon condition) not found exactly once in InventoryUI.cpp")
ter = 0
missing = []
for b, s in POTIONS:
    m = re.search(r"^([ \t]*):[ \t]*item\s*==\s*CraftItem::%s\s*\?\s*UiTextureTile::(\w+)" % b, t, re.M)
    if m:
        t = t[:m.start()] + f"{m.group(1)}: item == CraftItem::{s} ? UiTextureTile::{m.group(2)}   // {MARK}\n" + t[m.start():]
        ter += 1
    else:
        missing.append(b)
if ter < 1:
    stop("icon ternary in InventoryUI.cpp: no potion found.")
if missing:
    print("WARNING: InventoryUI.cpp has no icon line for " + ", ".join(missing) +
          " -> their splash version shows a placeholder icon in the inventory.")
new["InventoryUI.cpp"] = t

# ---------------------------------------------------------------- main.cpp
# 1) gunpowder accepted as a brewing reagent
sub_once("main.cpp", r"item\.craftItem == CraftItem::FermentedSpiderEye\);[^\n]*",
         f"item.craftItem == CraftItem::FermentedSpiderEye\n                || item.craftItem == CraftItem::Gunpowder); // {MARK}: splash",
         "brewingSlotAccepts FermentedSpiderEye")
# 2) the recipe
sub_once("main.cpp", r"const bool corrupts = reagent == CraftItem::FermentedSpiderEye;",
         f"const bool corrupts = reagent == CraftItem::FermentedSpiderEye;\n"
         f"        const bool splashing = reagent == CraftItem::Gunpowder; // {MARK}",
         "const bool corrupts")
sub_once("main.cpp", r"(const auto brewed = \[&\]\(CraftItem bottleItem\) -> CraftItem \{\s*\n)",
         lambda m: m.group(1) + f"            if (splashing) // {MARK}\n                return splashFromPotion(bottleItem);\n",
         "brewed lambda")
sub_once("main.cpp", r"if \(!corrupts && \(inputPotion == CraftItem::None",
         "if (!corrupts && !splashing && (inputPotion == CraftItem::None",
         "recipe guard")

# 3) throwing
sub_once("main.cpp",
         r"\(thrownItem == CraftItem::Snowball \|\| thrownItem == CraftItem::EnderPearl\)",
         "(thrownItem == CraftItem::Snowball || thrownItem == CraftItem::EnderPearl ||\n"
         f"                 isSplashPotion(thrownItem))   /* {MARK} */",
         "throw condition")
sub_once("main.cpp",
         r"Vec3\{f\.x \* 22\.0f, f\.y \* 22\.0f \+ 1\.0f, f\.z \* 22\.0f\}",
         "isSplashPotion(thrownItem)\n"
         "                                                 ? Vec3{f.x * 14.0f, f.y * 14.0f + 3.5f, f.z * 14.0f}\n"
         "                                                 : Vec3{f.x * 22.0f, f.y * 22.0f + 1.0f, f.z * 22.0f}",
         "throw velocity")

# 4) impact
IMPACT = r'''            if (isSplashPotion(impact.item)) { // REDSTONE_SPLASH_POTIONS
                const CraftItem splashBase = potionFromSplash(impact.item);
                const Vec3 splashCenter = impact.position;
                EffectType splashEffect = EffectType::Speed;
                float splashSeconds = 0.0f; // duration of the full (drunk) effect
                bool splashTimed = true;
                float splashRed = 0.5f, splashGreen = 0.5f, splashBlue = 1.0f;
                switch (splashBase) {
                case CraftItem::SpeedPotion:
                    splashEffect = EffectType::Speed; splashSeconds = 180.0f;
                    splashRed = 0.20f; splashGreen = 0.92f; splashBlue = 1.00f; break;
                case CraftItem::FireResistancePotion:
                    splashEffect = EffectType::FireResistance; splashSeconds = 180.0f;
                    splashRed = 0.89f; splashGreen = 0.60f; splashBlue = 0.23f; break;
                case CraftItem::NightVisionPotion:
                    splashEffect = EffectType::NightVision; splashSeconds = 180.0f;
                    splashRed = 0.12f; splashGreen = 0.12f; splashBlue = 0.63f; break;
                case CraftItem::RegenerationPotion:
                    splashEffect = EffectType::Regeneration; splashSeconds = 45.0f;
                    splashRed = 0.80f; splashGreen = 0.36f; splashBlue = 0.67f; break;
                case CraftItem::WaterBreathingPotion:
                    splashEffect = EffectType::WaterBreathing; splashSeconds = 180.0f;
                    splashRed = 0.60f; splashGreen = 0.85f; splashBlue = 0.75f; break;
                case CraftItem::JumpBoostPotion:
                    splashEffect = EffectType::JumpBoost; splashSeconds = 180.0f;
                    splashRed = 0.99f; splashGreen = 1.00f; splashBlue = 0.52f; break;
                case CraftItem::SlownessPotion:
                    splashEffect = EffectType::Slowness; splashSeconds = 90.0f;
                    splashRed = 0.35f; splashGreen = 0.42f; splashBlue = 0.51f; break;
                case CraftItem::InvisibilityPotion:
                    splashEffect = EffectType::Invisibility; splashSeconds = 180.0f;
                    splashRed = 0.50f; splashGreen = 0.51f; splashBlue = 0.57f; break;
                case CraftItem::WeaknessPotion:
                    splashEffect = EffectType::Weakness; splashSeconds = 90.0f;
                    splashRed = 0.28f; splashGreen = 0.30f; splashBlue = 0.28f; break;
                case CraftItem::HarmingPotion:
                    splashTimed = false;
                    splashRed = 0.66f; splashGreen = 0.40f; splashBlue = 0.42f; break;
                default: // Healing
                    splashTimed = false;
                    splashRed = 0.97f; splashGreen = 0.14f; splashBlue = 0.14f; break;
                }
                // Vanilla: strength = 1 - distance / 4 (distance to the body box), only
                // within 4 blocks sideways and 2 blocks up/down.
                const auto splashStrength = [&](Vec3 feet, float boxWidth, float boxHeight) {
                    const float half = boxWidth * 0.5f;
                    const float dx = std::max(std::abs(splashCenter.x - feet.x) - half, 0.0f);
                    const float dz = std::max(std::abs(splashCenter.z - feet.z) - half, 0.0f);
                    float dy = 0.0f;
                    if (splashCenter.y < feet.y)
                        dy = feet.y - splashCenter.y;
                    else if (splashCenter.y > feet.y + boxHeight)
                        dy = splashCenter.y - (feet.y + boxHeight);
                    if (dy > 2.0f)
                        return 0.0f;
                    const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);
                    return distance >= 4.0f ? 0.0f : 1.0f - distance / 4.0f;
                };
                {
                    const float strength = splashStrength(player.position(), 0.6f, 1.8f);
                    if (strength > 0.0f) {
                        if (splashTimed) {
                            const float seconds = splashSeconds * 0.75f * strength;
                            if (seconds >= 1.0f)
                                statusEffects.add(splashEffect, seconds);
                        } else if (splashBase == CraftItem::HarmingPotion) {
                            if (survival.damage(6.0f * strength, 0))
                                soundManager.playGlobalSound(MobSound::PlayerHurt);
                        } else {
                            (void)survival.heal(8.0f * strength);
                        }
                    }
                }
                if (!splashTimed) {
                    for (const auto& entity : entityManager.entities()) {
                        if (entity->dead || entity->dying)
                            continue;
                        const MobType kind = entity->mobType();
                        if (kind == MobType::Arrow || kind == MobType::LlamaSpit ||
                            kind == MobType::Minecart || kind == MobType::Frogspawn) {
                            continue;
                        }
                        const bool undead = kind == MobType::Zombie || kind == MobType::Skeleton ||
                                            kind == MobType::Phantom;
                        // Instant damage hurts the living, instant health hurts the undead.
                        if (undead == (splashBase == CraftItem::HarmingPotion))
                            continue;
                        const float strength =
                            splashStrength(entity->position, entity->width, entity->height);
                        if (strength <= 0.0f)
                            continue;
                        const float awayX = entity->position.x - splashCenter.x;
                        const float awayZ = entity->position.z - splashCenter.z;
                        const float awayLength = std::sqrt(awayX * awayX + awayZ * awayZ);
                        const float pushX = awayLength > 0.001f ? awayX / awayLength : 0.0f;
                        const float pushZ = awayLength > 0.001f ? awayZ / awayLength : 0.0f;
                        entity->hurt(6.0f * strength, Vec3{pushX * 2.0f, 2.0f, pushZ * 2.0f}, true);
                    }
                }
                for (int i = 0; i < 40; ++i) {
                    const float angle = ambientParticles.random01() * 6.28318530718f;
                    const float outward = 0.8f + ambientParticles.random01() * 1.6f;
                    ambientParticles.spawn(
                        AmbientParticleKind::Spell, splashCenter + Vec3{0.0f, 0.1f, 0.0f},
                        Vec3{std::cos(angle) * outward, 1.0f + ambientParticles.random01() * 2.0f,
                             std::sin(angle) * outward},
                        splashRed, splashGreen, splashBlue,
                        0.20f + ambientParticles.random01() * 0.10f,
                        0.6f + ambientParticles.random01() * 0.5f);
                }
                soundManager.playBreak(Block::Glass);
                continue;
            }
'''
sub_once("main.cpp", r"[ \t]*if \(impact\.item == CraftItem::EnderPearl\) \{[^\n]*\n",
         lambda m: IMPACT + m.group(0), "impact: EnderPearl branch")

# ---------------------------------------------------------------- write
for n in files:
    if new[n] != texts[n]:
        print(("[dry-run] would change " if DRY else "changed ") + str(files[n]))
if DRY:
    sys.exit(0)
for n, p in files.items():
    if new[n] != texts[n]:
        backup = p.with_name(p.name + ".before_splash")
        if not backup.exists():
            shutil.copy2(p, backup)
        p.write_text(new[n], encoding="utf-8")
print(f"{MARK}: done. شغّل cbuild.")
