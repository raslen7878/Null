#!/usr/bin/env python3
"""REDSTONE_TRIDENT_RIPTIDE: Riptide (I-III) on the trident, and stable save files.
 * Riptide: hold right mouse >= 0.5 s with a Riptide trident in water or in the rain, release:
   the trident is NOT thrown, you are launched where you look (14 / 20 / 26 blocks/s) and mobs
   you touch during the next 0.9 s take 8 damage.  Loyalty and Riptide exclude each other.
 * Save files: inventory, chests and dropped items now always hold 16 enchantment bytes
   (Enchantments.hpp: SavedEnchantmentSlots), so adding an enchantment never breaks a world again.
   Old files (7 / 11 / 13 bytes per item) are still read; the size of the file tells which.
 * the inventory / chest validators accept enchanted tridents and bows.
Needs apply_trident_enchants.py applied first.  Run from the project root.  --dry-run supported.
All-or-nothing: if one anchor is missing nothing is written."""
import pathlib, re, sys

MARK = "REDSTONE_TRIDENT_RIPTIDE"
DRY = "--dry-run" in sys.argv
NAMES = ["Enchantments.hpp", "EnchantingTable.hpp", "EnchantingTable.cpp", "Anvil.cpp", "InventoryUI.cpp",
         "InventorySave.cpp", "Chest.cpp", "DroppedItems.cpp", "main.cpp"]

def find(name):
    found = [p for p in pathlib.Path("src").rglob(name) if p.is_file()]
    if len(found) != 1:
        print(f"{MARK}: nothing changed. {name} found {len(found)} times under src/ (expected 1)."); sys.exit(1)
    return found[0]

paths = {n: find(n) for n in NAMES}
old = {n: p.read_text(encoding="utf-8") for n, p in paths.items()}
if "REDSTONE_TRIDENT_ENCHANTS" not in old["Enchantments.hpp"]:
    print(f"{MARK}: nothing changed. apply_trident_enchants.py must be applied first."); sys.exit(1)
have = [MARK in old[n] for n in NAMES]
if all(have):
    print(f"{MARK}: already applied, nothing to do."); sys.exit(0)
if any(have):
    print(f"{MARK}: nothing changed. applied in only some files ({[n for n, h in zip(NAMES, have) if h]}); "
          "restore the .before_tridentriptide backups first."); sys.exit(1)
new = dict(old)

def sub(name, pattern, repl, what, flags=re.M, count=1):
    found = list(re.finditer(pattern, new[name], flags))
    if len(found) != count:
        print(f"{MARK}: nothing changed. anchor '{what}' found {len(found)} times in {name} (expected {count})."); sys.exit(1)
    m = found[0]
    new[name] = new[name][:m.start()] + (repl(m) if callable(repl) else repl) + new[name][m.end():]

C = f"/* {MARK} */"
CANENCH = (r"(\(item\.isCraftItem\(\) && item\.craftItem == CraftItem::FlintAndSteel\) \|\|)")
CANENCH_NEW = lambda m: m.group(1) + (f"\n                            (item.isCraftItem() && (item.craftItem == CraftItem::Trident ||"
                                      f" item.craftItem == CraftItem::Bow)) || {C}")

# ------------------------------------------------------------------ Enchantments.hpp
E = "Enchantments.hpp"
sub(E, r"(\bImpaling,[^\n]*\n)([ \t]*)(Count\b)", lambda m: m.group(1) + f"{m.group(2)}Riptide,   // {MARK}\n{m.group(2)}{m.group(3)}", "enum")
def levels(m):
    nums = [n.strip() for n in m.group(2).split(",") if n.strip()]
    if len(nums) != 13:
        print(f"{MARK}: nothing changed. EnchantmentMaximumLevels has {len(nums)} values (expected 13)."); sys.exit(1)
    return m.group(1) + m.group(2).rstrip() + ", 3" + m.group(3)
sub(E, r"(EnchantmentMaximumLevels\{\{)([^}]*)(\}\};)", levels, "levels")
sub(E, r"^(inline constexpr std::size_t EnchantmentCount = [^\n]*\n)",
    lambda m: m.group(1) + (f"// {MARK}: save files always hold this many enchantment bytes per item, so adding an\n"
                            "// enchantment never changes a file layout again (unused bytes are 0).\n"
                            "inline constexpr std::size_t SavedEnchantmentSlots = 16;\n"
                            "static_assert(EnchantmentCount <= SavedEnchantmentSlots, \"raise SavedEnchantmentSlots\");\n"), "EnchantmentCount")

