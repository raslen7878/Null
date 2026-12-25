#!/usr/bin/env python3
"""PALE_TEXTURES: creates simple 16x16 placeholder textures for the Pale Garden blocks, ONLY the ones
that are missing in assets/textures/blocks (never overwrites yours). Run from the project root:
    python3 make_pale_textures.py --check    lists every Pale Garden texture and flags broken ones
    python3 make_pale_textures.py --fix      creates the missing ones and replaces the broken ones (.bak kept)
then regenerate the atlas:  python3 assets/textures/generate_atlas.py --source-dir assets/textures --output-dir assets/textures
"""
import random, sys, warnings
warnings.simplefilter("ignore")
from pathlib import Path
from PIL import Image

OUT = Path("assets/textures/blocks")
if not OUT.exists():
    sys.exit("PALE_TEXTURES: assets/textures/blocks not found - run from the project root. Nothing changed.")

def noisy(base, spread, seed, alpha=255, holes=0.0):
    rnd = random.Random(seed)
    img = Image.new("RGBA", (16, 16))
    for y in range(16):
        for x in range(16):
            d = rnd.randint(-spread, spread)
            a = 0 if rnd.random() < holes else alpha
            img.putpixel((x, y), tuple(max(0, min(255, c + d)) for c in base) + (a,))
    return img

def log_side(base, seed):
    img = noisy(base, 10, seed)
    for y in range(16):
        for x in range(0, 16, 4):
            r, g, b, a = img.getpixel((x, y))
            img.putpixel((x, y), (r - 28, g - 28, b - 28, a))
    return img

def log_top(base, seed):
    img = noisy(base, 6, seed)
    for y in range(16):
        for x in range(16):
            ring = max(abs(x - 7.5), abs(y - 7.5))
            if int(ring) % 3 == 0:
                r, g, b, a = img.getpixel((x, y))
                img.putpixel((x, y), (r - 30, g - 30, b - 30, a))
    return img

def hanging(tip):
    img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    rnd = random.Random(7 if tip else 8)
    for x in range(1, 16, 3):
        for y in range(0, 10 if tip else 16):
            d = rnd.randint(-8, 8)
            img.putpixel((x, y), (122 + d, 138 + d, 108 + d, 255))
    return img

def flower(open_eye):
    img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    for y in range(7, 16):
        img.putpixel((7, y), (96, 110, 88, 255)); img.putpixel((8, y), (96, 110, 88, 255))
    petal = (150, 155, 150, 255)
    for y in range(2, 8):
        for x in range(4, 12):
            img.putpixel((x, y), petal)
    if open_eye:
        for y in range(4, 6):
            for x in range(6, 10):
                img.putpixel((x, y), (235, 110, 40, 255))
    else:
        for x in range(4, 12):
            img.putpixel((x, 5), (110, 115, 110, 255))
    return img

MAKERS = {
    "pale_oak_log.png": lambda: log_side((205, 195, 190), 1),
    "pale_oak_log_top.png": lambda: log_top((190, 180, 172), 2),
    "stripped_pale_oak_log.png": lambda: log_side((226, 218, 212), 3),
    "stripped_pale_oak_log_top.png": lambda: log_top((214, 205, 196), 4),
    "pale_oak_leaves.png": lambda: noisy((125, 135, 112), 16, 5, holes=0.15),
    "pale_moss_block.png": lambda: noisy((120, 134, 108), 12, 6),
    "pale_moss_carpet.png": lambda: noisy((126, 140, 112), 12, 9),
    "pale_hanging_moss.png": lambda: hanging(False),
    "pale_hanging_moss_tip.png": lambda: hanging(True),
    "closed_eyeblossom.png": lambda: flower(False),
    "open_eyeblossom.png": lambda: flower(True),
}
# Blocks that must be fully opaque (a transparent pixel there shows the sky through the ground).
OPAQUE = {"pale_oak_log.png", "pale_oak_log_top.png", "stripped_pale_oak_log.png",
          "stripped_pale_oak_log_top.png", "pale_moss_block.png"}
missing = [n for n in MAKERS if not (OUT / n).exists()]
broken = []
for n in MAKERS:
    f = OUT / n
    if not f.exists():
        continue
    img = Image.open(f).convert("RGBA")
    alphas = [a for (_, _, _, a) in img.getdata()]
    low = sum(1 for a in alphas if a < 255)
    info = f"{img.size[0]}x{img.size[1]}, {f.stat().st_size} bytes, {low} transparent pixel(s)"
    bad = img.size != (16, 16) or (n in OPAQUE and low > 0) or max(alphas) == 0
    print(("  BAD  " if bad else "  ok   ") + n + "  " + info)
    if bad:
        broken.append(n)
print("PALE_TEXTURES: missing:", ", ".join(missing) if missing else "none",
      "| broken:", ", ".join(broken) if broken else "none")
if "--check" in sys.argv:
    sys.exit(0)
if broken and "--fix" not in sys.argv:
    print("Run with --fix to replace the BAD ones with placeholders (your files are kept as .bak).")
todo = missing + (broken if "--fix" in sys.argv else [])
if not todo:
    sys.exit(0)
for n in todo:
    f = OUT / n
    if f.exists():
        f.replace(f.with_name(n + ".bak"))
    MAKERS[n]().save(f)
    print("  created", f)
print("Now regenerate the atlas (see the top of this file), then restart the game.")
