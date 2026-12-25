#!/usr/bin/env python3
"""MOO_PLANTS: three mushroom PLANTS on an adult Mooshroom's back (like Minecraft).

Each mushroom is the game's own plant sprite (plants/red_mushroom.png for a red Mooshroom,
plants/brown_mushroom.png for a brown one) drawn as two flat crossed planes, with its lower
stem sunk into the back so only the cap and the top of the stem show (as in the screenshot).

How it works (no new rendering system, the existing SkinModel is reused):
  * CowModel gets a second tiny model per Mooshroom colour: 3 mushrooms x 2 crossed planes.
    A plane is a box of almost no thickness (0.1 px), so its front and back faces carry the
    sprite; transparent pixels are cut out by the world shader (alpha < 0.5 is discarded).
  * Cow::draw() draws it right after the cow with the same transform, so the mushrooms follow
    the cow and fall over with the death roll. Babies get none.
  * Two textures are written to assets/textures/entity/cow/ (64x64, the sprite repeated in the
    four spots the planes read): mooshroom_mushrooms_red.png / mooshroom_mushrooms_brown.png.
    They are made from YOUR plant sprites; the existing Mooshroom skins are not changed.
If a texture is missing the game only prints a message and draws no mushrooms.

Where the mushrooms stand is the MushroomSpots table in CowModel.cpp (x across the back,
z along the body, in pixels) and how far they sink is SinkIntoBack; tweak and rebuild.

If you applied the earlier BOX version of this script, running this one upgrades it
automatically (it restores the backups first).

Needs apply_mooshroom.py to have been applied first.

Usage (project root):
    python3 apply_mooshroom_mushrooms.py --dry-run
    python3 apply_mooshroom_mushrooms.py
    python3 apply_mooshroom_mushrooms.py --revert
Backups: <file>.before_mooshroom_mushrooms.  Then re-run CMake (new PNGs) and rebuild:
    cmake -S . -B build && cmake --build build
Sprites are read with Pillow if it is installed, otherwise with a small built-in PNG reader.
"""
import argparse
import shutil
import struct
import sys
import zlib
from pathlib import Path

MARK = "MOO_PLANTS"
OLD_MARK = "MOO_MUSHROOMS"          # the earlier box version
SUFFIX = ".before_mooshroom_mushrooms"
COW_DIR = "src/entities/mobs/passive/cow"
TEXTURE_DIR = "assets/textures/entity/cow"
TEXTURES = ("mooshroom_mushrooms_red.png", "mooshroom_mushrooms_brown.png")
SPRITES = ("red_mushroom.png", "brown_mushroom.png")   # searched for under assets/textures
# where the sprite is repeated inside the 64x64 texture (the four faces the two planes read)
SPOTS = ((0, 0), (16, 0), (0, 16), (16, 16))


class PatchError(Exception):
    pass


def once(text, old, new, label):
    n = text.count(old)
    if n != 1:
        raise PatchError("%s: expected exactly 1 match, found %d" % (label, n))
    return text.replace(old, new, 1)


# --------------------------------------------------------------------------------------
# C++ edits
# --------------------------------------------------------------------------------------

def edit_cow_model_hpp(t):
    t = once(t, '#include "biomes/Biome.hpp"\n',
             '#include "biomes/Biome.hpp"\n#include <cstddef>   // MOO_PLANTS\n', "includes")
    return once(t, "Variant variantForBiome(BiomeType biome);\n",
        "Variant variantForBiome(BiomeType biome);\n"
        "\n"
        "// MOO_PLANTS: the three mushroom plants on an adult Mooshroom's back (nullptr for other\n"
        "// cows). Draw it right after the cow, same transform, with all angles 0.\n"
        "constexpr std::size_t MushroomPartCount = 6;\n"
        "const SkinModel* mushrooms(Variant variant);\n", "declarations")


