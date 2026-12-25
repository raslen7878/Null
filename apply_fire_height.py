#!/usr/bin/env python3
"""apply_fire_height.py - make the fire taller.  Needs apply_fire.py.

The fire is two crossed quads like a plant; this gives it its own height
(default 1.35 cells instead of 1.0). Other plants are not touched.
Run it again with another --height to change the size later:
    python3 apply_fire_height.py                 # 1.35
    python3 apply_fire_height.py --height 1.6    # taller
    python3 apply_fire_height.py --height 1.0    # original size
    python3 apply_fire_height.py --dry-run
Backups: <name>.before_fire_height.  Nothing is written unless ALL anchors are found.
"""
import argparse
import re
import shutil
import sys
from pathlib import Path

TAG = "before_fire_height"
CONSTANT = re.compile(r"static constexpr float FireHeight = [0-9.]+f;")


class Edit:
    def __init__(self, label, find, replace, marker, regex=False):
        self.label, self.find, self.replace = label, find, replace
        self.marker, self.regex = marker, regex


def edits_for(height):
    value = f"{height:g}"
    if "." not in value:
        value += ".0"
    return {
        "src/Chunk.hpp": [
            Edit("FireHeight constant", "static constexpr float BedHeight = 9.0f / 16.0f;",
                 "static constexpr float BedHeight = 9.0f / 16.0f;\n"
                 f"    static constexpr float FireHeight = {value}f;   // FIRE: cells tall",
                 "static constexpr float FireHeight ="),
            Edit("addPlant declaration", "TextureTile tile, float light, const float* tint);",
                 "TextureTile tile, float light, const float* tint,\n"
                 "                         float height = 1.0f);", "float height = 1.0f);"),
            Edit("fire passes its height",
                 r"columnSkyLight\[static_cast<std::size_t>\(y\)\]\),\s*\n\s*tint\);",
                 "columnSkyLight[static_cast<std::size_t>(y)]),\n"
                 "                                 tint, block == Block::Fire ? FireHeight : 1.0f);",
                 "tint, block == Block::Fire ? FireHeight : 1.0f);", True),
        ],
        "src/Chunk.cpp": [
            Edit("addPlant definition", "TextureTile tile, float light, const float* tint) {",
                 "TextureTile tile, float light, const float* tint,\n"
                 "                     float height) {", "float height) {\n    std::uint32_t hash"),
            Edit("quad height",
                 r"\{baseX \+ d\[0\], baseY \+ 1\.0f, baseZ \+ d\[1\]\},\s*\n\s*\{baseX \+ d\[2\], baseY \+ 1\.0f, baseZ \+ d\[3\]\}",
                 "{baseX + d[0], baseY + height, baseZ + d[1]},\n"
                 "            {baseX + d[2], baseY + height, baseZ + d[3]}",
                 "baseY + height, baseZ + d[1]}", True),
        ],
    }


def apply_edit(text, edit):
    if edit.marker in text:
        return text, "skipped"
    if edit.regex:
        if len(re.findall(edit.find, text)) != 1:
            return text, "missing"
        return re.sub(edit.find, lambda m: edit.replace.replace("@@", m.group(0)), text), "applied"
    if text.count(edit.find) != 1:
        return text, "missing"
    return text.replace(edit.find, edit.replace), "applied"


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--height", type=float, default=1.35,
                        help="fire height in cells (default 1.35, range 0.5 - 3)")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if not 0.5 <= args.height <= 3.0:
        print("--height must be between 0.5 and 3.0")
        return 1
    root = args.root.resolve()
    value = f"{args.height:g}" + ("" if "." in f"{args.height:g}" else ".0")

    new_contents, problems = {}, []
    chunk = root / "src/Chunk.hpp"
    if chunk.exists() and "Block::Fire" not in chunk.read_text(encoding="utf-8"):
        problems.append("src/Chunk.hpp has no Fire block - run apply_fire.py first")
    print("Checking anchors...")
    for relative, edits in edits_for(args.height).items():
        path = root / relative
        if not path.exists():
            problems.append(f"{relative}: file not found")
            continue
        text = original = path.read_text(encoding="utf-8")
        for edit in edits:
            text, status = apply_edit(text, edit)
            print(f"  {status:8} {relative}: {edit.label}")
            if status == "missing":
                problems.append(f"{relative}: anchor '{edit.label}' not found exactly once")
        if relative == "src/Chunk.hpp" and CONSTANT.search(text):
            text = CONSTANT.sub(f"static constexpr float FireHeight = {value}f;", text)
        if text != original:
            new_contents[path] = text

    if problems:
        print("\nNOTHING WAS CHANGED. Problems:")
        for p in problems:
            print("  - " + p)
        return 1
    if args.dry_run:
        print(f"\nDry run OK: {len(new_contents)} file(s) would change (height {value}).")
        return 0
    for path, text in new_contents.items():
        backup = path.with_name(path.name + "." + TAG)
        if not backup.exists():
            shutil.copy2(path, backup)
        path.write_text(text, encoding="utf-8")
        print(f"  wrote {path.relative_to(root)}")
    print(f"\nFire height is now {value}. Rebuild:  cmake --build build")
    return 0


if __name__ == "__main__":
    sys.exit(main())
