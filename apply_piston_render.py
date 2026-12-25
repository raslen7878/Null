#!/usr/bin/env python3
"""REDSTONE_PISTON_RENDER (part 2 of 3): textures for pistons (simple cube version).
 * Chunk.hpp: TextureTile gets PistonTopTexture(586), PistonTopStickyTexture, PistonBottomTexture,
   PistonInnerTexture, PistonSideTexture(590) appended at the END of the enum.
 * Chunk.cpp: textureForBlock gives piston bodies / heads a texture per face (front, back, sides).
   - body: front = piston_top (piston_top_sticky when sticky), back = piston_bottom, sides = piston_side;
     an extended body shows piston_inner on its front.
   - head: front = piston_top / piston_top_sticky, the rest piston_side.
 * TextureAtlas.cpp: the 5 pictures assets/textures/blocks/piston_*.png are patched into tiles 586..590.
 * TextureAtlasLayout.hpp BlockRows -> 99 and generate_atlas.py BLOCK_ROWS -> 99, tuples 586..590 added.
After it run:  python3 assets/textures/generate_atlas.py   (rebuilds atlas.png with the new rows), then cbuild.
Needs apply_piston_core.py applied first. Run from the project root. --dry-run supported.
Idempotent (marker REDSTONE_PISTON_RENDER). Backups: *.before_piston_render"""
import re
import sys
from pathlib import Path

MARK = "REDSTONE_PISTON_RENDER"
DRY = "--dry-run" in sys.argv
NEED_ROWS = 99
FILES = (("piston_top.png", "PistonTopTexture", "Piston top"),
         ("piston_top_sticky.png", "PistonTopStickyTexture", "Sticky piston top"),
         ("piston_bottom.png", "PistonBottomTexture", "Piston bottom"),
         ("piston_inner.png", "PistonInnerTexture", "Piston inner"),
         ("piston_side.png", "PistonSideTexture", "Piston side"))


def die(msg):
    sys.exit(f"{MARK}: nothing changed. {msg}")


def locate(name, folder=None):
    root = Path.cwd()
    hits = [h for h in root.rglob(name)
            if not any(p.startswith("build") for p in h.parts) and ".git" not in h.parts
            and ".before" not in h.name and "nether" not in h.parts
            and (folder is None or h.parent.name.lower() == folder)]
    if len(hits) != 1:
        die(f"{name}: {len(hits)} candidates (expected 1) - run from the project root.")
    return hits[0]


def rep(t, old, new, label):
    n = t.count(old)
    if n != 1:
        raise ValueError(f"{label}: anchor found {n} times (expected 1): {old.strip()[:80]!r}")
    return t.replace(old, new, 1)


def t_chunk_hpp(t):
    if "PistonState0" not in t:
        raise ValueError("apply_piston_core.py was not applied")
    names = ", ".join(n for _, n, _ in FILES)
    return rep(t, "    LightWeightedPressurePlateTexture, HeavyWeightedPressurePlateTexture\n};",
               "    LightWeightedPressurePlateTexture, HeavyWeightedPressurePlateTexture,\n"
               f"    // {MARK}: tiles 586..590\n    {names}\n}};", "Chunk.hpp TextureTile")


TEXTURE_FN = f'''    // {MARK}: pistons. Faces: 0 -x, 1 +x, 2 top, 3 bottom, 4 -z, 5 +z.
    if (redstone::isPiston(block) || redstone::isPistonHead(block)) {{
        static constexpr int frontFace[6] = {{3, 2, 4, 5, 0, 1}};   // facing: down, up, north, south, west, east
        const int front = frontFace[redstone::pistonFacing(block) % 6];
        const bool sticky = redstone::pistonSticky(block);
        if (face == front) {{
            if (redstone::pistonExtended(block)) return TextureTile::PistonInnerTexture;
            return sticky ? TextureTile::PistonTopStickyTexture : TextureTile::PistonTopTexture;
        }}
        if (redstone::isPiston(block) && face == (front ^ 1)) return TextureTile::PistonBottomTexture;
        return TextureTile::PistonSideTexture;
    }}
'''


def t_chunk_cpp(t):
    return rep(t, "TextureTile Chunk::textureForBlock(Block block, int face) {\n",
               "TextureTile Chunk::textureForBlock(Block block, int face) {\n" + TEXTURE_FN, "Chunk.cpp textureForBlock")