MUSHROOM_PARTS = '''
// MOO_PLANTS: mushroom PLANTS on a Mooshroom's back. Each one is the plant sprite on two flat
// crossed planes (a plane is a box 0.1 px thick; its front/back faces carry the sprite). The
// parts are NOT rotated: model space has y up, z towards the head, and the body's top face is
// at y = 22 (the belly sits at 12, on top of the legs). The sprite is 16 px tall and its lower
// part sinks into the body, so only the cap and the top of the stem show.
//   texture (64x64), box unwrap (side faces start at v + depth): plane A (depth 0.1) reads the
// sprite at (0,0) and (16,0); plane B (depth 16) reads it at (0,16) and (16,16).
constexpr std::size_t MushroomCount = 3;
constexpr float BodyTop = 22.0f;
constexpr float SinkIntoBack = 1.0f;   // pixels of the sprite hidden inside the body
std::array<std::unique_ptr<SkinModel>, 2> mushroomModels;   // red, brown

std::vector<ModelPart> mushroomParts() {
    // x (across the back) and z (along the body, + is towards the head) of each mushroom
    constexpr float MushroomSpots[MushroomCount][2] = {
        {-2.0f, 4.0f}, {3.0f, -1.0f}, {-3.0f, -6.0f}};
    std::vector<ModelPart> parts(CowModel::MushroomPartCount);
    for (std::size_t i = 0; i < MushroomCount; ++i) {
        const float x = MushroomSpots[i][0];
        const float z = MushroomSpots[i][1];
        const float baseY = BodyTop - SinkIntoBack;
        // plane A: wide in x, thin in z
        parts[i * 2] = {{x, baseY, z}, {-8.0f, 0.0f, -0.05f}, {8.0f, 16.0f, 0.05f}, 0, 0};
        // plane B: wide in z, thin in x (crosses plane A)
        parts[i * 2 + 1] = {{x, baseY, z}, {-0.05f, 0.0f, -8.0f}, {0.05f, 16.0f, 8.0f}, 0, 0};
    }
    return parts;
}
'''


def edit_cow_model_cpp(t):
    t = once(t, "    return parts;\n}\n\n}\n\nnamespace CowModel {",
             "    return parts;\n}\n" + MUSHROOM_PARTS + "\n}\n\nnamespace CowModel {", "part definitions")
    t = once(t, "    return allLoaded;\n}\n\nvoid shutdown() {",
        "    // MOO_PLANTS: a missing texture only means no mushrooms on the back.\n"
        "    constexpr std::array<const char*, 2> MushroomPaths{{\n"
        '        "assets/textures/entity/cow/mooshroom_mushrooms_red.png",\n'
        '        "assets/textures/entity/cow/mooshroom_mushrooms_brown.png"\n'
        "    }};\n"
        "    for (std::size_t i = 0; i < MushroomPaths.size(); ++i) {\n"
        "        mushroomModels[i] = std::make_unique<SkinModel>(\n"
        "            MushroomPaths[i], mushroomParts(), PixelScale);\n"
        "        if (!mushroomModels[i]->isValid()) {\n"
        "            std::cerr << \"Could not load mooshroom mushrooms '\" << MushroomPaths[i] << \"'\\n\";\n"
        "            mushroomModels[i].reset();\n"
        "        }\n"
        "    }\n"
        "    return allLoaded;\n}\n\nvoid shutdown() {", "initialize()")
    t = once(t, "    for (auto& model : babyModels) model.reset();\n}",
        "    for (auto& model : babyModels) model.reset();\n"
        "    for (auto& model : mushroomModels) model.reset();   // MOO_PLANTS\n}", "shutdown()")
    t = once(t, "Variant variantForBiome(BiomeType biome) {",
        "const SkinModel* mushrooms(Variant variant) {   // MOO_PLANTS\n"
        "    if (variant == Variant::MooshroomRed) return mushroomModels[0].get();\n"
        "    if (variant == Variant::MooshroomBrown) return mushroomModels[1].get();\n"
        "    return nullptr;\n}\n\n"
        "Variant variantForBiome(BiomeType biome) {", "mushrooms()")
    return t


