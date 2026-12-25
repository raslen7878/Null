#!/usr/bin/env python3
"""ICON_TINT: grass blocks and oak leaves get their green colour in the inventory.

The grass top and the leaves are grey textures; in the world the shader multiplies them by the
biome colour, but the inventory icon drew them untinted (grey). This uses the Plains colours,
the same ones the world uses (see biomeGrassTint / biomeFoliageTint in World.cpp).

Run from the project root:  python3 apply_icon_tint.py
Backup: src/InventoryUI.cpp.before_icon_tint
"""
import shutil
import sys

PATH = "src/InventoryUI.cpp"
OLD = '''    // Face numbers: 2 = top, 5 = front (+z, left side), 1 = +x (right side).
    appendTop(blockVertices, g, faceUv(2), iconAlpha, 1.0f, 1.0f, 1.0f, true);
    appendLeft(blockVertices, g, 0.0f, 1.0f, 0.0f, 1.0f, faceUv(5), iconAlpha,
               1.0f, 1.0f, 1.0f, true);
    appendRight(blockVertices, g, 0.0f, 1.0f, 0.0f, 1.0f, faceUv(1), iconAlpha,
                1.0f, 1.0f, 1.0f, true);
}
'''
NEW = '''    // ICON_TINT: the grass top and the oak leaves are grey textures. In the world they are
    // multiplied by the biome colour; here we use the Plains colour (same as World.cpp).
    float topTint[3] = {1.0f, 1.0f, 1.0f};
    float sideTint[3] = {1.0f, 1.0f, 1.0f};
    if (block == Block::Grass) {
        topTint[0] = 0.57f; topTint[1] = 0.74f; topTint[2] = 0.35f;
    } else if (block == Block::Leaves) {
        topTint[0] = sideTint[0] = 0.47f;
        topTint[1] = sideTint[1] = 0.67f;
        topTint[2] = sideTint[2] = 0.18f;
    }
    // Face numbers: 2 = top, 5 = front (+z, left side), 1 = +x (right side).
    appendTop(blockVertices, g, faceUv(2), iconAlpha,
              topTint[0], topTint[1], topTint[2], true);
    appendLeft(blockVertices, g, 0.0f, 1.0f, 0.0f, 1.0f, faceUv(5), iconAlpha,
               sideTint[0], sideTint[1], sideTint[2], true);
    appendRight(blockVertices, g, 0.0f, 1.0f, 0.0f, 1.0f, faceUv(1), iconAlpha,
                sideTint[0], sideTint[1], sideTint[2], true);
}
'''
with open(PATH, encoding="utf-8") as f:
    text = f.read()
if "ICON_TINT" in text:
    sys.exit("Already applied")
if text.count(OLD) != 1:
    sys.exit("The cube icon code was not found exactly once - nothing changed")
shutil.copyfile(PATH, PATH + ".before_icon_tint")
with open(PATH, "w", encoding="utf-8") as f:
    f.write(text.replace(OLD, NEW))
print("Done. Backup: " + PATH + ".before_icon_tint")