# ------------------------------------------------------------------ EnchantingTable
sub("EnchantingTable.hpp", r"\bLoyalty, Impaling(?!,)", f"Loyalty, Impaling, Riptide {C}", "choice enum")
T = "EnchantingTable.cpp"
sub(T, r"(\{EnchantingChoice::Impaling,[^}]*\})(\s*\n\};)",
    lambda m: m.group(1) + f",\n    // {MARK}: weight 2, cost 17 + 7 per level (to 50)\n    {{EnchantingChoice::Riptide, 3, 2, 17, 7, 50, 0}}" + m.group(2), "definitions")
sub(T, r"(case EnchantingChoice::Impaling:\s*\n\s*)(return isTrident\(item\);)",
    lambda m: m.group(1) + f"case EnchantingChoice::Riptide:   // {MARK}\n    " + m.group(1).split("\n")[-1] + m.group(2), "supports")
sub(T, r"(case EnchantingChoice::Impaling:\s*\n\s*return item\.extraEnchantments\[enchantmentIndex\(EnchantmentId::Impaling\)\];)",
    lambda m: m.group(1) + f"\n    case EnchantingChoice::Riptide:   // {MARK}\n        return item.extraEnchantments[enchantmentIndex(EnchantmentId::Riptide)];", "currentLevel")
sub(T, r"(item\.extraEnchantments\[enchantmentIndex\(EnchantmentId::Impaling\)\] = level;\s*\n\s*break;)",
    lambda m: m.group(1) + f"\n    case EnchantingChoice::Riptide:   // {MARK}\n        item.extraEnchantments[enchantmentIndex(EnchantmentId::Riptide)] = level;\n        break;", "setLevel")
sub(T, r"([ \t]*)return !fortuneAndSilk;",
    lambda m: (f"{m.group(1)}const bool loyaltyAndRiptide =   // {MARK}\n"
               f"{m.group(1)}    (first == EnchantingChoice::Loyalty && second == EnchantingChoice::Riptide) ||\n"
               f"{m.group(1)}    (first == EnchantingChoice::Riptide && second == EnchantingChoice::Loyalty);\n"
               f"{m.group(1)}return !fortuneAndSilk && !loyaltyAndRiptide;"), "compatible")
sub(T, r"(EnchantingChoice::Impaling,)(\s*/\* REDSTONE_TRIDENT_ENCHANTS \*/)",
    lambda m: m.group(1) + " EnchantingChoice::Riptide," + m.group(2), "anvil order")

# ------------------------------------------------------------------ Anvil.cpp
A = "Anvil.cpp"
sub(A, r"(Multiplier\{\{)((?:\s*\d+\s*,){12}\s*\d+)((?:\s*,\s*\d+){3})\}\}",
    lambda m: f"{m.group(1)}{m.group(2)}, 4{m.group(3)}}}}}" + f" /* {MARK}: Riptide 4 */", "multipliers")
sub(A, r"\|\| pair\(static_cast<int>\(EnchantmentId::Infinity\), AnvilMending\);",
    f"|| pair(static_cast<int>(EnchantmentId::Infinity), AnvilMending)\n        || pair(static_cast<int>(EnchantmentId::Loyalty), static_cast<int>(EnchantmentId::Riptide)); {C}", "conflicts")

# ------------------------------------------------------------------ InventoryUI.cpp
U = "InventoryUI.cpp"
sub(U, r'"Loyalty", "Impaling"\};', f'"Loyalty", "Impaling", "Riptide"}}; {C}', "names")
sub(U, r'(case EnchantingChoice::Impaling:\s*return "Impaling";)',
    lambda m: m.group(1) + f'\n        case EnchantingChoice::Riptide:   // {MARK}\n            return "Riptide";', "offerName")

# ------------------------------------------------------------------ InventorySave.cpp
S = "InventorySave.cpp"
sub(S, r"constexpr std::uint32_t CurrentVersion = 9;",
    f"constexpr std::uint32_t PreviousEnchantVersion = 9;   // {MARK}: 7 / 11 / 13 enchantment bytes per item\nconstexpr std::uint32_t CurrentVersion = 10;   // {MARK}: SavedEnchantmentSlots bytes", "version")
