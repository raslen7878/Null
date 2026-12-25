#!/usr/bin/env python3
"""Nether Wither Skeleton: a stone sword in its right hand.

Run from the project root (the folder that contains nether/ and tests/), AFTER
apply_nether_witherskeleton.py:

    python3 apply_nether_witherskeleton_sword.py            # apply
    python3 apply_nether_witherskeleton_sword.py --restore  # undo, using the .before_nether_witherskeleton_sword backups

HOW IT WORKS
  A mob is drawn with one texture, so the sword has to be in the same image. The script builds
  nether/assets/textures/entity/wither_skeleton/wither_skeleton_armed.png (64x52): the skeleton skin
  on top (rows 0-31) and the 16x16 nether/assets/textures/item/stone_sword.png below it (rows 34-49,
  with transparent rows around it so that no neighbouring pixel bleeds in). The mob now uses that
  file. If you change wither_skeleton.png or stone_sword.png later, run this script again (--restore
  first).
  The sword is the flat sprite, drawn as three thin layers that can be seen from both sides, so that
  it has some thickness. It is attached to the right arm: the hilt is in the hand and the blade
  points forward and up, so it follows the walk cycle, the raised arms of a hunting skeleton and the
  chop. When it dies, it falls with it.

CHANGED FILES
  nether/entity/hostile/witherskeleton/NetherWitherSkeletonModel.cpp   the sword (7 boxes now)
  nether/entities/NetherEntityRegistration.cpp                          uses the armed texture sheet
  tests/NetherWitherSkeletonTests.cpp                                   the old checks look at the body
                                                                         only; new checks for the sword
NEW FILE
  nether/assets/textures/entity/wither_skeleton/wither_skeleton_armed.png

Every changed file is first copied to <file>.before_nether_witherskeleton_sword.
"""

import re
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SUFFIX = ".before_nether_witherskeleton_sword"
MODEL = "nether/entity/hostile/witherskeleton/NetherWitherSkeletonModel.cpp"
SKIN = ROOT / "nether" / "assets" / "textures" / "entity" / "wither_skeleton" / "wither_skeleton.png"
SWORD = ROOT / "nether" / "assets" / "textures" / "item" / "stone_sword.png"
SHEET = ROOT / "nether" / "assets" / "textures" / "entity" / "wither_skeleton" / "wither_skeleton_armed.png"
SHEET_WIDTH = 64
SHEET_HEIGHT = 52
SWORD_ROW = 34       # first row of the sword in the sheet
SWORD_SIZE = 16


def fail(message):
    print(f"ERROR: {message}")
    sys.exit(1)


# ---------------------------------------------------------------------------------------
# PNG reading (Pillow when it is installed, otherwise a small decoder) and writing
# ---------------------------------------------------------------------------------------

def png_chunks(data):
    position = 8
    while position < len(data):
        length, kind = struct.unpack(">I4s", data[position:position + 8])
        yield kind, data[position + 8:position + 8 + length]
        position += 12 + length


