#!/usr/bin/env python3
"""Builds the coloured potion icons from potion.png (bottle) and potion_overlay.png (liquid mask).

Same recipe as vanilla Minecraft: the grey overlay is multiplied by the potion colour,
then the bottle is drawn on top.

    python3 make_potion_icons.py                 # writes the icons listed below
Edit POTIONS to add a new potion colour.
"""
import os
from PIL import Image

TEXTURES = os.path.join("assets", "textures", "items")
POTIONS = {                      # file name -> liquid colour (R, G, B)
    "night_vision_potion.png": (0x1F, 0x1F, 0xA1),
    "regeneration_potion.png": (0xCD, 0x5C, 0xAB),
    "water_breathing_potion.png": (0x2E, 0x52, 0x99),
    "jump_boost_potion.png": (0x22, 0xFF, 0x4C),   # the Potion of Leaping
}

bottle = Image.open(os.path.join(TEXTURES, "potion.png")).convert("RGBA")
overlay = Image.open(os.path.join(TEXTURES, "potion_overlay.png")).convert("RGBA")

for name, (red, green, blue) in POTIONS.items():
    liquid = Image.new("RGBA", overlay.size)
    liquid.putdata([(p[0] * red // 255, p[1] * green // 255, p[2] * blue // 255, p[3])
                    for p in overlay.getdata()])
    icon = Image.alpha_composite(liquid, bottle)
    icon.save(os.path.join(TEXTURES, name))
    print("wrote", os.path.join(TEXTURES, name))