sub(S, r"constexpr std::size_t CurrentItemSize = BlockIdItemSize \+ EnchantmentCount;",
    f"constexpr std::size_t CurrentItemSize = BlockIdItemSize + SavedEnchantmentSlots; {C}", "item size")
sub(S, r"^void append32\(",
    f"""// {MARK}: a version 9 file has 7, 11 or 13 enchantment bytes per item; the file size tells which.
constexpr std::size_t NoEnchantBytes = static_cast<std::size_t>(-1);
std::size_t previousEnchantBytes(std::size_t fileSize) {{
    constexpr std::size_t itemsInFile = Inventory::SlotCount + 1 + ArmorSlotCount;
    if (fileSize < HeaderSize || (fileSize - HeaderSize) % itemsInFile != 0)
        return NoEnchantBytes;
    const std::size_t perItem = (fileSize - HeaderSize) / itemsInFile;
    if (perItem < BlockIdItemSize || perItem > BlockIdItemSize + SavedEnchantmentSlots)
        return NoEnchantBytes;
    return perItem - BlockIdItemSize;
}}

void append32(""", "append32")
sub(S, r"data\.insert\(data\.end\(\), item\.extraEnchantments\.begin\(\), item\.extraEnchantments\.end\(\)\);",
    f"data.insert(data.end(), item.extraEnchantments.begin(), item.extraEnchantments.end());\n"
    f"    data.insert(data.end(), SavedEnchantmentSlots - item.extraEnchantments.size(), 0); {C}", "write")
sub(S, r"(bool readItem\(const std::vector<unsigned char>& data, std::size_t& offset, std::uint32_t version,)(\s*)ItemStack& item\) \{",
    lambda m: m.group(1) + m.group(2) + "std::size_t enchantBytes, ItemStack& item) {" + f" // {MARK}", "readItem signature")
sub(S, r"if \(version >= CurrentVersion\) \{\s*if \(offset \+ EnchantmentCount > data\.size\(\)\)\s*return false;\s*for \(std::uint8_t& level : item\.extraEnchantments\) \{\s*level = data\[offset\+\+\];\s*\}\s*\}",
    f"""if (version >= PreviousEnchantVersion) {{ // {MARK}
        if (offset + enchantBytes > data.size())
            return false;
        for (std::size_t slot = 0; slot < enchantBytes; ++slot) {{
            const std::uint8_t level = data[offset++];
            if (slot < item.extraEnchantments.size())
                item.extraEnchantments[slot] = level;
        }}
    }}""", "read levels", flags=re.S)
sub(S, CANENCH, CANENCH_NEW, "canEnchant")
sub(S, r"    case CurrentVersion:\n        return size == CurrentSize;",
    f"    case PreviousEnchantVersion:   // {MARK}\n        return previousEnchantBytes(size) != NoEnchantBytes;\n    case CurrentVersion:\n        return size == CurrentSize;", "valid size")
sub(S, r"^([ \t]*)Inventory loaded;\n",
    lambda m: (f"{m.group(1)}const std::size_t savedEnchantBytes = // {MARK}\n"
               f"{m.group(1)}    version == PreviousEnchantVersion ? previousEnchantBytes(bytes.size()) : SavedEnchantmentSlots;\n") + m.group(0), "loaded")
sub(S, r"readItem\(bytes, offset, version, ", "readItem(bytes, offset, version, savedEnchantBytes, ", "readItem calls", count=3)
# sub only replaced the first; replace the others
new[S] = new[S].replace("readItem(bytes, offset, version, item)", "readItem(bytes, offset, version, savedEnchantBytes, item)")
new[S] = new[S].replace("readItem(bytes, offset, version, loadedCarried)", "readItem(bytes, offset, version, savedEnchantBytes, loadedCarried)")

# ------------------------------------------------------------------ Chest.cpp
K = "Chest.cpp"
sub(K, r"constexpr std::uint32_t FileVersion = 6;",
    f"constexpr std::uint32_t PreviousEnchantFileVersion = 6;   // {MARK}\nconstexpr std::uint32_t FileVersion = 7;", "version")