def edit_cow_cpp(t):
    old = ("    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(),\n"
           "                flash, roll, nullptr, nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f},\n"
           "                Vec3{0.0f, 0.0f, 0.0f}, scale);\n}")
    new = (old[:-2] + "\n"
           "    // MOO_PLANTS: Mooshrooms carry mushroom plants on their back (not the babies). Drawn\n"
           "    // with the cow's own transform, so they follow it and fall over with the roll.\n"
           "    if (!isBaby()) {\n"
           "        if (const SkinModel* mushrooms = CowModel::mushrooms(variant)) {\n"
           "            const std::array<float, CowModel::MushroomPartCount> mushroomAngles{};   // all 0\n"
           "            mushrooms->draw(shaderProgram, position, yaw, mushroomAngles.data(),\n"
           "                            mushroomAngles.size(), flash, roll, nullptr, nullptr, 0.0f,\n"
           "                            Vec3{0.0f, 0.0f, 0.0f}, Vec3{0.0f, 0.0f, 0.0f}, scale);\n"
           "        }\n"
           "    }\n}")
    return once(t, old, new, "Cow::draw end")


EDITS = [
    (COW_DIR + "/CowModel.hpp", edit_cow_model_hpp),
    (COW_DIR + "/CowModel.cpp", edit_cow_model_cpp),
    (COW_DIR + "/Cow.cpp", edit_cow_cpp),
]


# --------------------------------------------------------------------------------------
# PNG reading (Pillow if available, else a small reader) and writing
# --------------------------------------------------------------------------------------

def read_png_rgba(path):
    """Returns (width, height, rows) with rows = list of bytes, 4 bytes (RGBA) per pixel."""
    try:
        from PIL import Image
    except ImportError:
        Image = None
    if Image is not None:
        image = Image.open(path).convert("RGBA")
        width, height = image.size
        raw = image.tobytes()
        return width, height, [raw[y * width * 4:(y + 1) * width * 4] for y in range(height)]
    return read_png_rgba_builtin(path)


