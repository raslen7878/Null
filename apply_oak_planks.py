#!/usr/bin/env python3
"""Adds Block::OakPlanks. Run once from the project root. Nothing is written unless every step fits."""
import re
import sys
from pathlib import Path

files = {}


def sub(path, pattern, replacement, count=1):
    text = files.get(path) or Path(path).read_text(encoding="utf-8")
    text, n = re.subn(pattern, replacement, text, count=count)
    if not n:
        sys.exit(f"{path}: pattern not found ({pattern}); nothing changed")
    files[path] = text


if re.search(r"\bOakPlanks,\s*//\s*OAK_PLANKS", Path("src/Chunk.hpp").read_text(encoding="utf-8")):
    sys.exit("already applied")

# the new block goes at the END of the enum, so saved worlds keep their ids
text = Path("src/Chunk.hpp").read_text(encoding="utf-8")
start = text.index("enum class Block ")
end = text.index("\n};", start)
body = text[start:end].rstrip()
last_line = body.rsplit("\n", 1)[1]
if "," not in last_line.split("//")[0].rstrip()[-1:]:
    code, sep, comment = last_line.partition("//")
    body = body.rsplit("\n", 1)[0] + "\n" + code.rstrip() + "," + (" //" + comment if sep else "")
files["src/Chunk.hpp"] = text[:start] + body + "\n    OakPlanks, // OAK_PLANKS" + text[end:]
sub("src/Chunk.hpp", r"(BlockCount =\s*static_cast<std::size_t>\(Block::)\w+", r"\g<1>OakPlanks")

# texture (the tile already exists)
sub("src/Chunk.cpp", r"([ \t]*)(if \(isExtraPlanksBlock\(block\)\) \{)",
    r"\1if (block == Block::OakPlanks) // OAK_PLANKS\n\1    return TextureTile::OakPlanks;\n\1\2")

# the Wooden Planks item places it and is shown as it
sub("src/Inventory.hpp", r"(inline Block planksBlockOf\(CraftItem item\) \{\n)",
    r"\1    if (item == CraftItem::WoodenPlanks) // OAK_PLANKS\n        return Block::OakPlanks;\n")
sub("src/BlockInteraction.cpp", r"(\} else if \(stack\.craftItem == CraftItem::BirchPlanks\) \{)",
    r"} else if (stack.craftItem == CraftItem::WoodenPlanks) { // OAK_PLANKS\n"
    r"            placementBlock = Block::OakPlanks;\n        \1")
sub("src/HandRenderer.hpp", r"(CraftItem::WoodenPlanks\)\s*return Block::)Wood\b", r"\1OakPlanks")

# breaking it gives the Wooden Planks item, so it stacks and crafts as before
sub("src/BlockInteraction.cpp", r"(\n    \} else if \(flowerPotDrop\) \{)",
    "\n    } else if (actual == Block::OakPlanks) { // OAK_PLANKS\n"
    "        if (!droppedItems.spawnCraftStack(CraftItem::WoodenPlanks, 1, dropPosition)) {\n"
    "            if (dropsApple)\n                droppedItems.removeLast();\n"
    "            return false;\n        }\\1")

# behaves like the other planks: burns, fuel, tools, sound, name
for path in ["src/BlockInteraction.cpp", "src/Furnace.cpp", "src/main.cpp", "src/Tools.cpp"]:
    sub(path, r"\b([\w.]+) == Block::BirchPlanks(?=\s*(\|\||\)))",
        r"(\1 == Block::BirchPlanks || \1 == Block::OakPlanks)", count=0)
for path in ["src/Tools.cpp", "src/SoundManager.cpp"]:
    sub(path, r"([ \t]*)case Block::BirchPlanks:", r"\1case Block::OakPlanks: // OAK_PLANKS\n\g<0>",
        count=0)
sub("src/Inventory.cpp", r"(\|\| \(type >= Block::BirchPlanks)", r"|| type == Block::OakPlanks\n           \1")
sub("src/Inventory.cpp", r"([ \t]*)case Block::BirchPlanks:\n",
    r'\1case Block::OakPlanks:\n\1    return "Oak Planks";\n\g<0>')

# the built-in village too
if Path("src/VillageStructure.cpp").exists():
    village = Path("src/VillageStructure.cpp").read_text(encoding="utf-8")
    files["src/VillageStructure.cpp"] = village.replace("Block::SprucePlanks", "Block::OakPlanks")

for path, text in files.items():
    Path(path).write_text(text, encoding="utf-8")
print("Oak Planks added:", ", ".join(files))