sub(K, r"constexpr std::size_t ItemBytes = BlockIdItemBytes \+ EnchantmentCount;",
    f"constexpr std::size_t ItemBytes = BlockIdItemBytes + SavedEnchantmentSlots; {C}", "item bytes")
sub(K, r"^void append32\(",
    f"""// {MARK}: version 5 / 6 files have 7, 11 or 13 enchantment bytes per item; the size tells which.
constexpr std::size_t NoEnchantBytes = static_cast<std::size_t>(-1);
std::size_t legacyEnchantBytes(std::uint32_t version, std::size_t fileSize, std::uint32_t count) {{
    if (fileSize < HeaderSize)
        return NoEnchantBytes;
    if (count == 0)
        return fileSize == HeaderSize ? SavedEnchantmentSlots : NoEnchantBytes;
    const std::size_t rest = fileSize - HeaderSize;
    const std::size_t extra = version == PreviousEnchantFileVersion ? 2 : 0;
    if (rest % count != 0 || rest / count < EntryPrefixBytes + extra)
        return NoEnchantBytes;
    const std::size_t items = rest / count - EntryPrefixBytes - extra;
    if (items % ChestSlotCount != 0)
        return NoEnchantBytes;
    const std::size_t perItem = items / ChestSlotCount;
    if (perItem < BlockIdItemBytes || perItem > BlockIdItemBytes + SavedEnchantmentSlots)
        return NoEnchantBytes;
    return perItem - BlockIdItemBytes;
}}

void append32(""", "append32")
sub(K, r"data\.insert\(data\.end\(\), item\.extraEnchantments\.begin\(\), item\.extraEnchantments\.end\(\)\);",
    f"data.insert(data.end(), item.extraEnchantments.begin(), item.extraEnchantments.end());\n"
    f"    data.insert(data.end(), SavedEnchantmentSlots - item.extraEnchantments.size(), 0); {C}", "write")
sub(K, r"(bool readItem\(const std::vector<unsigned char>& data, std::size_t& offset, std::uint32_t version,)(\s*)ItemStack& item\) \{",
    lambda m: m.group(1) + m.group(2) + "std::size_t enchantBytes, ItemStack& item) {" + f" // {MARK}", "readItem signature")
sub(K, r"if \(version >= ItemFileVersion\) \{\s*if \(offset \+ EnchantmentCount > data\.size\(\)\)\s*return false;\s*for \(std::uint8_t& level : item\.extraEnchantments\)\s*level = data\[offset\+\+\];\s*\}",
    f"""if (version >= ItemFileVersion) {{ // {MARK}
        if (offset + enchantBytes > data.size())
            return false;
        for (std::size_t slot = 0; slot < enchantBytes; ++slot) {{
            const std::uint8_t level = data[offset++];
            if (slot < item.extraEnchantments.size())
                item.extraEnchantments[slot] = level;
        }}
    }}""", "read levels", flags=re.S)
sub(K, CANENCH, CANENCH_NEW, "canEnchant")
sub(K, r"version != ItemFileVersion && version != FileVersion\) \|\|",
    f"version != ItemFileVersion && version != PreviousEnchantFileVersion &&\n         version != FileVersion) || {C}", "versions")
sub(K, r"bytes\.size\(\) != HeaderSize \+ static_cast<std::size_t>\(count\) \*\s*\(version == LegacyFileVersion\s*\? LegacyEntryBytes\s*: version == EnchantFileVersion\s*\? EnchantEntryBytes\s*: version == PreviousFileVersion \? PreviousEntryBytes\s*: version == BlockIdFileVersion\s*\? BlockIdEntryBytes\s*: version == ItemFileVersion\s*\? EntryBytes\s*: CrafterEntryBytes\)\) \{",
    f"""(version == ItemFileVersion || version == PreviousEnchantFileVersion
             ? legacyEnchantBytes(version, bytes.size(), count) == NoEnchantBytes
             : bytes.size() != HeaderSize + static_cast<std::size_t>(count) *
                                   (version == LegacyFileVersion     ? LegacyEntryBytes
                                    : version == EnchantFileVersion  ? EnchantEntryBytes
                                    : version == PreviousFileVersion ? PreviousEntryBytes
                                    : version == BlockIdFileVersion  ? BlockIdEntryBytes
                                                                     : CrafterEntryBytes))) {{ {C}""", "size check", flags=re.S)
