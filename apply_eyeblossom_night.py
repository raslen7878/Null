#!/usr/bin/env python3
"""apply_eyeblossom_night.py  (EYEBLOSSOM_NIGHT)  - eyeblossoms that open at night and glow

Run it after apply_pale_garden.py.

  * At night every closed eyeblossom around the player opens, in the morning every open one closes
    (like Minecraft). The game looks at one vertical slice (49 x 17 cells) around the player every
    0.2 s, so the whole area of 24 blocks is swept every 10 s and the flowers open one after the
    other. The change is a visual one (it is not saved in the world): after reloading, the game
    simply opens / closes them again when it passes by.
  * An open eyeblossom gives off a little light (it lights its own cell and the next one) with the
    game's existing block light.
  * The glowing eyes: the picture of the open eyeblossom in the atlas becomes the open eyeblossom
    with open_eyeblossom_emissive.png drawn over it (a new file open_eyeblossom_lit.png, needs
    Pillow, which generate_atlas.py needs anyway). Run generate_atlas.py again afterwards.

Usage: python3 apply_eyeblossom_night.py [project_root]    Backups: <file>.before_eyeblossom_night
Nothing is written unless every edit could be applied.   Undo: --undo
"""
import re
import sys
from pathlib import Path

TAG = "EYEBLOSSOM_NIGHT"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
ROOT = Path(args[0]).resolve() if args else Path.cwd()
SKIP = {"__pycache__", ".git"}
SUFFIX = ".before_eyeblossom_night"
STAGED = {}


def fail(message):
    print("ERROR:", message)
    sys.exit(1)


def all_files(suffixes):
    for path in ROOT.rglob("*"):
        if (path.suffix in suffixes and path.is_file() and not SKIP & set(path.parts)
                and ".before_" not in path.name
                and not any(p.startswith("build") or p.startswith("cmake-build")
                            for p in path.relative_to(ROOT).parts)):
            yield path


def find_one(name, must_contain):
    found = [p for p in all_files({Path(name).suffix}) if p.name == name
             and must_contain in p.read_text(encoding="utf-8", errors="ignore")]
    if not found:
        fail(f"{name} (containing '{must_contain}') not found under {ROOT}")
    if len(found) > 1:
        fail(f"several {name} found:\n  " + "\n  ".join(map(str, found)))
    return found[0]


def load(path):
    return STAGED.get(path, path.read_text(encoding="utf-8"))


def sub_once(text, pattern, replacement, label, flags=re.S):
    new, count = re.subn(pattern, replacement, text, count=1, flags=flags)
    if count != 1:
        fail(f"anchor not found for: {label}")
    return new


blocks_dir = ROOT / "assets" / "textures" / "blocks"
lit_file = blocks_dir / "open_eyeblossom_lit.png"

if "--undo" in sys.argv:
    restored = 0
    for path in ROOT.rglob("*" + SUFFIX):
        original = path.with_name(path.name[:-len(SUFFIX)])
        original.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
        path.unlink()
        restored += 1
        print("restored", original)
    if lit_file.exists():
        lit_file.unlink()
        print("removed", lit_file)
    print(f"{restored} file(s) restored. Run generate_atlas.py again.")
    sys.exit(0)

# =================================================================== Chunk.hpp: the light
chunk_h = find_one("Chunk.hpp", "inline float blockLightEmission")
text = load(chunk_h)
if "OpenEyeblossom" not in text:
    fail("run apply_pale_garden.py first (Block::OpenEyeblossom not found)")
if TAG in text:
    print("Chunk.hpp: already patched")
else:
    text = sub_once(text, r"(    return block == Block::SeaPickle \? 1\.0f : 0\.0f;)",
                    lambda m: "    if (block == Block::OpenEyeblossom) return 0.3f;   // " + TAG
                    + ": an open eyeblossom glows a little\n" + m.group(1), "blockLightEmission")
    STAGED[chunk_h] = text
    print("Chunk.hpp: patched")

