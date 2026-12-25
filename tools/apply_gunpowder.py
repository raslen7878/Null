#!/usr/bin/env python3
"""Adds the Gunpowder item to the project (enum, name, texture tile, atlas).

Usage (from the project root, or from tools/):
    python3 tools/apply_gunpowder.py

What it does:
  1. Inventory.hpp        -> CraftItem::Gunpowder = 25, Count = 26, validity range
  2. Inventory.cpp        -> display name "Gunpowder"
  3. TextureAtlas.hpp     -> UiTextureTile::Gunpowder
  4. DroppedItems.cpp     -> craftItemTile() so it can be drawn as a dropped item
  5. TextureAtlasLayout.hpp -> UiRows 6 -> 7 (the UI atlas had exactly 36 tiles, full)
  6. generate_atlas.py    -> UI_ROWS 7, new tile items/gunpowder.png (centred)
  7. Re-runs generate_atlas.py to rebuild ui_atlas.png
  8. Prints every other place that may need a look (switches, tests, ...)

Nothing is written unless ALL patches match. Backups: <file>.before_gunpowder
The script is safe to run twice.
"""

import re
import subprocess
import sys
from pathlib import Path

TAG = "before_gunpowder"


def find_root():
    here = Path(__file__).resolve().parent
    for candidate in (Path.cwd(), here, here.parent):
        if (candidate / "src" / "Inventory.hpp").exists():
            return candidate
    sys.exit("ERROR: cannot find src/Inventory.hpp. Run this from the project root.")


def replace_once(text, old, new, label, errors):
    count = text.count(old)
    if count != 1:
        errors.append(f"{label}: expected exactly 1 match, found {count}")
        return text
    return text.replace(old, new)


def find_generate_atlas(root):
    found = []
    for path in root.rglob("generate_atlas.py"):
        parts = {p.lower() for p in path.parts}
        if any("build" in p for p in parts) or ".git" in parts:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        if "UI_TILES" in text and "items/flint_and_steel.png" in text:
            found.append(path)
    if not found:
        return None
    for path in found:  # the main atlas script lives next to the textures
        if path.parent.name == "textures":
            return path
    return found[0]


