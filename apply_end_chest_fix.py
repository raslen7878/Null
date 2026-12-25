#!/usr/bin/env python3
"""apply_end_chest_fix.py - fixes the deformed chest in the End (end/EndGame.cpp, appendChest).

    python3 apply_end_chest_fix.py [path/to/end/EndGame.cpp]

Problem: appendChest drew the chest as two boxes (body + lid) and gave EACH box the whole
16x16 tile on every face, so the chest looked like two squashed chests stacked up.
Fix: the body takes the lower part of the tile and the lid the upper part (like the real
chest model), the top/bottom faces are drawn only once, and the chest is 14/16 tall.
Backup: EndGame.cpp.before_end_chest_fix
"""
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ROOT = ROOT if (ROOT / "end").is_dir() else ROOT.parent
target = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "end" / "EndGame.cpp"

NEW = r'''void appendChest(std::vector<Vertex>& out, int x, int y, int z) {
    const float fx = static_cast<float>(x);
    const float fy = static_cast<float>(y);
    const float fz = static_cast<float>(z);
    // face order: -x, +x, +y, -y, -z, +z
    const int tiles[6] = {
        static_cast<int>(ed::TextureTile::ChestLeftSide),
        static_cast<int>(ed::TextureTile::ChestRightSide),
        static_cast<int>(ed::TextureTile::ChestLeftTop),
        static_cast<int>(ed::TextureTile::ChestRightTop),
        static_cast<int>(ed::TextureTile::ChestRightFront),
        static_cast<int>(ed::TextureTile::ChestLeftFront)
    };
    constexpr float x0 = 0.0625f, x1 = 0.9375f;       // 14 px wide
    constexpr float bodyBottom = 0.0f, bodyTop = 0.625f, lidTop = 0.875f;   // 10 px body, 4 px lid
    for (int face = 0; face < 6; ++face) {
        const unsigned mask = 1U << static_cast<unsigned>(face);
        if (face == 2) {            // top: only the lid
            appendCuboid(out, fx + x0, fy + bodyTop, fz + x0, fx + x1, fy + lidTop, fz + x1,
                         tiles[face], mask, 0.0f, 15.0f, 0.0f, 15.0f);
        } else if (face == 3) {     // bottom: only the body
            appendCuboid(out, fx + x0, fy + bodyBottom, fz + x0, fx + x1, fy + bodyTop, fz + x1,
                         tiles[face], mask, 0.0f, 15.0f, 0.0f, 15.0f);
        } else {                    // sides: the lid is the upper part of the tile
            appendCuboid(out, fx + x0, fy + bodyBottom, fz + x0, fx + x1, fy + bodyTop, fz + x1,
                         tiles[face], mask, 0.0f, 15.0f, 5.0f, 15.0f);
            appendCuboid(out, fx + x0, fy + bodyTop, fz + x0, fx + x1, fy + lidTop, fz + x1,
                         tiles[face], mask, 0.0f, 15.0f, 0.0f, 5.0f);
        }
    }
}

'''

text = target.read_text(encoding="utf-8")
pattern = re.compile(r"void appendChest\(.*?\n}\n\n(?=// Chorus blocks)", re.S)
if not pattern.search(text):
    raise SystemExit("appendChest not found (or already changed): nothing patched")
backup = target.with_name(target.name + ".before_end_chest_fix")
if not backup.exists():
    shutil.copy2(target, backup)
target.write_text(pattern.sub(lambda m: NEW, text, count=1), encoding="utf-8")
print(f"patched {target} (backup: {backup.name})")
