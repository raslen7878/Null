#!/usr/bin/env python3
"""apply_lush_caves_phase2.py  --  LUSH_GLOW_BERRIES (phase 2a)

Run AFTER apply_lush_caves.py. Adds the glow berries item:
  * CraftItem::GlowBerries + its inventory icon (UI atlas tile, items/glow_berries.png),
  * right-click a lit cave vine to pick the berries (the vine turns dark, like Minecraft),
  * right-click the underside of a block with glow berries in hand to plant a cave vine.
Eating them is NOT included yet: I need the file that defines foodNutrition().

    python3 apply_lush_caves_phase2.py [project_root]
then:  python3 generate_atlas.py   and rebuild.  Originals: <file>.before_lush_glow_berries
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


MARK = "LUSH_GLOW_BERRIES"
chunk_hpp = Patcher("Chunk.hpp")
if not done_marker(chunk_hpp, "LUSH_CAVES"):
    print("Run apply_lush_caves.py first (phase 1 is not applied).")
    sys.exit(1)
inventory_hpp = Patcher("Inventory.hpp")
if done_marker(inventory_hpp, MARK):
    print("Phase 2 is already applied. Nothing to do.")
    sys.exit(0)
inventory_cpp = Patcher("Inventory.cpp")
atlas_hpp = Patcher("TextureAtlas.hpp")
layout = Patcher("TextureAtlasLayout.hpp")
atlas_py = Patcher("generate_atlas.py")
dropped_cpp = Patcher("DroppedItems.cpp")
interaction_hpp = Patcher("BlockInteraction.hpp")
interaction_cpp = Patcher("BlockInteraction.cpp")
main_cpp = Patcher("main.cpp")

# ------------------------------------------------------------------ CraftItem::GlowBerries
state = {}


def add_craft_item(m):
    number = int(m.group(3))
    state["craft"] = number
    return (m.group(1) + f"{m.group(2)}GlowBerries = {number},   // LUSH_GLOW_BERRIES\n"
            f"{m.group(2)}Count = {number + 1}\n}};")


inventory_hpp.regex(r"(enum class CraftItem\b[^{]*\{.*?\n)([ \t]*)Count\s*=\s*(\d+)\s*\n\};",
                    add_craft_item, "the CraftItem enum (with its Count entry)", flags=re.S)
inventory_cpp.regex(r'(\n    case CraftItem::SweetBerries: return "Sweet Berries";)',
                    r'\g<1>\n    case CraftItem::GlowBerries: return "Glow Berries";   // LUSH_GLOW_BERRIES',
                    "the CraftItem::SweetBerries name")
dropped_cpp.regex(r"(\n    case CraftItem::SweetBerries: return static_cast<int>\(UiTextureTile::SweetBerries\);)",
                  r"\g<1>\n    case CraftItem::GlowBerries: return static_cast<int>(UiTextureTile::GlowBerries);   // LUSH_GLOW_BERRIES",
                  "the SweetBerries icon mapping in DroppedItems.cpp")

# ------------------------------------------------------------------ UI atlas tile
old_ui = atlas_hpp.append_enum(r"enum class UiTextureTile\b", [("GlowBerries", "LUSH_GLOW_BERRIES")], "UiTextureTile")
ui_index = len(old_ui) if old_ui else 0
ui_rows_needed = int(math.ceil((ui_index + 1) / 6.0))


def bump(text, pattern):
    m = re.search(pattern, text, re.M)
    if not m:
        return text, None
    new = max(int(m.group(2)), ui_rows_needed)
    return text[:m.start(2)] + str(new) + text[m.end(2):], new


if layout.ok():
    layout.text, rows = bump(layout.text, r"(constexpr int UiRows = )(\d+)")
    if rows is None:
        layout.fail("could not find UiRows")
if atlas_py.ok():
    atlas_py.text, rows = bump(atlas_py.text, r"^(UI_ROWS = )(\d+)")
    if rows is None:
        atlas_py.fail("could not find UI_ROWS")
    if re.search(r"^\s*\(" + str(ui_index) + r",\s*\"", atlas_py.text, re.M):
        atlas_py.fail(f"UI atlas cell {ui_index} is already used in generate_atlas.py, but the UiTextureTile "
                      f"enum in TextureAtlas.hpp says it is free. The enum and the atlas disagree - send me both.")
    atlas_py.regex(r"(PATCHED_UI_TILES = \()(.*?)(\n\))",
                   lambda m: m.group(1) + m.group(2)
                   + f'\n    ({ui_index}, "items/glow_berries.png", "Glow berries"),   # LUSH_GLOW_BERRIES' + m.group(3),
                   "the PATCHED_UI_TILES tuple", flags=re.S)

# ------------------------------------------------------------------ pick / plant
if interaction_hpp.ok():
    interaction_hpp.text = interaction_hpp.text.rstrip("\n") + """

