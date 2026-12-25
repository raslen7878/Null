#!/usr/bin/env python3
"""apply_items1.py - batch 1 (written against your CURRENT sources).

Adds the two things that were still missing from the first batch:
  * Leather  : CraftItem::Leather (id 26), dropped by cows (0-2), icon in the UI atlas
  * Shears   : ToolType::Shears (238 uses), recipe  _I / I_  (2 iron ingots), icon
It also gives Gunpowder an inventory / hand icon (it had none).
(Apples, wheat seeds, flint from gravel, flint and steel, shield, bed, wool already exist.)

Run from the project root (the folder that contains src/ and assets/):
    python3 apply_items1.py --dry-run   # check every anchor, change nothing
    python3 apply_items1.py             # patch + regenerate assets/textures/ui_atlas.png

Each edited file is copied to <name>.before_items1 first. Nothing is written unless ALL
anchors are found. Running it twice is safe.
"""
import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

TAG = "before_items1"


class Edit:
    def __init__(self, label, find, replace, marker, regex=False, count=1):
        self.label, self.find, self.replace = label, find, replace
        self.marker, self.regex, self.count = marker, regex, count


def lit(label, find, replace, marker, count=1):
    return Edit(label, find, replace, marker, False, count)


def rx(label, pattern, replace, marker, count=1):
    return Edit(label, pattern, replace, marker, True, count)  # "@@" = matched text


