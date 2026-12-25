#!/usr/bin/env python3
"""apply_bamboo_fix.py  --  BAMBOO_FIX

1. Bamboo grows: the top of every stalk near you slowly gets taller (up to 16 blocks, one block roughly
   every 30 s), saplings become bamboo.
2. Bamboo placement rules (like Minecraft): bamboo only stands on soil (grass, dirt, podzol, coarse dirt, sand,
   gravel, mud, moss, rooted dirt); the first one on the ground is a sapling; clicking a stalk with bamboo in
   hand makes it one block taller; it can no longer float in the air.
3. Bone meal makes a bamboo stalk grow 1-3 blocks (a sapling becomes bamboo).
4. Sound categories for bamboo and for the lush blocks (moss, azalea, azalea leaves, cave vines, rooted dirt,
   hanging roots, spore blossom, big and small dripleaf). Each category plays your sound files from
   assets/audio/blocks/<name>/{break,step,place}/ (break1.ogg, step1.ogg, place1.ogg ...) and uses the
   GRASS sounds as long as its folder has no files, so nothing goes silent. The empty folders are created.

Needs apply_bamboo_jungle.py and apply_lush_phase3.py (the plant manager) applied first.
    python3 apply_bamboo_fix.py [project_root]
Originals are kept as <file>.before_bamboo_fix.
"""
import math
import os
import re
import shutil
import sys

ROOT = "."
for _arg in sys.argv[1:]:
    ROOT = _arg
SKIP_DIRS = {".git", "build", "cmake-build-debug", "cmake-build-release", "worlds",
             "node_modules", "__pycache__", ".venv", "venv"}
ERRORS = []
WARNINGS = []
PATCHERS = {}


PREFER = {"generate_atlas.py": "assets/textures"}   # the main atlas script (end/ and nether/ have their own)


def find(name):
    hits = []
    for folder, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs
                   if d not in SKIP_DIRS and not d.startswith("build") and not d.startswith("cmake-build")]
        if name in files:
            hits.append(os.path.join(folder, name))
    if len(hits) > 1 and name in PREFER:
        preferred = [h for h in hits if PREFER[name] in h.replace("\\", "/")]
        if len(preferred) == 1:
            hits = preferred
    if len(hits) != 1:
        ERRORS.append(f"{name}: expected exactly one file under {ROOT}, found {len(hits)} {hits}")
        return None
    return hits[0]


class Patcher:
    def __init__(self, name):
        self.name = name
        self.path = find(name)
        self.text = ""
        self.crlf = False
        self.original = ""
        if self.path:
            raw = open(self.path, encoding="utf-8", newline="").read()
            self.crlf = "\r\n" in raw
            self.text = raw.replace("\r\n", "\n")
            self.original = self.text
        PATCHERS[name] = self

    def ok(self):
        return self.path is not None

    def fail(self, message):
        ERRORS.append(f"{self.name}: {message}")

    def warn(self, message):
        WARNINGS.append(f"{self.name}: {message}")

    def regex(self, pattern, replacement, what, flags=0, expect=1, optional=False):
        """Replace `pattern` (a regex). expect=None means 'at least one'."""
        if not self.ok():
            return 0
        new_text, count = re.subn(pattern, replacement, self.text, flags=flags)
        good = count >= 1 if expect is None else count == expect
        if not good:
            (self.warn if optional else self.fail)(
                f"could not find {what} (matched {count}, wanted {expect if expect is not None else '>=1'})")
            return 0
        self.text = new_text
        return count

    def append_enum(self, header_re, entries, what):
        """Append `entries` (list of (name, comment)) to an enum; returns the old enumerator names."""
        if not self.ok():
            return None
        m = re.search(r"(" + header_re + r"[^{;]*\{)(.*?)(\n[ \t]*\};)", self.text, re.S)
        if not m:
            self.fail(f"could not find the {what} enum")
            return None
        lines = m.group(2).split("\n")
        last = None
        for i in range(len(lines) - 1, -1, -1):
            if lines[i].split("//")[0].strip():
                last = i
                break
        if last is None:
            self.fail(f"the {what} enum looks empty")
            return None
        code, sep, comment = lines[last].partition("//")
        if not code.rstrip().endswith(","):
            lines[last] = code.rstrip() + "," + (("   //" + comment) if sep else "")
        names = [n.split("=")[0].strip()
                 for n in "\n".join(l.split("//")[0] for l in lines).replace("\n", " ").split(",")
                 if n.strip()]
        rendered = []
        for index, (name, comment_text) in enumerate(entries):
            comma = "," if index < len(entries) - 1 else ""
            note = f"   // {comment_text}" if comment_text else ""
            rendered.append(f"    {name}{comma}{note}")
        body = "\n".join(lines) + "\n" + "\n".join(rendered)
        self.text = self.text[:m.start(2)] + body + self.text[m.end(2):]
        return names


