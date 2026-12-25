#!/usr/bin/env python3
"""SPEARS_RENDER: the six spears in the hand and as dropped items.

Run AFTER apply_spears.py, from the project root:
    python3 apply_spears_render.py

What it changes
  * HandRenderer.hpp : uiTileForItem() knows the 6 spear icons (the held item is
                       the icon extruded into voxels, like every other tool)
  * DroppedItems.cpp : toolIconNames (items/<name>.png), toolTint, toolShape, and the
                       three loops that stopped at ToolType::Brush now stop at
                       ToolType::DiamondSpear
  * DroppedItems.hpp : the per-tool arrays (toolVaos / toolVbos / toolVoxels) must be big
                       enough for the new ids (38..43). The script fixes the three forms I
                       expect and REFUSES to patch anything if it meets another one, because
                       an array that is too small would corrupt memory.

All-or-nothing: every anchor is checked first, files are written only if all passed.
"""

import re
import shutil
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
SRC = ROOT / "src"
MARKER = "SPEARS_RENDER"
LAST_TOOL = "ToolType::DiamondSpear"
NEW_ARRAY_SIZE = 44          # Brush = 37, so ids 0..43

pending = {}                 # path -> new text


def fail(message):
    raise SystemExit("apply_spears_render.py: " + message + "\nNothing was changed.")


def load(path):
    if not path.exists():
        fail(f"{path} not found (run this from the project root, after apply_spears.py)")
    return path.read_text(encoding="utf-8")


def edit(path, edits):
    text = load(path)
    if MARKER in text:
        print(f"skipped {path.name} (already patched)")
        return
    for old, new, expected in edits:
        found = text.count(old)
        if found != expected:
            fail(f"{path.name}: anchor expected {expected}x, found {found}x:\n{old!r}")
        text = text.replace(old, new)
    pending[path] = text


# ----------------------------------------------------------- the spears are in Tools.hpp?
if "WoodenSpear" not in load(SRC / "Tools.hpp"):
    fail("Tools.hpp has no WoodenSpear: run apply_spears.py first")

# ------------------------------------------------------------------ HandRenderer.hpp
edit(SRC / "HandRenderer.hpp", [(
    "            case ToolType::Brush: return static_cast<int>(UiTextureTile::Brush);\n",
    "            case ToolType::Brush: return static_cast<int>(UiTextureTile::Brush);\n"
    "            // SPEARS_RENDER\n"
    "            case ToolType::WoodenSpear: return static_cast<int>(UiTextureTile::WoodenSpear);\n"
    "            case ToolType::StoneSpear: return static_cast<int>(UiTextureTile::StoneSpear);\n"
    "            case ToolType::CopperSpear: return static_cast<int>(UiTextureTile::CopperSpear);\n"
    "            case ToolType::IronSpear: return static_cast<int>(UiTextureTile::IronSpear);\n"
    "            case ToolType::GoldSpear: return static_cast<int>(UiTextureTile::GoldenSpear);\n"
    "            case ToolType::DiamondSpear: return static_cast<int>(UiTextureTile::DiamondSpear);\n",
    1,
)])

