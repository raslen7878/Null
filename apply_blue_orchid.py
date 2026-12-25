#!/usr/bin/env python3
"""BLUE_ORCHID: adds the Blue Orchid flower (texture assets/textures/plants/blue_orchid.png).

 * a new Block (BlueOrchid) and TextureTile, both appended at the END of their enums (saved
   worlds keep their block ids) and at the end of the block tile list in generate_atlas.py
 * drawn like the other flowers (no collision, breaks with one hit, drops itself, can be
   placed, grass step sound, inventory name "Blue Orchid")
 * grows in swamps on grass (about 4% of the grass cells; swamp floor otherwise unchanged)

Files: Chunk.hpp, Chunk.cpp, Inventory.cpp, BlockInteraction.cpp, SoundManager.cpp, World.cpp,
assets/textures/generate_atlas.py (and TextureAtlasLayout.hpp only if the atlas needs one more row).
After applying: python3 assets/textures/generate_atlas.py   (rebuilds atlas.png), then rebuild.
Marker BLUE_ORCHID, backups <file>.before_blue_orchid. Run from the project root; --dry-run only checks.
"""
import math
import re
import sys
from pathlib import Path

MARK = "BLUE_ORCHID"
SKIP = {"build", ".git"}


PREFERRED = {
    "generate_atlas.py": ["assets/textures/generate_atlas.py"],
    "TextureAtlasLayout.hpp": ["src/TextureAtlasLayout.hpp"],
}


def find(root, name):
    for rel in PREFERRED.get(name, []) + ["src/" + name]:
        if (root / rel).exists():
            return root / rel
    hits = [h for h in root.rglob(name) if not (set(h.parts) & SKIP)]
    if len(hits) != 1:
        raise ValueError(f"{name}: {len(hits)} candidates found ("
                         + ", ".join(str(h.relative_to(root)) for h in hits[:6]) + ")")
    return hits[0]


def once(t, anchor, label):
    n = t.count(anchor)
    if n != 1:
        raise ValueError(f"{label}: anchor found {n} times (expected 1): {anchor.strip()[:70]!r}")


def append_enumerator(text, header, name, label):
    """Append `name` as the last enumerator of the enum that starts with `header`."""
    found = list(re.finditer(header, text))
    if len(found) != 1:
        raise ValueError(f"{label}: enum header not found exactly once")
    start = found[0].start()
    end = text.find("\n};", start)
    if end < 0:
        raise ValueError(f"{label}: end of enum not found")
    lines = text[start:end].split("\n")
    skipped_macro = False
    for i in range(len(lines) - 1, 0, -1):
        if lines[i].strip().startswith("#"):
            skipped_macro = True   # e.g. "#undef MACRO": the macros already end with commas
            continue
        if skipped_macro:
            return (text[:start] + "\n".join(lines).rstrip("\n")
                    + f"\n    // {MARK}: appended so saved block ids stay stable.\n    {name}\n"
                    + text[end:])
        code, sep, comment = lines[i].partition("//")
        if code.strip() and not code.strip().startswith("/*") and not code.strip().endswith("*/"):
            code = code.rstrip()
            if not code.endswith(","):
                code += ","
            lines[i] = code + (("  //" + comment) if sep else "")
            lines.insert(i + 1, f"    // {MARK}: appended so saved block ids stay stable.")
            lines.insert(i + 2, f"    {name}")
            return text[:start] + "\n".join(lines) + text[end:]
    raise ValueError(f"{label}: no enumerator found")


def t_chunk_hpp(t):
    t = append_enumerator(t, r"enum class Block\s*(?::\s*[\w:]+\s*)?\{", "BlueOrchid", "Block enum")
    t = append_enumerator(t, r"enum class TextureTile\s*(?::\s*[\w:]+\s*)?\{", "BlueOrchid", "TextureTile enum")
    a = "    return (block >= Block::ShortGrass && block <= Block::Allium)\n"
    once(t, a, "isPlantBlock")
    t = t.replace(a, a + f"        || block == Block::BlueOrchid   // {MARK}\n", 1)
    # BlockCount must include the new last block (if the file defines it that way).
    m = re.search(r"(BlockCount\s*=\s*static_cast<std::size_t>\(Block::)(\w+)(\)\s*\+\s*1)", t)
    if m:
        t = t[:m.start(2)] + "BlueOrchid" + t[m.end(2):]
    return t


def t_chunk_cpp(t):
    a = "    if (block == Block::Cornflower) return TextureTile::Cornflower;\n"
    once(t, a, "tile lookup")
    return t.replace(a, a + f"    if (block == Block::BlueOrchid) return TextureTile::BlueOrchid;   // {MARK}\n", 1)