def decode_png(path):
    """Returns (width, height, list of rows, each a bytes object of RGBA 8-bit pixels)."""
    try:
        from PIL import Image
        image = Image.open(path).convert("RGBA")
        width, height = image.size
        raw = image.tobytes()
        return width, height, [raw[y * width * 4:(y + 1) * width * 4] for y in range(height)]
    except ImportError:
        pass

    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        fail(f"{path} is not a PNG file")
    width, height, depth, color, _, _, interlace = struct.unpack(">IIBBBBB", data[16:29])
    if interlace != 0:
        fail(f"{path} is an interlaced PNG: convert it to a normal RGBA PNG "
             "(ImageMagick: convert in.png PNG32:out.png)")
    palette = b""
    alpha = b""
    idat = b""
    for kind, body in png_chunks(data):
        if kind == b"PLTE":
            palette = body
        elif kind == b"tRNS":
            alpha = body
        elif kind == b"IDAT":
            idat += body
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(color)
    if channels is None or depth not in (1, 2, 4, 8, 16) or (color != 3 and depth < 8):
        fail(f"{path}: unsupported PNG type (colour type {color}, depth {depth}): convert it to RGBA")
    bits = channels * depth
    stride = (width * bits + 7) // 8
    bytes_per_pixel = max(1, bits // 8)
    raw = zlib.decompress(idat)
    rows = []
    previous = bytearray(stride)
    position = 0
    for _ in range(height):
        filter_type = raw[position]
        line = bytearray(raw[position + 1:position + 1 + stride])
        position += 1 + stride
        for i in range(stride):
            left = line[i - bytes_per_pixel] if i >= bytes_per_pixel else 0
            up = previous[i]
            up_left = previous[i - bytes_per_pixel] if i >= bytes_per_pixel else 0
            if filter_type == 1:
                line[i] = (line[i] + left) & 255
            elif filter_type == 2:
                line[i] = (line[i] + up) & 255
            elif filter_type == 3:
                line[i] = (line[i] + (left + up) // 2) & 255
            elif filter_type == 4:
                p = left + up - up_left
                pa, pb, pc = abs(p - left), abs(p - up), abs(p - up_left)
                predictor = left if pa <= pb and pa <= pc else (up if pb <= pc else up_left)
                line[i] = (line[i] + predictor) & 255
        previous = line
        rgba = bytearray()
        for x in range(width):
            if color == 3:
                mask = (1 << depth) - 1
                index = (line[(x * depth) // 8] >> (8 - depth - (x * depth) % 8)) & mask
                rgba += palette[index * 3:index * 3 + 3]
                rgba.append(alpha[index] if index < len(alpha) else 255)
            else:
                step = depth // 8   # 1 or 2 bytes per channel; the high byte is kept
                pixel = [line[(x * channels + c) * step] for c in range(channels)]
                if color == 0:
                    rgba += bytes([pixel[0]] * 3 + [255])
                elif color == 2:
                    rgba += bytes(pixel + [255])
                elif color == 4:
                    rgba += bytes([pixel[0]] * 3 + [pixel[1]])
                else:
                    rgba += bytes(pixel)
        rows.append(bytes(rgba))
    return width, height, rows


def resize_nearest(width, height, rows, size):
    out = []
    for y in range(size):
        source = rows[y * height // size]
        line = bytearray()
        for x in range(size):
            px = x * width // size
            line += source[px * 4:px * 4 + 4]
        out.append(bytes(line))
    return out


def encode_png(width, height, rows):
    raw = b"".join(b"\x00" + row for row in rows)

    def chunk(kind, body):
        return (struct.pack(">I", len(body)) + kind + body
                + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF))

    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9))
            + chunk(b"IEND", b""))


def build_sheet():
    for path in (SKIN, SWORD):
        if not path.is_file():
            fail(f"missing texture: {path.relative_to(ROOT)}")
    width, height, skin = decode_png(SKIN)
    if (width, height) != (64, 32):
        fail(f"{SKIN.relative_to(ROOT)} is {width}x{height}: the model needs the 64x32 skeleton skin")
    sword_width, sword_height, sword = decode_png(SWORD)
    note = None
    if (sword_width, sword_height) != (SWORD_SIZE, SWORD_SIZE):
        sword = resize_nearest(sword_width, sword_height, sword, SWORD_SIZE)
        note = (f"stone_sword.png is {sword_width}x{sword_height}: resized to "
                f"{SWORD_SIZE}x{SWORD_SIZE} for the sheet")
    empty = bytes(SHEET_WIDTH * 4)
    rows = list(skin)
    rows += [empty] * (SWORD_ROW - 32)
    for line in sword:
        rows.append(line + bytes((SHEET_WIDTH - SWORD_SIZE) * 4))
    rows += [empty] * (SHEET_HEIGHT - len(rows))
    assert len(rows) == SHEET_HEIGHT
    return encode_png(SHEET_WIDTH, SHEET_HEIGHT, rows), note


# ---------------------------------------------------------------------------------------
# Code changes
# ---------------------------------------------------------------------------------------

SWORD_FUNCTION = r'''float lerp(float a, float b, float t) { return a + (b - a) * t; }

// The stone sword: the flat 16x16 sprite from the lower left of the armed sheet, drawn as three
// thin layers that are visible from both sides, so that it has some thickness. The coordinates
// are in the arm's own space (pixels, y down along the arm, forward = -z): the hilt is at the hand
// and the blade points forward and up.
void appendSword(std::vector<MobVertex>& out, const Pose& arm, float scale,
                 float r, float g, float b) {
    constexpr float Size = 10.0f;                 // side of the sprite in model pixels
    constexpr float SpriteU = 0.0f;               // where the sprite lies in the sheet, in pixels
    constexpr float SpriteV = 34.0f;
    constexpr float SpritePixels = 16.0f;
    constexpr float Layers[3] = {-0.6f, 0.0f, 0.6f};
    constexpr float Shade = 0.9f;

    // Corners: hilt (bottom left of the sprite), bottom right, tip (top right), top left.
    const float cornerY[4] = {12.0f, 12.0f, 12.0f - Size, 12.0f - Size};
    const float cornerZ[4] = {2.0f, 2.0f - Size, 2.0f - Size, 2.0f};
    const float spriteX[4] = {0.0f, 1.0f, 1.0f, 0.0f};
    const float spriteY[4] = {1.0f, 1.0f, 0.0f, 0.0f};
    for (const float x : Layers) {
        Vec3 corner[4];
        for (int i = 0; i < 4; ++i) {
            corner[i] = arm.apply(Vec3{x * scale / 16.0f, cornerY[i] * scale / 16.0f,
                                       cornerZ[i] * scale / 16.0f});
        }
        const auto push = [&](int index) {
            out.push_back({corner[index].x, corner[index].y, corner[index].z,
                           (SpriteU + spriteX[index] * SpritePixels) / 64.0f,
                           (SpriteV + spriteY[index] * SpritePixels) / 52.0f,
                           r * Shade, g * Shade, b * Shade});
        };
        for (const int index : {0, 1, 2, 0, 2, 3}) push(index);   // one side
        for (const int index : {0, 2, 1, 0, 3, 2}) push(index);   // and the other
    }
}

} // namespace'''

NEW_TESTS = r'''
    // --- the stone sword ---------------------------------------------------------------------------
    {
        WitherSkeletonPose pose;
        pose.position = Vec3{3.0f, 60.0f, 4.0f};
        pose.heading = 0.7f;
        const std::vector<MobVertex> all = NetherWitherSkeletonModel::buildVertices(pose);
        CHECK(all.size() == 7u * 36u, "the skeleton and its sword: 7 boxes' worth of vertices");
        bool uvOk = true;
        bool finiteOk = true;
        float highest = -1000.0f;
        float lowest = 1000.0f;
        float farthest = 0.0f;
        for (std::size_t i = 216; i < all.size(); ++i) {
            const MobVertex& v = all[i];
            uvOk = uvOk && v.u >= 0.0f && v.u <= 16.0f / 64.0f + 0.0001f
                && v.v >= 34.0f / 52.0f - 0.0001f && v.v <= 50.0f / 52.0f + 0.0001f;
            finiteOk = finiteOk && std::isfinite(v.x) && std::isfinite(v.y) && std::isfinite(v.z);
            highest = std::max(highest, v.y - 60.0f);
            lowest = std::min(lowest, v.y - 60.0f);
            farthest = std::max(farthest, std::hypot(v.x - 3.0f, v.z - 4.0f));
        }
        CHECK(finiteOk && uvOk, "the sword uses only the sprite area of the sheet (the rows below the skin)");
        for (std::size_t i = 0; i < 216; ++i) uvOk = uvOk && all[i].v <= 32.0f / 52.0f + 0.0001f;
        CHECK(uvOk, "and the body only the skin area, so they never share pixels");
        std::printf("sword at rest: height %.2f .. %.2f above the feet, up to %.2f blocks from its middle\n", lowest, highest, farthest);
        CHECK(lowest > 0.5f && highest < NetherWitherSkeleton::Height, "a skeleton at rest holds it at its side, clear of the ground");
        CHECK(farthest < 1.6f, "it is no longer than a sword");

        // It moves with the arm: raised arms and a chop move the whole sword.
        WitherSkeletonPose raised = pose;
        raised.aggression = 1.0f;
        const std::vector<MobVertex> up = NetherWitherSkeletonModel::buildVertices(raised);
        const Vec3 swordRest = average(all, 216, all.size());
        const Vec3 swordRaised = average(up, 216, up.size());
        const float fx = std::cos(pose.heading);
        const float fz = std::sin(pose.heading);
        CHECK((swordRaised.x - swordRest.x) * fx + (swordRaised.z - swordRest.z) * fz > 0.25f,
              "when it hunts, the sword is held out in front with the arm");
        WitherSkeletonPose chop = pose;
        chop.attackProgress = 0.9f;
        const std::vector<MobVertex> swing = NetherWitherSkeletonModel::buildVertices(chop);
        chop.attackProgress = 0.2f;
        const std::vector<MobVertex> swung = NetherWitherSkeletonModel::buildVertices(chop);
        CHECK(std::fabs(average(swing, 216, swing.size()).y - average(swung, 216, swung.size()).y) > 0.3f,
              "and it moves up and down through a chop");
        WitherSkeletonPose dead = pose;
        dead.fall = 1.0f;
        const std::vector<MobVertex> fallen = NetherWitherSkeletonModel::buildVertices(dead);
        float fallenLow = 1000.0f;
        for (std::size_t i = 216; i < fallen.size(); ++i) fallenLow = std::min(fallenLow, fallen[i].y - 60.0f);
        CHECK(fallenLow > -0.35f, "when it dies it falls with the sword, which does not sink far into the ground");
        // The blade tip is the point of the sprite's top right corner (u 16/64, v 34/52).
        const MobVertex* tip = nullptr;
        for (std::size_t i = 216; i < all.size() && tip == nullptr; ++i) {
            if (std::fabs(all[i].u - 16.0f / 64.0f) < 0.0001f && std::fabs(all[i].v - 34.0f / 52.0f) < 0.0001f) tip = &all[i];
        }
        const MobVertex* hilt = nullptr;
        for (std::size_t i = 216; i < all.size() && hilt == nullptr; ++i) {
            if (std::fabs(all[i].u) < 0.0001f && std::fabs(all[i].v - 50.0f / 52.0f) < 0.0001f) hilt = &all[i];
        }
        CHECK(tip != nullptr && hilt != nullptr && tip->y > hilt->y + 0.2f, "the blade points up from the hilt");
        CHECK(tip != nullptr && hilt != nullptr
              && ((tip->x - hilt->x) * fx + (tip->z - hilt->z) * fz) > 0.2f, "and forward");
    }
'''


def build_patches():
    return {
        MODEL: [
            (r'''constexpr SkinSheet Sheet{64, 32};''',
             r'''constexpr SkinSheet Sheet{64, 52};   // the skin (rows 0-31) and the stone sword below it'''),
            (r'''float lerp(float a, float b, float t) { return a + (b - a) * t; }

} // namespace''',
             SWORD_FUNCTION),
            (r'''    out.reserve(6 * 36);''', r'''    out.reserve(7 * 36);'''),
            (r'''    appendSkinBox(out, RightArmBox, part(-5, 2, 0, rightArm, 0.0f, 0.05f + breathe), Sheet, r, g, b, s);''',
             r'''    const Pose rightArmPose = part(-5, 2, 0, rightArm, 0.0f, 0.05f + breathe);
    appendSkinBox(out, RightArmBox, rightArmPose, Sheet, r, g, b, s);'''),
            (r'''    appendSkinBox(out, LeftLegBox, part(2, 12, 0, -stride * 1.4f, 0.0f, 0.0f), Sheet, r, g, b, s);
    return out;''',
             r'''    appendSkinBox(out, LeftLegBox, part(2, 12, 0, -stride * 1.4f, 0.0f, 0.0f), Sheet, r, g, b, s);
    appendSword(out, rightArmPose, s, r, g, b);   // the stone sword, in the right hand
    return out;'''),
        ],
        'nether/entities/NetherEntityRegistration.cpp': [
            (r'''entityTexture("wither_skeleton", "wither_skeleton.png")''',
             r'''entityTexture("wither_skeleton", "wither_skeleton_armed.png")'''),
        ],
    }


def patch_tests(text):
    """The old body checks look at the first 216 vertices only; the sword tests are added."""
    helper_anchor = "Vec3 average(const std::vector<MobVertex>& vertices, std::size_t from, std::size_t to) {"
    if text.count(helper_anchor) != 1:
        return None
    text = text.replace(helper_anchor,
        "// The skeleton without its sword: the first 6 boxes of 36 vertices.\n"
        "std::vector<MobVertex> bodyOnly(std::vector<MobVertex> vertices) {\n"
        "    vertices.resize(6 * 36);\n"
        "    return vertices;\n"
        "}\n\n" + helper_anchor)
    text, replaced = re.subn(r"NetherWitherSkeletonModel::buildVertices\((\w+)\)",
                             r"bodyOnly(NetherWitherSkeletonModel::buildVertices(\1))", text)
    if replaced < 5:
        return None
    end_anchor = '    std::printf("\\n%s (%d failure%s)\\n", failures ? "FAILED" : "ALL PASSED", failures, failures == 1 ? "" : "s");'
    if text.count(end_anchor) != 1:
        return None
    return text.replace(end_anchor, NEW_TESTS + "\n" + end_anchor)


# ---------------------------------------------------------------------------------------

TESTS = "tests/NetherWitherSkeletonTests.cpp"
BACKED_UP = [MODEL, 'nether/entities/NetherEntityRegistration.cpp', TESTS]


def restore():
    restored = 0
    for relative in BACKED_UP:
        path = ROOT / relative
        backup = path.with_name(path.name + SUFFIX)
        if backup.is_file():
            path.write_bytes(backup.read_bytes())
            backup.unlink()
            restored += 1
            print(f"restored {relative}")
    if SHEET.is_file():
        SHEET.unlink()
        print(f"removed {SHEET.relative_to(ROOT)}")
    print(f"Done: {restored} file(s) restored.")


def main():
    if "--restore" in sys.argv:
        restore()
        return
    model_path = ROOT / MODEL
    if not model_path.is_file():
        fail("apply_nether_witherskeleton.py must be applied first")
    if "appendSword" in model_path.read_text():
        fail("this looks applied already. Use --restore first to redo it.")
    existing = [r for r in BACKED_UP if (ROOT / r).with_name(Path(r).name + SUFFIX).exists()]
    if existing or SHEET.exists():
        fail("files already exist (" + ", ".join(existing + ([SHEET.name] if SHEET.exists() else []))
             + "): this was probably applied already. Use --restore first to redo it.")

    results = {}
    for relative, replacements in build_patches().items():
        path = ROOT / relative
        if not path.is_file():
            fail(f"missing file: {relative}")
        text = path.read_text()
        for index, (old, new) in enumerate(replacements, 1):
            count = text.count(old)
            if count != 1:
                fail(f"{relative}: patch {index} matched {count} times (expected 1). "
                     "The file differs from what this script expects; send it to me.\n"
                     "--- looking for:\n" + old[:300])
            text = text.replace(old, new)
        results[relative] = text
    tests_path = ROOT / TESTS
    if not tests_path.is_file():
        fail(f"missing file: {TESTS}")
    patched_tests = patch_tests(tests_path.read_text())
    if patched_tests is None:
        fail(f"{TESTS} differs from what this script expects; send it to me.")
    results[TESTS] = patched_tests

    sheet_bytes, note = build_sheet()

    for relative, content in results.items():
        path = ROOT / relative
        backup = path.with_name(path.name + SUFFIX)
        backup.write_bytes(path.read_bytes())
        path.write_text(content)
        print(f"updated {relative}")
    SHEET.write_bytes(sheet_bytes)
    print(f"wrote {SHEET.relative_to(ROOT)} ({SHEET_WIDTH}x{SHEET_HEIGHT})")
    if note:
        print("\nNOTE: " + note)
    print("\nDone. Rebuild (no new source files, so no new cmake run is needed) and look at a Wither Skeleton (H).")
    print("To undo: python3 apply_nether_witherskeleton_sword.py --restore")


if __name__ == "__main__":
    main()