# =================================================================== main.cpp: open at night, close by day
main_cpp = find_one("main.cpp", "dripstone.update(")
text = load(main_cpp)
if TAG in text:
    print("main.cpp: already patched")
else:
    sweep = """        // EYEBLOSSOM_NIGHT: eyeblossoms open at night and close by day. One vertical slice (49 x 17 cells)
        // around the player is looked at every 0.2 s, so the whole 49 x 49 area is swept in about 10 s.
        {
            static float eyeblossomTimer = 0.0f;
            static int eyeblossomSlice = 0;
            eyeblossomTimer -= deltaTime;
            if (eyeblossomTimer <= 0.0f) {
                eyeblossomTimer = 0.2f;
                const bool night = dayNight.isNight();
                const int centerX = static_cast<int>(std::floor(player.position().x));
                const int centerY = static_cast<int>(std::floor(player.position().y));
                const int centerZ = static_cast<int>(std::floor(player.position().z));
                const int sliceX = centerX - 24 + eyeblossomSlice;
                eyeblossomSlice = (eyeblossomSlice + 1) % 49;
                for (int sliceZ = centerZ - 24; sliceZ <= centerZ + 24; ++sliceZ) {
                    for (int sliceY = centerY - 8; sliceY <= centerY + 8; ++sliceY) {
                        Block flower = Block::Air;
                        if (!world.tryGetBlockAtWorld(sliceX, sliceY, sliceZ, flower)) continue;
                        if (night && flower == Block::ClosedEyeblossom) {
                            world.setTransientBlockAtWorld(sliceX, sliceY, sliceZ, Block::OpenEyeblossom);
                        } else if (!night && flower == Block::OpenEyeblossom) {
                            world.setTransientBlockAtWorld(sliceX, sliceY, sliceZ, Block::ClosedEyeblossom);
                        }
                    }
                }
            }
        }
"""
    text = sub_once(text, r"(        dripstone\.update\(world,   // DRIPSTONE_INTERACTION\n.*?deltaTime\);\n)",
                    lambda m: m.group(1) + sweep, "sweep after the dripstone update")
    STAGED[main_cpp] = text
    print("main.cpp: patched")

# =================================================================== the glowing picture
gen = find_one("generate_atlas.py", "open_eyeblossom.png")
gen_text = load(gen)
base = blocks_dir / "open_eyeblossom.png"
emissive = blocks_dir / "open_eyeblossom_emissive.png"
note = ""
if "open_eyeblossom_lit.png" in gen_text:
    print("generate_atlas.py: already uses the lit picture")
else:
    try:
        from PIL import Image
    except ImportError:
        Image = None
    if Image is None:
        note = "Pillow is not installed: the picture of the open eyeblossom stays without the glowing eyes."
    elif not base.exists() or not emissive.exists():
        note = "open_eyeblossom.png / open_eyeblossom_emissive.png not found: the picture stays plain."
    else:
        picture = Image.open(base).convert("RGBA")
        glow = Image.open(emissive).convert("RGBA")
        if glow.size != picture.size:
            glow = glow.resize(picture.size, Image.NEAREST)
        picture.alpha_composite(glow)
        picture.save(lit_file)
        gen_text = sub_once(gen_text, r'"blocks/open_eyeblossom\.png"', '"blocks/open_eyeblossom_lit.png"',
                            "atlas entry of the open eyeblossom")
        STAGED[gen] = gen_text
        print("created", lit_file)

for path, new_text in STAGED.items():
    backup = path.with_name(path.name + SUFFIX)
    if not backup.exists():
        backup.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    path.write_text(new_text, encoding="utf-8")
print(f"\n{len(STAGED)} file(s) written.")
if note:
    print("note:", note)
print("Next: python3 assets/textures/generate_atlas.py --source-dir assets/textures --output-dir assets/textures, then rebuild.")