def done_marker(patcher, marker):
    return patcher.ok() and marker in patcher.text


def finish(marker_note):
    if WARNINGS:
        print("Warnings (optional parts that were skipped):")
        for line in WARNINGS:
            print("  -", line)
    if ERRORS:
        print("\nERRORS - nothing was written:")
        for line in ERRORS:
            print("  -", line)
        print("\nSend me the text around the place named above (or the whole file) and I will adapt the patch.")
        sys.exit(1)
    changed = 0
    for patcher in PATCHERS.values():
        if patcher.ok() and patcher.text != patcher.original:
            shutil.copyfile(patcher.path, patcher.path + marker_note)
            text = patcher.text.replace("\n", "\r\n") if patcher.crlf else patcher.text
            with open(patcher.path, "w", encoding="utf-8", newline="") as handle:
                handle.write(text)
            print("patched", patcher.path)
            changed += 1
    print(f"\n{changed} file(s) patched (originals saved as *{marker_note}).")


def function_open(signature_regex):
    """Regex for the start of a function body: the signature up to and including its '{\\n'."""
    return r"(" + signature_regex + r"\s*\{\n)"


MARK = "BAMBOO_FIX"
RULES_CODE = r'''
// ----- BAMBOO_FIX: bamboo grows, is planted on soil and likes bone meal ------------------------
namespace {
constexpr int MaxBambooHeight = 16;
bool isBambooStalkBlock(Block block) {   // the stalk blocks, not the sapling
    return block >= Block::Bamboo && block <= Block::BambooLargeLeaves;
}
}

// Grows the stalk whose top block is at (x, topY, z) by one block (up to 16). The new top block carries
// the large leaves, the two below it the small leaves, the rest none, like the generated stalks.
bool growBambooStalk(World& world, int x, int topY, int z) {
    Block top = Block::Air;
    if (!world.tryGetBlockAtWorld(x, topY, z, top) || !isBambooStalkBlock(top)) return false;
    Block above = Block::Air;
    if (!world.tryGetBlockAtWorld(x, topY + 1, z, above)
        || (above != Block::Air && (!isPlantBlock(above) || isBambooBlock(above)))) {
        return false;   // something is in the way
    }
    int height = 0;
    for (int y = topY; height < MaxBambooHeight; --y) {
        Block cell = Block::Air;
        if (!world.tryGetBlockAtWorld(x, y, z, cell) || !isBambooStalkBlock(cell)) break;
        ++height;
    }
    if (height >= MaxBambooHeight) return false;
    if (!world.setBlockAtWorld(x, topY + 1, z, Block::BambooLargeLeaves)) return false;
    for (int i = 1; i <= 3; ++i) {
        Block cell = Block::Air;
        if (!world.tryGetBlockAtWorld(x, topY + 1 - i, z, cell) || !isBambooStalkBlock(cell)) break;
        world.setBlockAtWorld(x, topY + 1 - i, z, i <= 2 ? Block::BambooSmallLeaves : Block::Bamboo);
    }
    return true;
}

// Looks at the bamboo around the player: stalks slowly grow taller and saplings become bamboo.
void LushPlantManager::growBamboo(World& world, int centerX, int centerY, int centerZ) {
    std::uniform_real_distribution<float> unit(0.0f, 1.0f);
    for (int y = centerY - GrowthRadius; y <= centerY + GrowthRadius; ++y) {
        for (int z = centerZ - GrowthRadius; z <= centerZ + GrowthRadius; ++z) {
            for (int x = centerX - GrowthRadius; x <= centerX + GrowthRadius; ++x) {
                Block cell = Block::Air;
                if (!world.tryGetBlockAtWorld(x, y, z, cell)) continue;
                if (cell == Block::BambooLargeLeaves) {
                    if (unit(random) < BambooGrowthChance) growBambooStalk(world, x, y, z);
                } else if (cell == Block::BambooSapling) {
                    if (unit(random) < BambooGrowthChance * 1.5f) {
                        world.setBlockAtWorld(x, y, z, Block::BambooLargeLeaves);
                    }
                }
            }
        }
    }
}
'''