EDITS = {
    "src/Inventory.hpp": [
        rx("CraftItem enum", r"Gunpowder = 25,\s*Count = 26\s*\};",
           "Gunpowder = 25,\n    Leather = 26,\n    Count = 27\n};", "Leather = 26,"),
        lit("isValidCraftItem", "&& item <= CraftItem::Gunpowder;",
            "&& item <= CraftItem::Leather;", "item <= CraftItem::Leather"),
    ],
    "src/Inventory.cpp": [
        lit("display name", 'case CraftItem::Gunpowder: return "Gunpowder";',
            'case CraftItem::Gunpowder: return "Gunpowder";\n'
            '    case CraftItem::Leather: return "Leather";',
            'return "Leather"'),
    ],
    "src/Tools.hpp": [
        rx("ToolType enum", r"DiamondSword = 10\s*\n\};",
           "DiamondSword = 10,\n    Shears = 11\n};", "Shears = 11"),
    ],
    "src/Tools.cpp": [
        lit("definitions size", "std::array<ToolDefinition, 10>",
            "std::array<ToolDefinition, 11>", "std::array<ToolDefinition, 11>"),
        rx("definition entry",
           r'\{ToolType::DiamondSword, "Diamond Sword", 1561, 1\.0f, BlockCategory::Weapon\}\s*\n\}\};',
           '{ToolType::DiamondSword, "Diamond Sword", 1561, 1.0f, BlockCategory::Weapon},\n'
           '    {ToolType::Shears, "Shears", 238, 1.0f, BlockCategory::Weapon}\n}};',
           '"Shears", 238'),
        rx("cooldown", r"case ToolType::None:\s*return 0\.50f;",
           "case ToolType::Shears:\n    case ToolType::None:\n        return 0.50f;",
           "Shears:\n    case ToolType::None:\n        return 0.50f"),
        rx("knockback", r"case ToolType::None:\s*return 3\.0f;",
           "case ToolType::Shears:\n    case ToolType::None:\n        return 3.0f;",
           "Shears:\n    case ToolType::None:\n        return 3.0f"),
    ],
    "src/TextureAtlas.hpp": [
        rx("UiTextureTile", r"Gunpowder,\s*\n\};",
           "Gunpowder,\n    Leather,\n    Shears,\n};", "    Leather,\n    Shears,"),
    ],
    "assets/textures/generate_atlas.py": [
        rx("UI_TILES", r'\("items/gunpowder\.png", "Gunpowder"\),\s*\n\)',
           '("items/gunpowder.png", "Gunpowder"),\n'
           '    ("items/leather.png", "Leather"),\n'
           '    ("items/shears.png", "Shears"),\n)',
           '("items/shears.png", "Shears")'),
        rx("CENTERED_UI_TILES", r'"items/gunpowder\.png",\s*\n\}',
           '"items/gunpowder.png",\n    "items/leather.png", "items/shears.png",\n}',
           '"items/leather.png", "items/shears.png",\n}'),
    ],
    "src/DroppedItems.cpp": [
        lit("tile for leather",
            "case CraftItem::Gunpowder: return static_cast<int>(UiTextureTile::Gunpowder);",
            "case CraftItem::Gunpowder: return static_cast<int>(UiTextureTile::Gunpowder);\n"
            "    case CraftItem::Leather: return static_cast<int>(UiTextureTile::Leather);",
            "UiTextureTile::Leather);"),
    ],
    "src/HandRenderer.hpp": [
        lit("shears tile",
            "case ToolType::DiamondSword: return static_cast<int>(UiTextureTile::DiamondSword);",
            "case ToolType::DiamondSword: return static_cast<int>(UiTextureTile::DiamondSword);\n"
            "            case ToolType::Shears: return static_cast<int>(UiTextureTile::Shears);",
            "UiTextureTile::Shears);"),
        lit("leather + gunpowder tiles",
            "case CraftItem::FlintAndSteel: return static_cast<int>(UiTextureTile::FlintAndSteel);\n"
            "            case CraftItem::Count: return -1;",
            "case CraftItem::FlintAndSteel: return static_cast<int>(UiTextureTile::FlintAndSteel);\n"
            "            case CraftItem::Gunpowder: return static_cast<int>(UiTextureTile::Gunpowder);\n"
            "            case CraftItem::Leather: return static_cast<int>(UiTextureTile::Leather);\n"
            "            case CraftItem::Count: return -1;",
            "UiTextureTile::Leather);"),
    ],
    "src/InventoryUI.cpp": [
        rx("tool icon",
           r"case ToolType::DiamondSword:\s*tile = UiTextureTile::DiamondSword;\s*break;",
           "@@\n    case ToolType::Shears: tile = UiTextureTile::Shears; break;",
           "tile = UiTextureTile::Shears"),
        lit("icon condition", "|| item == CraftItem::FlintAndSteel) {",
            "|| item == CraftItem::FlintAndSteel\n"
            "           || item == CraftItem::Gunpowder\n"
            "           || item == CraftItem::Leather) {",
            "|| item == CraftItem::Leather) {"),
        lit("icon tile choice",
            ": item == CraftItem::FlintAndSteel ? UiTextureTile::FlintAndSteel",
            ": item == CraftItem::FlintAndSteel ? UiTextureTile::FlintAndSteel\n"
            "        : item == CraftItem::Gunpowder ? UiTextureTile::Gunpowder\n"
            "        : item == CraftItem::Leather ? UiTextureTile::Leather",
            "? UiTextureTile::Leather"),
    ],
    "src/Crafting.hpp": [
        rx("recipe id", r"FlintAndSteel,\s*Count\s*\};",
           "FlintAndSteel,\nShears,\nCount\n};", "FlintAndSteel,\nShears,"),
    ],
    "src/Crafting.cpp": [
        rx("recipe", r"CraftItem::FlintAndSteel, ToolType::None, 1\}\s*\n\}\};",
           "CraftItem::FlintAndSteel, ToolType::None, 1},\n"
           '    {CraftRecipeId::Shears, "Shears",\n'
           "     {Block::Air, CraftItem::IronIngot, 2}, {}, CraftItem::None, ToolType::Shears, 1}\n"
           "}};", 'CraftRecipeId::Shears, "Shears"'),
        rx("pattern", r"\{RawIronItem, \{\}, \{\}, FlintItem\}\}\s*\n\}\};",
           "{RawIronItem, {}, {}, FlintItem}},\n"
           "    // Shears: _I / I_\n"
           "    {2, 2, false, true,\n"
           "     {{}, RawIronItem, RawIronItem, {}}}\n"
           "}};", "// Shears: _I / I_"),
    ],
    "src/RecipeBook.cpp": [
        rx("tab", r"case CraftRecipeId::FlintAndSteel:\s*return RecipeTab::Tools;",
           "case CraftRecipeId::FlintAndSteel:\n    case CraftRecipeId::Shears:\n"
           "        return RecipeTab::Tools;", "case CraftRecipeId::Shears:"),
    ],
    "src/entities/mobs/passive/cow/Cow.cpp": [
        rx("leather drop",
           r"pendingDrops\.push_back\(\{Block::Air, count, ToolType::None, 0, CraftItem::RawBeef\}\);",
           "@@\n"
           "        const int leather = std::uniform_int_distribution<int>(0, 2)(lootRandom);\n"
           "        if (leather > 0) {\n"
           "            pendingDrops.push_back(\n"
           "                {Block::Air, leather, ToolType::None, 0, CraftItem::Leather});\n"
           "        }", "CraftItem::Leather"),
    ],
}