sub(K, r"^([ \t]*)ChestManager loaded;\n",
    lambda m: (f"{m.group(1)}const std::size_t savedEnchantBytes = // {MARK}\n"
               f"{m.group(1)}    (version == ItemFileVersion || version == PreviousEnchantFileVersion)\n"
               f"{m.group(1)}        ? legacyEnchantBytes(version, bytes.size(), count)\n"
               f"{m.group(1)}        : SavedEnchantmentSlots;\n") + m.group(0), "loaded")
sub(K, r"readItem\(bytes, offset, version, stack\)", "readItem(bytes, offset, version, savedEnchantBytes, stack)", "readItem call")
sub(K, r"if \(version >= FileVersion\) \{", f"if (version >= PreviousEnchantFileVersion) {{ // {MARK}", "crafter slots")

# ------------------------------------------------------------------ DroppedItems.cpp
D = "DroppedItems.cpp"
sub(D, r"constexpr std::uint32_t Version = 7;[^\n]*",
    f"constexpr std::uint32_t PreviousEnchantVersion = 7;   // {MARK}: 13 enchantment bytes\nconstexpr std::uint32_t Version = 8;   // {MARK}: SavedEnchantmentSlots bytes", "version")
sub(D, r"version != LegacyEnchantVersion && version != Version\)",
    f"version != LegacyEnchantVersion && version != PreviousEnchantVersion && version != Version)", "version check")
sub(D, r": 46U \+ static_cast<unsigned>\(EnchantmentCount\)\)\)",
    ": version == PreviousEnchantVersion ? 46U + 13U\n"
    f"                                                                           : 46U + static_cast<unsigned>(SavedEnchantmentSlots))) {C}", "record size")
sub(D, r"version == Version \? EnchantmentCount\s*\n(\s*): \(bytes",
    lambda m: f"version == Version ? SavedEnchantmentSlots\n{m.group(1)}: version == PreviousEnchantVersion ? 13U\n{m.group(1)}: (bytes", "read count")
sub(D, r"bytes\.insert\(bytes\.end\(\), item\.extraEnchantments\.begin\(\), item\.extraEnchantments\.end\(\)\);",
    f"bytes.insert(bytes.end(), item.extraEnchantments.begin(), item.extraEnchantments.end());\n"
    f"        bytes.insert(bytes.end(), SavedEnchantmentSlots - item.extraEnchantments.size(), 0); {C}", "write")