sound_hpp = Patcher("SoundManager.hpp")
if done_marker(sound_hpp, MARK):
    print("The bamboo fix is already applied. Nothing to do.")
    sys.exit(0)
chunk_hpp = Patcher("Chunk.hpp")
interaction_hpp = Patcher("BlockInteraction.hpp")
if chunk_hpp.ok() and "BambooLargeLeaves" not in chunk_hpp.text:
    print("Run apply_bamboo_jungle.py first (there is no bamboo yet).")
    sys.exit(1)
if interaction_hpp.ok() and "class LushPlantManager" not in interaction_hpp.text:
    print("Run apply_lush_phase3.py first (the plant manager is missing).")
    sys.exit(1)
interaction_cpp = Patcher("BlockInteraction.cpp")
sound_cpp = Patcher("SoundManager.cpp")

# categories: (enum name, folder)
CATEGORIES = [("Bamboo", "bamboo"), ("Moss", "moss"), ("Azalea", "azalea"), ("AzaleaLeaves", "azalea_leaves"),
              ("CaveVines", "cave_vines"), ("RootedDirt", "rooted_dirt"), ("HangingRoots", "hanging_roots"),
              ("SporeBlossom", "spore_blossom"), ("BigDripleaf", "big_dripleaf"), ("SmallDripleaf", "small_dripleaf")]
text = chunk_hpp.text if chunk_hpp.ok() else ""
BLOCKS = [  # (block name, category)
    ("MossBlock", "Moss"), ("MossCarpet", "Moss"), ("Azalea", "Azalea"), ("FloweringAzalea", "Azalea"),
    ("AzaleaLeaves", "AzaleaLeaves"), ("FloweringAzaleaLeaves", "AzaleaLeaves"),
    ("CaveVines", "CaveVines"), ("CaveVinesLit", "CaveVines"), ("CaveVinesPlant", "CaveVines"),
    ("CaveVinesPlantLit", "CaveVines"), ("RootedDirt", "RootedDirt"), ("HangingRoots", "HangingRoots"),
    ("SporeBlossom", "SporeBlossom"), ("BigDripleaf", "BigDripleaf"), ("BigDripleafStem", "BigDripleaf"),
    ("BigDripleafTilted", "BigDripleaf"), ("SmallDripleaf", "SmallDripleaf"), ("SmallDripleafTop", "SmallDripleaf"),
    ("Bamboo", "Bamboo"), ("BambooSmallLeaves", "Bamboo"), ("BambooLargeLeaves", "Bamboo"), ("BambooSapling", "Bamboo"),
]
BLOCKS = [b for b in BLOCKS if re.search(r"\b" + b[0] + r"\b", text)]

# ------------------------------------------------------------------ 4. sound categories
if sound_hpp.ok():
    m = re.search(r"(enum class SoundCategory[^{]*\{.*?)(\n[ \t]*Count\n\};)", sound_hpp.text, re.S)
    if not m:
        sound_hpp.fail("could not find the SoundCategory enum")
    else:
        body = m.group(1).rstrip()
        if not body.endswith(","):
            body += ","
        names = ",\n    ".join(c[0] for c in CATEGORIES)
        sound_hpp.text = (sound_hpp.text[:m.start()] + body + "\n    // BAMBOO_FIX: no files -> the grass sounds\n    "
                          + names + "," + m.group(2) + sound_hpp.text[m.end():])