def t_inventory(t):
    a = '    case Block::Cornflower: return "Cornflower";\n'
    b = "        || type == Block::Ice\n"
    once(t, a, "block name")
    once(t, b, "inventory type list")
    t = t.replace(a, a + f'    case Block::BlueOrchid: return "Blue Orchid";   // {MARK}\n', 1)
    return t.replace(b, b + f"        || type == Block::BlueOrchid   // {MARK}\n", 1)


def t_interaction(t):
    a = "    case Block::Allium: case Block::LilyOfTheValley: case Block::Bush:\n"
    once(t, a, "plantDrop")
    return t.replace(a, a + f"    case Block::BlueOrchid:   // {MARK}\n", 1)


def t_sound(t):
    a = "    case Block::Cornflower:\n"
    once(t, a, "grass sound")
    return t.replace(a, a + f"    case Block::BlueOrchid:   // {MARK}\n", 1)


def t_world(t):
    a = "            // Flowers grow in clusters of a single kind.\n"
    once(t, a, "flower placement")
    code = (f"            // {MARK}: swamps grow blue orchids on their grass.\n"
            "            if (column.biome == BiomeType::Swamp\n"
            "                && coordinateRandom(seed, worldX, worldZ, 262) < 0.04f) {\n"
            "                chunk.set(localX, y, localZ, Block::BlueOrchid);\n"
            "                continue;\n"
            "            }\n\n")
    return t.replace(a, code + a, 1)


TILE_LINE = '    ("plants/blue_orchid.png", "Blue orchid"),   # BLUE_ORCHID\n'


def t_atlas(t):
    m = re.search(r"^BLOCK_TILES = \(\n(.*?)^\)", t, re.S | re.M)
    if not m:
        raise ValueError("BLOCK_TILES tuple not found")
    body = m.group(1)
    count = len(re.findall(r'^\s*\("', body, re.M)) + 1
    t = t[:m.end(1)] + TILE_LINE + t[m.end(1):]
    return t, count


def main():
    root = Path.cwd()
    dry = "--dry-run" in sys.argv
    if not (root / "assets/textures/plants/blue_orchid.png").exists():
        sys.exit(f"{MARK}: nothing changed. assets/textures/plants/blue_orchid.png not found "
                 "(run from the project root).")
    plan = []
    try:
        specs = [("Chunk.hpp", t_chunk_hpp), ("Chunk.cpp", t_chunk_cpp),
                 ("Inventory.cpp", t_inventory), ("BlockInteraction.cpp", t_interaction),
                 ("SoundManager.cpp", t_sound), ("World.cpp", t_world)]
        for name, fn in specs:
            path = find(root, name)
            old = path.read_text(encoding="utf-8")
            if MARK in old:
                print(f"  {path.relative_to(root)}: already patched")
                continue
            try:
                plan.append((path, old, fn(old)))
            except ValueError as error:
                raise ValueError(f"{name}: {error}")
        atlas = find(root, "generate_atlas.py")
        old = atlas.read_text(encoding="utf-8")
        if MARK not in old:
            try:
                new, count = t_atlas(old)
            except ValueError as error:
                raise ValueError(f"generate_atlas.py: {error}")
            rows_needed = math.ceil(count / 6)
            m = re.search(r"^BLOCK_ROWS = (\d+)", new, re.M)
            if not m:
                raise ValueError("generate_atlas.py: BLOCK_ROWS not found")
            if rows_needed > int(m.group(1)):
                layout = find(root, "TextureAtlasLayout.hpp")
                lold = layout.read_text(encoding="utf-8")
                pat = r"constexpr int BlockRows = (\d+);"
                lm = re.search(pat, lold)
                if not lm or int(lm.group(1)) != int(m.group(1)):
                    raise ValueError("BlockRows in TextureAtlasLayout.hpp and BLOCK_ROWS differ; "
                                     "fix them first")
                new = new.replace(m.group(0), f"BLOCK_ROWS = {rows_needed}", 1)
                plan.append((layout, lold, re.sub(
                    pat, f"constexpr int BlockRows = {rows_needed};   // {MARK}", lold, count=1)))
            plan.append((atlas, old, new))
        else:
            print(f"  {atlas.relative_to(root)}: already patched")
    except ValueError as error:
        sys.exit(f"{MARK}: nothing changed. {error}\nThe file was edited? Send it to me.")
    if dry:
        print(f"{MARK}: dry run OK - {len(plan)} file(s) would be patched.")
        return
    for path, old, new in plan:
        backup = path.with_name(path.name + ".before_blue_orchid")
        if not backup.exists():
            backup.write_text(old, encoding="utf-8")
        path.write_text(new, encoding="utf-8")
        print(f"  {path.relative_to(root)}: patched")
    print(f"{MARK}: done. Now: python3 assets/textures/generate_atlas.py  then  cmake --build build")


main()