# ------------------------------------------------------------------ main.cpp : the Riptide launch
M = "main.cpp"
sub(M, r"(tridentChargeSeconds = std::min\(tridentChargeSeconds \+ deltaTime, 1\.0f\);\n)([ \t]*)\} else \{\n",
    lambda m: m.group(1) + f"""{m.group(2)}}} else {{
{m.group(2)}    // {MARK}: a Riptide trident is not thrown: it launches the player when it is wet
{m.group(2)}    const int riptideLevel =
{m.group(2)}        tridentUsable ? tridentHeld.extraEnchantments[enchantmentIndex(EnchantmentId::Riptide)] : 0;
{m.group(2)}    if (riptideLevel > 0 && tridentChargeSeconds >= 0.5f) {{
{m.group(2)}        const int riptideX = static_cast<int>(std::floor(camera.position.x));
{m.group(2)}        const int riptideZ = static_cast<int>(std::floor(camera.position.z));
{m.group(2)}        bool riptideWet = player.inWater();
{m.group(2)}        if (!riptideWet && worldWeatherIntensity > 0.3f) {{
{m.group(2)}            const BiomeType riptideBiome = world.biomeAtWorld(riptideX, riptideZ);
{m.group(2)}            const bool coldBiome =
{m.group(2)}                riptideBiome == BiomeType::SnowyPlains || riptideBiome == BiomeType::IceSpikes ||
{m.group(2)}                riptideBiome == BiomeType::SnowySlopes || riptideBiome == BiomeType::Grove ||
{m.group(2)}                riptideBiome == BiomeType::FrozenPeaks || riptideBiome == BiomeType::JaggedPeaks ||
{m.group(2)}                riptideBiome == BiomeType::FrozenOcean || riptideBiome == BiomeType::DeepFrozenOcean ||
{m.group(2)}                riptideBiome == BiomeType::FrozenRiver || riptideBiome == BiomeType::SnowyTaiga;
{m.group(2)}            bool openToSky = !coldBiome;
{m.group(2)}            const int riptideY = static_cast<int>(std::floor(camera.position.y));
{m.group(2)}            for (int up = 1; up < 64 && openToSky; ++up) {{
{m.group(2)}                Block above = Block::Air;
{m.group(2)}                if (world.tryGetBlockAtWorld(riptideX, riptideY + up, riptideZ, above) &&
{m.group(2)}                    above != Block::Air && !isPlantBlock(above) && !isWaterBlock(above))
{m.group(2)}                    openToSky = false;
{m.group(2)}            }}
{m.group(2)}            riptideWet = openToSky;
{m.group(2)}        }}
{m.group(2)}        if (riptideWet) {{
{m.group(2)}            const Vec3 look = camera.forward();
{m.group(2)}            const float launch = 8.0f + 6.0f * static_cast<float>(riptideLevel); // 14 / 20 / 26 blocks/s
{m.group(2)}            player.addImpulse({{look.x * launch, std::max(look.y * launch, player.isGrounded() ? 3.0f : 0.0f),
{m.group(2)}                               look.z * launch}});
{m.group(2)}            g_riptideSpinSeconds = 0.9f;
{m.group(2)}            g_riptideHit.clear();
{m.group(2)}            soundManager.playGlobalSound(MobSound::BowShoot);
{m.group(2)}        }}
{m.group(2)}    }}
""", "throw else")
sub(M, r"if \(tridentUsable && tridentChargeSeconds >= 0\.5f && inventory\.remove\(tridentSlot, 1\)\) \{",
    f"if (tridentUsable && riptideLevel == 0 && tridentChargeSeconds >= 0.5f && inventory.remove(tridentSlot, 1)) {{ {C}", "throw condition")
# the spin: mobs touched in the next 0.9 s are hurt once
def spin(m):
    i = m.group(2)
    return (m.group(1) + f"""{i}// {MARK}: spin attack, every mob touched while the launch lasts takes 8 damage once
{i}if (g_riptideSpinSeconds > 0.0f) {{
{i}    g_riptideSpinSeconds -= deltaTime;
{i}    const Vec3 spinCenter{{player.position().x, player.position().y + 0.9f, player.position().z}};
{i}    for (const auto& spinEntity : entityManager.entities()) {{
{i}        Entity* touched = spinEntity.get();
{i}        if (touched->mobType() == MobType::Arrow || g_riptideHit.count(touched) != 0)
{i}            continue;
{i}        const float sx = touched->position.x - spinCenter.x;
{i}        const float sz = touched->position.z - spinCenter.z;
{i}        const float sy = touched->position.y + touched->height * 0.5f - spinCenter.y;
{i}        if (sx * sx + sz * sz + sy * sy > 1.8f * 1.8f)
{i}            continue;
{i}        g_riptideHit.insert(touched);
{i}        const Vec3 away = camera.forward();
{i}        touched->hurt(8.0f, {{away.x * 4.0f, 3.0f, away.z * 4.0f}}, true);
{i}    }}
{i}}}
""" + i + "// WOLF_BEG_SHAKE: wolves tilt their heads")
sub(M, r"(\n)([ \t]*)// WOLF_BEG_SHAKE: wolves tilt their heads", spin, "spin")
sub(M, r"^static float g_tridentChargeSeconds = 0\.0f;[^\n]*\n",
    lambda m: m.group(0) + f"static float g_riptideSpinSeconds = 0.0f; // {MARK}\nstatic std::unordered_set<const Entity*> g_riptideHit; // {MARK}\n", "globals")
if "#include <unordered_set>" not in new[M]:
    sub(M, r"^#include <vector>\n", "#include <unordered_set> // " + MARK + "\n#include <vector>\n", "include")

if DRY:
    print(f"{MARK}: dry-run OK."); sys.exit(0)
for n in NAMES:
    if new[n] != old[n]:
        b = paths[n].parent / (paths[n].name + ".before_tridentriptide")
        if not b.exists():
            b.write_text(old[n], encoding="utf-8")
        paths[n].write_text(new[n], encoding="utf-8")
print(f"{MARK}: done. Next: cbuild")