NAME_CASES = "".join(f'    case SoundCategory::{n}: return "{f}";   // BAMBOO_FIX\n' for n, f in CATEGORIES)
sound_cpp.regex(r"(    case SoundCategory::Count: break;\n    \}\n    return \"\";\n\}\n\nconst char\* eventName\()",
                lambda m: NAME_CASES + m.group(1), "the categoryName() switch")
PREFIX_CASES = "".join(f"    case SoundCategory::{n}:   // BAMBOO_FIX\n" for n, _f in CATEGORIES) + "        return eventName(event);\n"
sound_cpp.regex(r"(    case SoundCategory::Count:\n        break;\n    \}\n    return \"\";\n\}\n\nstd::filesystem::path sampleDirectory\()",
                lambda m: PREFIX_CASES + m.group(1), "the soundFilePrefix() switch")
sound_cpp.regex(r"(\n)(    SampleSet& selectedSamples =\n)",
                lambda m: m.group(1) + "    // BAMBOO_FIX: a category without sound files uses the grass sounds\n"
                          "    if (category >= SoundCategory::Bamboo\n"
                          "        && samples[static_cast<std::size_t>(event)][static_cast<std::size_t>(category)].variants.empty()) {\n"
                          "        category = SoundCategory::Grass;\n    }\n" + m.group(2),
                "the sound selection in SoundManager::play()")
MAP = "".join(f"    case Block::{b}: category = SoundCategory::{c}; return true;\n" for b, c in BLOCKS)
sound_cpp.regex(r"(bool soundCategoryForBlock\(Block block, SoundCategory& category\)\s*\{\n)",
                lambda m: m.group(1) + "    // BAMBOO_FIX: the lush and bamboo blocks have their own sound categories\n    switch (block) {\n"
                          + MAP + "    default: break;\n    }\n", "soundCategoryForBlock()")