def main():
    root = find_root()
    src = root / "src"
    errors = []
    pending = {}  # path -> new text

    def load(path):
        if not path.exists():
            errors.append(f"missing file: {path}")
            return None
        return path.read_text(encoding="utf-8")

    # 1. Inventory.hpp -------------------------------------------------------
    path = src / "Inventory.hpp"
    text = load(path)
    if text is not None:
        if "Gunpowder" in text:
            print("skip  Inventory.hpp (already patched)")
        else:
            text = replace_once(text, "    FlintAndSteel = 24,\n    Count = 25\n",
                                "    FlintAndSteel = 24,\n    Gunpowder = 25,\n    Count = 26\n",
                                "Inventory.hpp enum", errors)
            text = replace_once(text, "&& item <= CraftItem::FlintAndSteel;",
                                "&& item <= CraftItem::Gunpowder;",
                                "Inventory.hpp isValidCraftItem", errors)
            pending[path] = text

    # 2. Inventory.cpp -------------------------------------------------------
    path = src / "Inventory.cpp"
    text = load(path)
    if text is not None:
        if "Gunpowder" in text:
            print("skip  Inventory.cpp (already patched)")
        else:
            anchor = '    case CraftItem::FlintAndSteel: return "Flint and Steel";\n'
            text = replace_once(text, anchor,
                                anchor + '    case CraftItem::Gunpowder: return "Gunpowder";\n',
                                "Inventory.cpp display name", errors)
            pending[path] = text

    # 3. TextureAtlas.hpp ----------------------------------------------------
    path = src / "TextureAtlas.hpp"
    text = load(path)
    if text is not None:
        if "Gunpowder" in text:
            print("skip  TextureAtlas.hpp (already patched)")
        else:
            text = replace_once(text, "    FlintAndSteel,\n};",
                                "    FlintAndSteel,\n    Gunpowder,\n};",
                                "TextureAtlas.hpp enum", errors)
            pending[path] = text

    # 4. DroppedItems.cpp ----------------------------------------------------
    path = src / "DroppedItems.cpp"
    text = load(path)
    if text is not None:
        if "Gunpowder" in text:
            print("skip  DroppedItems.cpp (already patched)")
        else:
            anchor = ("    case CraftItem::FlintAndSteel: "
                      "return static_cast<int>(UiTextureTile::FlintAndSteel);\n")
            text = replace_once(
                text, anchor,
                anchor + "    case CraftItem::Gunpowder: "
                         "return static_cast<int>(UiTextureTile::Gunpowder);\n",
                "DroppedItems.cpp craftItemTile", errors)
            pending[path] = text

    # 5. TextureAtlasLayout.hpp ---------------------------------------------
    path = src / "TextureAtlasLayout.hpp"
    text = load(path)
    if text is not None:
        if "constexpr int UiRows = 7;" in text:
            print("skip  TextureAtlasLayout.hpp (already patched)")
        else:
            text = replace_once(text, "constexpr int UiRows = 6;",
                                "constexpr int UiRows = 7;",
                                "TextureAtlasLayout.hpp UiRows", errors)
            pending[path] = text

    # 6. generate_atlas.py ---------------------------------------------------
    generator = find_generate_atlas(root)
    if generator is None:
        errors.append("generate_atlas.py (the one with UI_TILES) not found")
    else:
        text = load(generator)
        if text is not None:
            if "items/gunpowder.png" in text:
                print(f"skip  {generator.relative_to(root)} (already patched)")
            else:
                text = replace_once(text, "UI_ROWS = 6", "UI_ROWS = 7",
                                    "generate_atlas.py UI_ROWS", errors)
                text = replace_once(
                    text,
                    '    ("items/flint_and_steel.png", "Flint and steel"),\n)',
                    '    ("items/flint_and_steel.png", "Flint and steel"),\n'
                    '    ("items/gunpowder.png", "Gunpowder"),\n)',
                    "generate_atlas.py UI_TILES", errors)
                text = replace_once(
                    text,
                    '    "items/flint_and_steel.png",\n}',
                    '    "items/flint_and_steel.png",\n    "items/gunpowder.png",\n}',
                    "generate_atlas.py CENTERED_UI_TILES", errors)
                pending[generator] = text

    if errors:
        print("\nNOTHING WAS WRITTEN. Problems:")
        for error in errors:
            print("  -", error)
        print("\nSend me this output and I will fix the script.")
        sys.exit(1)

    # Write everything (with backups) -----------------------------------------
    for path, text in pending.items():
        backup = path.with_name(path.name + "." + TAG)
        if not backup.exists():
            backup.write_bytes(path.read_bytes())
        path.write_text(text, encoding="utf-8")
        print(f"patched {path.relative_to(root)}")

    # 7. Rebuild the UI atlas ----------------------------------------------------
    if generator is not None:
        print(f"\nRegenerating atlas with {generator.relative_to(root)} ...")
        result = subprocess.run([sys.executable, generator.name], cwd=generator.parent,
                                capture_output=True, text=True)
        tail = (result.stdout + result.stderr).strip().splitlines()[-6:]
        print("\n".join("  " + line for line in tail))
        if result.returncode != 0:
            print("WARNING: atlas generation failed (see above). Fix it, then run "
                  f"`python3 {generator.name}` manually.")

    # 8. Report other places worth checking -----------------------------------------
    print("\n=== Other places that mention related items (for review) ===")
    pattern = re.compile(r"CraftItem::FlintAndSteel|UiTextureTile::FlintAndSteel"
                         r"|UiRows|UI_ROWS|ui_atlas|CraftItem::Count")
    skip_names = (".before_", ".bak", "backup", ".zip", ".pyc")
    shown = 0
    for folder in ("src", "nether", "end", "tests"):
        base = root / folder
        if not base.exists():
            continue
        for path in sorted(base.rglob("*")):
            if (not path.is_file() or any(s in path.name for s in skip_names)
                    or path.suffix not in (".cpp", ".hpp", ".py")):
                continue
            try:
                lines = path.read_text(encoding="utf-8").splitlines()
            except (OSError, UnicodeDecodeError):
                continue
            for number, line in enumerate(lines, 1):
                if pattern.search(line) and shown < 120:
                    print(f"{path.relative_to(root)}:{number}: {line.strip()}")
                    shown += 1

    print("\n=== Where the Zombie drops Rotten Flesh (to copy for the Creeper) ===")
    for path in sorted(src.rglob("*.cpp")):
        if any(s in path.name for s in skip_names):
            continue
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError):
            continue
        for number, line in enumerate(lines, 1):
            if "RottenFlesh" in line and path.name not in ("Inventory.cpp", "DroppedItems.cpp"):
                print(f"{path.relative_to(root)}:{number}: {line.strip()}")

    print("\nDone. Rebuild the project (cmake --build ...). "
          "The creeper drop itself comes in the next step.")


if __name__ == "__main__":
    main()