# ------------------------------------------------------------------ DroppedItems.cpp
edit(SRC / "DroppedItems.cpp", [
    # tints (only used by the cube fallback model, kept consistent anyway)
    ("    case ToolType::WoodenSword:\n        return {0.72f, 0.48f, 0.22f};",
     "    case ToolType::WoodenSword: case ToolType::WoodenSpear:   // SPEARS_RENDER\n"
     "        return {0.72f, 0.48f, 0.22f};", 1),
    ("    case ToolType::StoneSword: case ToolType::Shears: case ToolType::Brush:\n"
     "        return {0.38f, 0.40f, 0.43f};",
     "    case ToolType::StoneSword: case ToolType::Shears: case ToolType::Brush:\n"
     "    case ToolType::StoneSpear:\n        return {0.38f, 0.40f, 0.43f};", 1),
    ("    case ToolType::IronSword:\n        return {0.36f, 0.40f, 0.44f};",
     "    case ToolType::IronSword: case ToolType::IronSpear:\n"
     "        return {0.36f, 0.40f, 0.44f};", 1),
    ("case ToolType::GoldHoe: case ToolType::GoldSword:\n        return {0.94f, 0.70f, 0.20f};",
     "case ToolType::GoldHoe: case ToolType::GoldSword:\n"
     "    case ToolType::GoldSpear:\n        return {0.94f, 0.70f, 0.20f};", 1),
    ("    case ToolType::DiamondSword:\n        return {0.24f, 0.88f, 0.78f};",
     "    case ToolType::DiamondSword: case ToolType::DiamondSpear:\n"
     "        return {0.24f, 0.88f, 0.78f};", 1),
    ("    case ToolType::CopperSword:\n        return {0.88f, 0.43f, 0.30f};",
     "    case ToolType::CopperSword: case ToolType::CopperSpear:\n"
     "        return {0.88f, 0.43f, 0.30f};", 1),
    # cube fallback: a spear is drawn with the sword shape (long blade) until it has its own
    ("    case ToolType::NetheriteSword:\n        return ToolShape::Sword;\n",
     "    case ToolType::NetheriteSword:\n"
     "    case ToolType::WoodenSpear: case ToolType::StoneSpear: case ToolType::CopperSpear:\n"
     "    case ToolType::IronSpear: case ToolType::GoldSpear: case ToolType::DiamondSpear:\n"
     "        return ToolShape::Sword;\n", 1),
    # item textures: assets/textures/items/<name>.png
    ('    case ToolType::NetheriteSword: return {"netherite_sword"};\n',
     '    case ToolType::NetheriteSword: return {"netherite_sword"};\n'
     '    case ToolType::WoodenSpear: return {"wooden_spear"};\n'
     '    case ToolType::StoneSpear: return {"stone_spear"};\n'
     '    case ToolType::CopperSpear: return {"copper_spear"};\n'
     '    case ToolType::IronSpear: return {"iron_spear"};\n'
     '    case ToolType::GoldSpear: return {"golden_spear", "gold_spear"};\n'
     '    case ToolType::DiamondSpear: return {"diamond_spear"};\n', 1),
    # the three loops that built / checked / loaded the tool models up to Brush
    ("toolId <= static_cast<int>(ToolType::Brush); ++toolId) {",
     "toolId <= static_cast<int>(" + LAST_TOOL + "); ++toolId) {   // SPEARS_RENDER", 3),
])

# ------------------------------------------------------------------ DroppedItems.hpp
hpp = SRC / "DroppedItems.hpp"
hpp_text = load(hpp)
if MARKER not in hpp_text:
    statements = list(re.finditer(r"[^;\n]*\b(toolVaos|toolVbos|toolVoxels)\b[^;]*;", hpp_text))
    declarations = [m for m in statements if "std::array" in m.group(0)]
    names_found = {m.group(1) for m in declarations}
    if names_found != {"toolVaos", "toolVbos", "toolVoxels"}:
        fail("DroppedItems.hpp: could not find the declarations of toolVaos / toolVbos / "
             f"toolVoxels (found {sorted(names_found)}). Send me this file.")
    new_text = hpp_text
    # Named constant form: std::array<GLuint, ToolModelCount> toolVaos{};
    # -> fix the constant itself (ToolModelCount = ToolType::Brush + 1).
    if any("ToolModelCount" in m.group(0) for m in declarations):
        const_old = "static_cast<std::size_t>(ToolType::Brush) + 1;"
        if new_text.count(const_old) != 1:
            fail("DroppedItems.hpp: ToolModelCount is used but its definition "
                 "'static_cast<std::size_t>(ToolType::Brush) + 1;' was not found exactly once. "
                 "Send me this file.")
        new_text = new_text.replace(
            const_old, "static_cast<std::size_t>(" + LAST_TOOL + ") + 1;   // " + MARKER, 1)
    for match in declarations:
        statement = match.group(0)
        if "ToolModelCount" in statement:
            continue   # sized by the constant fixed above
        if "ToolType::Brush" in statement:
            replacement = statement.replace("ToolType::Brush", LAST_TOOL)
        else:
            number = re.search(r",\s*(\d+)\s*>", statement)
            if number is None:
                fail(f"DroppedItems.hpp: unknown array size form:\n  {statement.strip()}\n"
                     "Send me this file so I can size it for the spear ids.")
            size = int(number.group(1))
            if size >= NEW_ARRAY_SIZE:
                continue
            replacement = statement.replace(number.group(0),
                                            f", {NEW_ARRAY_SIZE}>   /* SPEARS_RENDER */", 1)
        new_text = new_text.replace(statement, replacement, 1)
    if new_text == hpp_text:
        print("DroppedItems.hpp: arrays already large enough")
    else:
        if MARKER not in new_text:
            new_text += f"\n// {MARKER}: tool arrays cover the spear ids\n"
        pending[hpp] = new_text

# ------------------------------------------------------------------ write everything
for path, text in pending.items():
    backup = path.with_name(path.name + ".before_spears_render")
    if not backup.exists():
        shutil.copy2(path, backup)
    path.write_text(text, encoding="utf-8")

print("patched :", ", ".join(p.name for p in pending) or "-")