def t_atlas_cpp(t):
    entries = ",".join(f'{{{586 + i},"{f}"}}' for i, (f, _, _) in enumerate(FILES))
    block = (f"    {{   // {MARK}: piston textures, tiles 586..590\n"
             f"        static_assert(static_cast<int>(TextureTile::PistonTopTexture) == 586\n"
             f"                      && static_cast<int>(TextureTile::PistonSideTexture) == 590,\n"
             f'                      "Piston tile indices must match generate_atlas.py");\n'
             f"        static_assert(590 < TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,\n"
             f'                      "Piston textures exceed the block atlas");\n'
             f"        constexpr std::array<std::pair<int, const char*>, {len(FILES)}> pistonFiles{{{{\n"
             f"            {entries}\n"
             f"        }}}};\n"
             f"        for (const auto& entry : pistonFiles) {{\n"
             f"            LoadedImage tile;\n"
             f"            const auto path = directory / entry.second;\n"
             f"            if (!loadPngRgba(path.string(), tile)\n"
             f"                || !copyAtlasTile(atlas, tile, entry.first, TextureAtlasLayout::BlockTileSize,\n"
             f"                                  TextureAtlasLayout::BlockPadding,\n"
             f"                                  TextureAtlasLayout::BlockColumns)) {{\n"
             f"                std::cerr << \"Could not add block texture '\" << path << \"'\\n\";\n"
             f"            }}\n"
             f"        }}\n"
             f"    }}\n")
    return rep(t, "    return true;\n}\n\nbool patchUiAtlas(", block + "    return true;\n}\n\nbool patchUiAtlas(",
               "TextureAtlas.cpp patchBlockAtlas end")


def t_layout(t):
    m = re.search(r"constexpr int BlockRows = (\d+);", t)
    if not m:
        raise ValueError("TextureAtlasLayout.hpp: BlockRows not found")
    rows = max(int(m.group(1)), NEED_ROWS)
    return t[:m.start()] + f"constexpr int BlockRows = {rows};   // {MARK} (tiles through 590)" + t[m.end():]


def t_generator(t):
    rows = re.search(r"^BLOCK_ROWS = (\d+)", t, re.M)
    if not rows:
        raise ValueError("generate_atlas.py: BLOCK_ROWS not found")
    t = t[:rows.start()] + f"BLOCK_ROWS = {max(int(rows.group(1)), NEED_ROWS)}   # {MARK}" + t[rows.end():]
    lines = "".join(f'    ({586 + i}, "blocks/{f}", "{label}"),\n' for i, (f, _, label) in enumerate(FILES))
    anchor = '    (585, "blocks/heavy_weighted_pressure_plate.png", "Heavy weighted pressure plate"),\n)'
    return rep(t, anchor, anchor[:-1] + f"    # {MARK}\n" + lines + ")", "generate_atlas.py tuples")


def main():
    plan = [(locate("Chunk.hpp", "src"), t_chunk_hpp), (locate("Chunk.cpp", "src"), t_chunk_cpp),
            (locate("TextureAtlas.cpp", "src"), t_atlas_cpp),
            (locate("TextureAtlasLayout.hpp", "src"), t_layout),
            (locate("generate_atlas.py", "textures"), t_generator)]
    blocks = Path.cwd() / "assets" / "textures" / "blocks"
    missing = [f for f, _, _ in FILES if not (blocks / f).exists()]
    if missing:
        die(f"missing pictures in {blocks}: {', '.join(missing)}")
    new, done = {}, 0
    for path, fn in plan:
        text = path.read_text(encoding="utf-8")
        if MARK in text:
            done += 1
            continue
        try:
            new[path] = fn(text)
        except ValueError as e:
            die(f"{path.name}: {e}")
    if done == len(plan):
        print(f"{MARK}: already applied, nothing to do.")
        return
    if done:
        die("Partly applied already - restore the *.before_piston_render files first.")
    for path, text in new.items():
        print(f"{'would change' if DRY else 'changed'}: {path}")
        if not DRY:
            bk = path.with_name(path.name + ".before_piston_render")
            if not bk.exists():
                bk.write_bytes(path.read_bytes())
            path.write_text(text, encoding="utf-8")
    print(f"{MARK}: {'dry run only' if DRY else 'done'}.\n"
          "Now run:  python3 assets/textures/generate_atlas.py   (the atlas gets 99 rows), then cbuild.")


main()