# Tokens that other files might switch over; reported so you can check them.
REVIEW_TOKENS = ("CraftItem::Gunpowder", "ToolType::DiamondSword", "CraftItem::Count")


def apply_edit(text, edit):
    if edit.marker in text:
        return text, "skipped"
    if edit.regex:
        if len(re.findall(edit.find, text)) != edit.count:
            return text, "missing"
        return re.sub(edit.find, lambda m: edit.replace.replace("@@", m.group(0)), text), "applied"
    if text.count(edit.find) != edit.count:
        return text, "missing"
    return text.replace(edit.find, edit.replace), "applied"


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--no-atlas", action="store_true")
    args = parser.parse_args()
    root = args.root.resolve()

    new_contents, problems = {}, []
    print("Checking anchors...")
    for relative, edits in EDITS.items():
        path = root / relative
        if not path.exists():
            problems.append(f"{relative}: file not found")
            continue
        text = original = path.read_text(encoding="utf-8")
        for edit in edits:
            text, status = apply_edit(text, edit)
            print(f"  {status:8} {relative}: {edit.label}")
            if status == "missing":
                problems.append(f"{relative}: anchor '{edit.label}' not found "
                                "(or found a different number of times)")
        if text != original:
            new_contents[path] = text

    for tex in ("items/leather.png", "items/shears.png"):
        if not (root / "assets/textures" / tex).exists():
            problems.append(f"assets/textures/{tex}: texture missing")

    if problems:
        print("\nNOTHING WAS CHANGED. Problems:")
        for p in problems:
            print("  - " + p)
        print("\nSend me the files named above (current version) and I will fix the anchors.")
        return 1

    if args.dry_run:
        print(f"\nDry run OK: {len(new_contents)} file(s) would be changed.")
        return 0

    for path, text in new_contents.items():
        backup = path.with_name(path.name + "." + TAG)
        if not backup.exists():
            shutil.copy2(path, backup)
        path.write_text(text, encoding="utf-8")
        print(f"  wrote {path.relative_to(root)}")

    textures = root / "assets" / "textures"
    if not args.no_atlas:
        for name in ("ui_atlas.png", "atlas.png"):
            atlas = textures / name
            backup = atlas.with_name(name + "." + TAG)
            if atlas.exists() and not backup.exists():
                shutil.copy2(atlas, backup)
        print("Regenerating atlases...")
        if subprocess.run([sys.executable, "generate_atlas.py"], cwd=textures).returncode != 0:
            print("generate_atlas.py failed (message above). C++ edits are already applied.")
            return 1

    edited = {str(p.relative_to(root)) for p in new_contents}
    print("\nOther files that mention these enums (check them if the build warns about "
          "an unhandled enum value):")
    for path in sorted((root / "src").rglob("*")):
        if path.suffix not in (".cpp", ".hpp") or ".before_" in path.name:
            continue
        rel = str(path.relative_to(root))
        if rel in edited or rel in EDITS:
            continue
        try:
            body = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        hits = [t for t in REVIEW_TOKENS if t in body]
        if hits:
            print(f"  {rel}: {', '.join(hits)}")

    print("\nDone. Rebuild:  cmake --build build")
    print("Test: craft Shears (iron ingot top-right + bottom-left); kill a cow for leather.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