def read_png_rgba_builtin(path):
    data = Path(path).read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise PatchError("%s is not a PNG file" % path)
    pos, idat, palette, trns, header = 8, [], b"", b"", None
    while pos < len(data):
        length, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if kind == b"IHDR":
            header = struct.unpack(">IIBBBBB", body)
        elif kind == b"PLTE":
            palette = body
        elif kind == b"tRNS":
            trns = body
        elif kind == b"IDAT":
            idat.append(body)
        elif kind == b"IEND":
            break
    if header is None:
        raise PatchError("%s has no PNG header" % path)
    width, height, depth, ctype, _, _, interlace = header
    if interlace:
        raise PatchError("%s is interlaced; install Pillow (pip install pillow) or re-save it" % path)
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(ctype)
    if channels is None or (ctype != 3 and depth not in (8, 16)) or (ctype == 3 and depth not in (1, 2, 4, 8)):
        raise PatchError("%s uses an unsupported PNG format; install Pillow (pip install pillow)" % path)
    bits_per_pixel = channels * depth
    stride = (width * bits_per_pixel + 7) // 8
    step = max(1, bits_per_pixel // 8)
    raw = zlib.decompress(b"".join(idat))
    rows, previous = [], bytearray(stride)
    for y in range(height):
        offset = y * (stride + 1)
        filter_type = raw[offset]
        line = bytearray(raw[offset + 1:offset + 1 + stride])
        for i in range(stride):
            left = line[i - step] if i >= step else 0
            up = previous[i]
            up_left = previous[i - step] if i >= step else 0
            if filter_type == 1:
                line[i] = (line[i] + left) & 255
            elif filter_type == 2:
                line[i] = (line[i] + up) & 255
            elif filter_type == 3:
                line[i] = (line[i] + (left + up) // 2) & 255
            elif filter_type == 4:
                p = left + up - up_left
                pa, pb, pc = abs(p - left), abs(p - up), abs(p - up_left)
                pred = left if pa <= pb and pa <= pc else (up if pb <= pc else up_left)
                line[i] = (line[i] + pred) & 255
        previous = line
        out = bytearray()
        for x in range(width):
            if ctype == 3:
                bit = x * depth
                index = (line[bit // 8] >> (8 - depth - bit % 8)) & ((1 << depth) - 1)
                rgb = palette[index * 3:index * 3 + 3] or b"\x00\x00\x00"
                alpha = trns[index] if index < len(trns) else 255
                out += bytes(rgb) + bytes([alpha])
            else:
                px = [line[(x * channels + c) * (depth // 8)] for c in range(channels)]
                if ctype == 0:
                    out += bytes([px[0], px[0], px[0], 255])
                elif ctype == 2:
                    out += bytes(px + [255])
                elif ctype == 4:
                    out += bytes([px[0], px[0], px[0], px[1]])
                else:
                    out += bytes(px)
        rows.append(bytes(out))
    return width, height, rows


def _png(width, height, rows):
    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xffffffff)
    raw = b"".join(b"\x00" + bytes(row) for row in rows)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def compose_texture(sprite):
    """64x64 texture with the 16x16 sprite repeated at SPOTS (resized with nearest if needed).
    Fully transparent pixels get the sprite's average colour (no dark fringe if the engine filters)."""
    width, height, rows = sprite
    cell = [[tuple(rows[y * height // 16][(x * width // 16) * 4:(x * width // 16) * 4 + 4])
             for x in range(16)] for y in range(16)]
    opaque = [px for line in cell for px in line if px[3] >= 128]
    if not opaque:
        raise PatchError("the sprite is fully transparent")
    average = tuple(sum(px[c] for px in opaque) // len(opaque) for c in range(3))
    cell = [[px if px[3] > 0 else (average[0], average[1], average[2], 0) for px in line] for line in cell]
    grid = [[(0, 0, 0, 0)] * 64 for _ in range(64)]
    for ox, oy in SPOTS:
        for y in range(16):
            for x in range(16):
                grid[oy + y][ox + x] = cell[y][x]
    return _png(64, 64, [[v for px in row for v in px] for row in grid])


def find_sprite(root, name):
    textures = root / "assets" / "textures"
    preferred = sorted(textures.rglob(name), key=lambda p: (p.parent.name != "plants", str(p)))
    if not preferred:
        raise PatchError("sprite %s not found under assets/textures" % name)
    return preferred[0]


# --------------------------------------------------------------------------------------

def find_root():
    for candidate in (Path.cwd(), Path(__file__).resolve().parent, Path(__file__).resolve().parent.parent):
        if (candidate / COW_DIR / "CowModel.hpp").exists():
            return candidate
    sys.exit("Run from the project root (%s/CowModel.hpp not found)." % COW_DIR)


def revert(root, quiet=False):
    restored = 0
    for rel, _ in EDITS:
        path = root / rel
        backup = path.with_name(path.name + SUFFIX)
        if backup.exists():
            shutil.copy2(backup, path)
            backup.unlink()
            restored += 1
            if not quiet:
                print("restored", rel)
    for name in TEXTURES:
        for base in (root / TEXTURE_DIR, root / "build" / TEXTURE_DIR):
            if (base / name).exists():
                (base / name).unlink()
                if not quiet:
                    print("removed", (base / name).relative_to(root))
    return restored


def state(root):
    """'none', 'boxes' (the earlier version) or 'plants' (this version)."""
    text = (root / COW_DIR / "CowModel.cpp").read_text(encoding="utf-8")
    if MARK in text:
        return "plants"
    return "boxes" if OLD_MARK in text else "none"


def plan(root, sources=None):
    """Returns (jobs, textures). `sources` maps a relative path to the text to patch instead of
    the file on disk (used to dry-run an upgrade without touching anything)."""
    errors, jobs, textures = [], [], {}
    hpp_text = (sources or {}).get(COW_DIR + "/CowModel.hpp") or (root / COW_DIR / "CowModel.hpp").read_text(encoding="utf-8")
    if "MooshroomRed" not in hpp_text:
        errors.append("CowModel::Variant::MooshroomRed not found: apply apply_mooshroom.py first")
    for rel, fn in EDITS:
        path = root / rel
        if not path.exists():
            errors.append("%s: file not found" % rel)
            continue
        old = (sources or {}).get(rel)
        if old is None:
            old = path.read_text(encoding="utf-8")
        if MARK in old:
            continue
        try:
            jobs.append((path, old, fn(old)))
        except PatchError as error:
            errors.append("%s: %s" % (rel, error))
    for texture, sprite in zip(TEXTURES, SPRITES):
        try:
            textures[texture] = compose_texture(read_png_rgba(find_sprite(root, sprite)))
        except PatchError as error:
            errors.append("%s: %s" % (texture, error))
        except Exception as error:   # unreadable / corrupt PNG
            errors.append("%s: could not read the sprite (%s)" % (texture, error))
    if errors:
        raise PatchError("%d problem(s) found:\n  - %s\n\nSend me the files named above "
                         "(the current versions from your project)." % (len(errors), "\n  - ".join(errors)))
    return jobs, textures


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--revert", action="store_true")
    args = parser.parse_args()
    root = find_root()

    if args.revert:
        print("revert done (%d files restored)" % revert(root))
        return 0

    current = state(root)
    sources = None
    if current == "boxes":
        missing = [rel for rel, _ in EDITS if not (root / rel).with_name(Path(rel).name + SUFFIX).exists()]
        if missing:
            print("ERROR: the earlier (box) version is installed but its backups are missing: %s\n"
                  "Nothing was written. Send me the current CowModel.hpp, CowModel.cpp and Cow.cpp." %
                  ", ".join(missing))
            return 1
        print("Upgrading from the earlier box version (restoring its backups first)...")
        # plan against the ORIGINAL files (the backups); nothing is touched until the plan is valid
        sources = {rel: (root / rel).with_name(Path(rel).name + SUFFIX).read_text(encoding="utf-8")
                   for rel, _ in EDITS}
    try:
        jobs, textures = plan(root, sources)
    except PatchError as error:
        print("ERROR: %s\nNothing was written." % error)
        return 1
    if not jobs and all((root / TEXTURE_DIR / n).exists() for n in TEXTURES) and current == "plants":
        print("Already applied, nothing to do.")
        return 0
    if args.dry_run:
        print("All %d edit points were found exactly once and both sprites were read. "
              "Nothing was written." % len(jobs))
        return 0
    if current == "boxes":
        revert(root, quiet=True)
    for path, old, new in jobs:
        backup = path.with_name(path.name + SUFFIX)
        if not backup.exists():
            shutil.copy2(path, backup)
        path.write_text(new, encoding="utf-8")
        print("patched", path.relative_to(root))
    targets = [root / TEXTURE_DIR]
    if (root / "build" / TEXTURE_DIR).is_dir():
        targets.append(root / "build" / TEXTURE_DIR)
    for base in targets:
        base.mkdir(parents=True, exist_ok=True)
        for name, data in textures.items():
            (base / name).write_bytes(data)
            print("wrote", (base / name).relative_to(root))
    print("\nDone. Re-run CMake so the PNGs reach the build folder, then rebuild:")
    print("    cmake -S . -B build && cmake --build build")
    print("Adult Mooshrooms now carry mushroom plants on their back.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