# ------------------------------------------------------------------ 1-3. growth, placement, bone meal
if interaction_hpp.ok():
    interaction_hpp.regex(r"(    static constexpr int MaxVineLength = 25;\n)",
                          r"\g<1>    static constexpr float BambooGrowthChance = 0.10f;   // BAMBOO_FIX: per look (every 3 s) and stalk\n",
                          "MaxVineLength in LushPlantManager")
    interaction_hpp.regex(r"(    void growVines\(World& world, int centerX, int centerY, int centerZ\);\n)",
                          r"\g<1>    void growBamboo(World& world, int centerX, int centerY, int centerZ);   // BAMBOO_FIX\n",
                          "growVines() in LushPlantManager")
    interaction_hpp.text = interaction_hpp.text.rstrip("\n") + """

// BAMBOO_FIX: grows the bamboo stalk whose top block is at (x, topY, z) by one block (up to 16).
bool growBambooStalk(World& world, int x, int topY, int z);
// Bamboo stands on these (and on other bamboo).
inline bool isBambooSoil(Block block) {
    return block == Block::Grass || block == Block::SnowyGrass || block == Block::Dirt
        || block == Block::CoarseDirt || block == Block::Podzol || block == Block::Sand
        || block == Block::Gravel || block == Block::MudBlock || block == Block::MossBlock
        || block == Block::RootedDirt;
}
"""
if interaction_cpp.ok():
    interaction_cpp.regex(r"(void LushPlantManager::growVines\(World& world, int centerX, int centerY, int centerZ\) \{\n)",
                          r"\g<1>    growBamboo(world, centerX, centerY, centerZ);   // BAMBOO_FIX\n",
                          "LushPlantManager::growVines()")
    interaction_cpp.text = interaction_cpp.text.rstrip("\n") + "\n" + RULES_CODE
    # placement: clicking a stalk with bamboo makes it taller; on the ground the first one is a sapling
    interaction_cpp.regex(
        r"(    // Plants can be built over: clicking one places the block in its own cell\.\n)",
        lambda m: ("    if (placementBlock == Block::Bamboo && isBambooBlock(hit.blockType)   // BAMBOO_FIX\n"
                   "        && hit.blockType != Block::BambooSapling) {\n"
                   "        int topY = hit.block.y;   // the top of the clicked stalk\n"
                   "        Block above = Block::Air;\n"
                   "        while (world.tryGetBlockAtWorld(hit.block.x, topY + 1, hit.block.z, above)\n"
                   "               && above >= Block::Bamboo && above <= Block::BambooLargeLeaves) {\n"
                   "            ++topY;\n"
                   "        }\n"
                   "        if (!growBambooStalk(world, hit.block.x, topY, hit.block.z)) return false;\n"
                   "        return inventory.remove(Inventory::MainSlotCount + inventory.selectedHotbar(), 1);\n"
                   "    }\n") + m.group(1),
        "the 'Plants can be built over' comment in placeSelectedBlock()")
    interaction_cpp.regex(
        r"(    if \(isPointedDripstone\(destination\)\) return false;[^\n]*\n)",
        lambda m: m.group(1)
        + "    if (placementBlock == Block::Bamboo) {   // BAMBOO_FIX: it stands on soil; the first one is a sapling\n"
          "        Block soil = Block::Air;\n"
          "        if (!world.tryGetBlockAtWorld(placeAt.x, placeAt.y - 1, placeAt.z, soil) || !isBambooSoil(soil)) {\n"
          "            return false;\n"
          "        }\n"
          "        placementBlock = Block::BambooSapling;\n"
          "    }\n",
        "the pointed dripstone check in placeSelectedBlock()")
    interaction_cpp.regex(
        r"(    if \(stack\.craftItem == CraftItem::BoneMeal\) \{[^\n]*\n)",
        lambda m: m.group(1)
        + "        if (isBambooBlock(hit.blockType)) {   // BAMBOO_FIX: bone meal makes bamboo grow 1-3 blocks\n"
          "            if (hit.blockType == Block::BambooSapling) {\n"
          "                if (!world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z,\n"
          "                                           Block::BambooLargeLeaves)) return false;\n"
          "                return inventory.remove(toolSlot, 1);\n"
          "            }\n"
          "            int topY = hit.block.y;\n"
          "            Block above = Block::Air;\n"
          "            while (world.tryGetBlockAtWorld(hit.block.x, topY + 1, hit.block.z, above)\n"
          "                   && above >= Block::Bamboo && above <= Block::BambooLargeLeaves) {\n"
          "                ++topY;\n"
          "            }\n"
          "            const int stages = 1 + static_cast<int>(randomDrop(3));\n"
          "            bool grown = false;\n"
          "            for (int i = 0; i < stages; ++i) {\n"
          "                if (!growBambooStalk(world, hit.block.x, topY + i, hit.block.z)) break;\n"
          "                grown = true;\n"
          "            }\n"
          "            return grown && inventory.remove(toolSlot, 1);\n"
          "        }\n",
        "the bone meal branch of useFarmingItem()", optional=True)

finish(".before_bamboo_fix")
# the empty sound folders, so you know where the files go
blocks_dir = os.path.join(ROOT, "assets", "audio", "blocks")
if os.path.isdir(blocks_dir):
    made = 0
    for _name, folder in CATEGORIES:
        for event in ("break", "step", "place"):
            path = os.path.join(blocks_dir, folder, event)
            if not os.path.isdir(path):
                os.makedirs(path, exist_ok=True)
                made += 1
    print(f"Sound folders created: {made} (assets/audio/blocks/<name>/break|step|place). Put break1.ogg, step1.ogg, "
          f"place1.ogg ... in them.")
else:
    print("Create assets/audio/blocks/<name>/{break,step,place}/ for: " + ", ".join(f for _n, f in CATEGORIES))
print("Rebuild. Bamboo grows, needs soil, takes bone meal; the new sound folders fall back to the grass sounds.")