// LUSH_GLOW_BERRIES: pick the berries off a lit cave vine / plant a cave vine under a block.
bool pickGlowBerries(World& world, DroppedItems& droppedItems, const BlockRayHit& hit);
bool placeGlowBerries(World& world, Inventory& inventory, std::size_t toolSlot,
                      const BlockRayHit& hit);
"""
if interaction_cpp.ok():
    interaction_cpp.text = interaction_cpp.text.rstrip("\n") + """

// LUSH_GLOW_BERRIES
bool pickGlowBerries(World& world, DroppedItems& droppedItems, const BlockRayHit& hit) {
    Block unlit = Block::Air;
    if (hit.blockType == Block::CaveVinesLit) {
        unlit = Block::CaveVines;
    } else if (hit.blockType == Block::CaveVinesPlantLit) {
        unlit = Block::CaveVinesPlant;
    } else {
        return false;
    }
    const Vec3 position{static_cast<float>(hit.block.x) + 0.5f,
                        static_cast<float>(hit.block.y) + 0.5f,
                        static_cast<float>(hit.block.z) + 0.5f};
    if (!droppedItems.spawnCraftStack(CraftItem::GlowBerries, 1, position)) return false;
    return world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, unlit);
}

bool placeGlowBerries(World& world, Inventory& inventory, std::size_t toolSlot,
                      const BlockRayHit& hit) {
    const ItemStack& stack = inventory.slot(toolSlot);
    if (!stack.isCraftItem() || stack.craftItem != CraftItem::GlowBerries) return false;
    // Cave vines hang from the underside of a solid block.
    if (hit.face != BlockFace::Bottom) return false;
    if (isPlantBlock(hit.blockType) || isThinGroundCover(hit.blockType)
        || !world.isSolidAtBlock(hit.block.x, hit.block.y, hit.block.z)) {
        return false;
    }
    Block below = Block::Air;
    if (!world.tryGetBlockAtWorld(hit.block.x, hit.block.y - 1, hit.block.z, below)
        || below != Block::Air) {
        return false;
    }
    if (!world.setBlockAtWorld(hit.block.x, hit.block.y - 1, hit.block.z, Block::CaveVines)) {
        return false;
    }
    if (!inventory.remove(toolSlot, 1)) {
        world.setBlockAtWorld(hit.block.x, hit.block.y - 1, hit.block.z, Block::Air);
        return false;
    }
    return true;
}
"""

# ------------------------------------------------------------------ main.cpp hook
main_cpp.regex(r"(\} else if \(harvestSweetBerryBush\(world, droppedItems, target\)\) \{\n"
               r"([ \t]*)soundManager\.playSweetBerryPick\(\);\n)",
               lambda m: (m.group(1)
                          + "            } else if (pickGlowBerries(world, droppedItems, target)) {   // LUSH_GLOW_BERRIES\n"
                          + m.group(2) + "soundManager.playSweetBerryPick();\n"
                          + "            } else if (placeGlowBerries(world, inventory, toolSlot, target)) {\n"
                          + m.group(2) + "soundManager.playSweetBerryPick();\n"),
               "the harvestSweetBerryBush branch in main.cpp", optional=True)
if any("harvestSweetBerryBush branch" in w for w in WARNINGS):
    WARNINGS.append("main.cpp: add this by hand after the harvestSweetBerryBush(...) branch of the "
                    "right-click chain:  } else if (pickGlowBerries(world, droppedItems, target)) { "
                    "soundManager.playSweetBerryPick(); } else if (placeGlowBerries(world, inventory, toolSlot, target)) "
                    "{ soundManager.playSweetBerryPick();")

finish(".before_lush_glow_berries")
print("Next:  python3 generate_atlas.py   and rebuild. (Eating glow berries needs the file with foodNutrition().)")
