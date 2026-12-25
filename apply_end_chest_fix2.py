#!/usr/bin/env python3
"""apply_end_chest_fix2.py - makes the End chest use the real single-chest texture (normal.png).

    python3 apply_end_chest_fix2.py

What was wrong: end/generate_atlas.py cut the chest tiles out of the wrong parts of the texture
(front = lid front + body SIDE, "right/left" double-chest halves that do not exist for a single
chest) and EndGame.cpp stretched the whole tile over both lid and body.

Now (normal.png = vanilla 64x64 single chest):
    ChestLeftTop    = lid top               ChestRightTop   = chest bottom
    ChestLeftSide   = side (lid + body)     ChestRightSide  = side (lid + body)
    ChestLeftFront  = front (latch)         ChestRightFront = back
and the mesh (end/EndGame.cpp, appendChest) draws body 9px + lid 5px, each from its own part
of the tile. Faces: -x/+x sides, +z front, -z back.

Patches end/generate_atlas.py and end/EndGame.cpp (backups: *.before_end_chest_fix2).
The chest texture is taken from, in this order:
    end/assets/textures/block/normal.png, assets/textures/entity/chest/normal.png
Afterwards rebuild (the build regenerates the atlas with generate_atlas.py).
"""
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ROOT = ROOT if (ROOT / "end").is_dir() else ROOT.parent
ATLAS = ROOT / "end" / "generate_atlas.py"
GAME = ROOT / "end" / "EndGame.cpp"

NEW_PY = '''def chest_source():
    for candidate in (TEXTURE_DIR / "block" / "normal.png",
                      ROOT / "assets" / "textures" / "entity" / "chest" / "normal.png"):
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("Missing chest texture normal.png (end/assets/textures/block/ "
                            "or assets/textures/entity/chest/)")


def read_sheet(png, path):
    try:
        return png.read_rgba_png(path)
    except Exception:   # e.g. a palette PNG the shared reader cannot open
        from PIL import Image
        image = Image.open(path).convert("RGBA")
        return [bytearray(image.tobytes()[y * image.width * 4:(y + 1) * image.width * 4])
                for y in range(image.height)]


def chest_tile(png, part, side):
    """Tiles of the single chest texture (64x64, vanilla layout). `side` is unused."""
    sheet = read_sheet(png, chest_source())

    def crop(x, y, width, height):
        return [bytearray(sheet[y + row][x * 4:(x + width) * 4]) for row in range(height)]

    if part == "top":
        # left_top = lid top, right_top = underside of the chest
        rows = crop(14, 0, 14, 14) if side == "left" else crop(28, 19, 14, 14)
        return png._resize_nearest(rows, 14, 14, TILE_SIZE)
    # lid (5 rows) on top of the body (10 rows); the latch is baked into column 42
    if part == "front" and side == "left":
        rows = crop(42, 14, 14, 5) + crop(42, 33, 14, 10)     # front, with the latch
        latch = crop(1, 1, 2, 4)
        for y in range(4):
            for x in range(2):
                pixel = latch[y][x * 4:x * 4 + 4]
                if pixel[3] > 0:
                    rows[3 + y][(6 + x) * 4:(6 + x) * 4 + 4] = pixel
    elif part == "front":
        rows = crop(14, 14, 14, 5) + crop(14, 33, 14, 10)     # back
    else:
        rows = crop(0, 14, 14, 5) + crop(0, 33, 14, 10)       # side
    return png._resize_nearest(rows, 14, 15, TILE_SIZE)


'''

NEW_CPP = r'''void appendChest(std::vector<Vertex>& out, int x, int y, int z) {
    const float fx = static_cast<float>(x);
    const float fy = static_cast<float>(y);
    const float fz = static_cast<float>(z);
    // face order: -x, +x, +y, -y, -z, +z   (+z is the front, -z the back)
    const int tiles[6] = {
        static_cast<int>(ed::TextureTile::ChestLeftSide),
        static_cast<int>(ed::TextureTile::ChestRightSide),
        static_cast<int>(ed::TextureTile::ChestLeftTop),     // lid top
        static_cast<int>(ed::TextureTile::ChestRightTop),    // underside
        static_cast<int>(ed::TextureTile::ChestRightFront),  // back
        static_cast<int>(ed::TextureTile::ChestLeftFront)    // front, with the latch
    };
    constexpr float x0 = 0.0625f, x1 = 0.9375f;                           // 14 px wide
    constexpr float bodyTop = 0.5625f, lidTop = 0.875f;                   // 9 px body, 5 px lid
    constexpr float split = 5.33f;                                         // lid rows of the tile
    for (int face = 0; face < 6; ++face) {
        const unsigned mask = 1U << static_cast<unsigned>(face);
        if (face == 2) {
            appendCuboid(out, fx + x0, fy + bodyTop, fz + x0, fx + x1, fy + lidTop, fz + x1,
                         tiles[face], mask, 0.0f, 15.0f, 0.0f, 15.0f);
        } else if (face == 3) {
            appendCuboid(out, fx + x0, fy, fz + x0, fx + x1, fy + bodyTop, fz + x1,
                         tiles[face], mask, 0.0f, 15.0f, 0.0f, 15.0f);
        } else {
            appendCuboid(out, fx + x0, fy, fz + x0, fx + x1, fy + bodyTop, fz + x1,
                         tiles[face], mask, 0.0f, 15.0f, split, 15.0f);
            appendCuboid(out, fx + x0, fy + bodyTop, fz + x0, fx + x1, fy + lidTop, fz + x1,
                         tiles[face], mask, 0.0f, 15.0f, 0.0f, split);
        }
    }
}

'''


def backup(path):
    copy = path.with_name(path.name + ".before_end_chest_fix2")
    if not copy.exists():
        shutil.copy2(path, copy)


def patch_atlas():
    text = ATLAS.read_text(encoding="utf-8")
    pattern = re.compile(r"def chest_tile\(png, part, side\):.*?\n(?=\n\ndef build_atlas)", re.S)
    if not pattern.search(text):
        raise SystemExit("chest_tile not found in end/generate_atlas.py (already patched?)")
    text = pattern.sub(lambda m: NEW_PY.rstrip("\n") + "\n", text, count=1)
    old = '            source_path = TEXTURE_DIR / f"block/normal_{side}.png"\n'
    if old not in text:
        raise SystemExit("source_path line not found in end/generate_atlas.py")
    text = text.replace(old, "            source_path = chest_source()\n", 1)
    backup(ATLAS)
    ATLAS.write_text(text, encoding="utf-8")
    print(f"patched {ATLAS}")


def patch_game():
    text = GAME.read_text(encoding="utf-8")
    pattern = re.compile(r"void appendChest\(.*?\n}\n\n(?=// Chorus blocks)", re.S)
    if not pattern.search(text):
        raise SystemExit("appendChest not found in end/EndGame.cpp")
    backup(GAME)
    GAME.write_text(pattern.sub(lambda m: NEW_CPP, text, count=1), encoding="utf-8")
    print(f"patched {GAME}")


if __name__ == "__main__":
    patch_atlas()
    patch_game()
    print("done: rebuild mini_end (the atlas is regenerated from normal.png)")
