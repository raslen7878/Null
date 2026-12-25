#!/usr/bin/env python3
"""REDSTONE_TRIDENT_HAND: the trident in your hand is drawn with the real trident model
(assets/textures/entity/trident/trident.png: shaft, base, three prongs) instead of the flat icon,
posed with the numbers of Minecraft's trident_in_hand.json (first person, right hand):
rotation 0,-90,25  translation -3,17,1 (sixteenths of a block).
Follows the Shield example of HandRenderer.hpp (its own texture and Kind). If trident.png is missing the hand
keeps drawing the flat icon. Only HandRenderer.hpp changes.
Needs apply_trident_item.py first.
Run from the project root:  python3 apply_trident_hand.py [--dry-run]
Backup: HandRenderer.hpp.before_tridenthand."""
import re
import sys
from pathlib import Path

MARK = "REDSTONE_TRIDENT_HAND"
DRY = "--dry-run" in sys.argv


def die(msg):
    print(f"{MARK}: nothing changed. {msg}")
    sys.exit(1)


hits = [p for p in (Path.cwd() / "src").rglob("HandRenderer.hpp") if ".before" not in p.name]
if len(hits) != 1:
    die(f"HandRenderer.hpp found {len(hits)} times under src/ (expected 1). Run from the project root.")
p = hits[0]
t = p.read_text(encoding="utf-8")
if MARK in t:
    print(f"{MARK}: already applied.")
    sys.exit(0)
inv = [q for q in (Path.cwd() / "src").rglob("Inventory.hpp") if ".before" not in q.name]
if not inv or "Trident" not in inv[0].read_text(encoding="utf-8"):
    die("run apply_trident_item.py first (CraftItem::Trident is missing).")


def sub1(pattern, repl, label):
    global t
    found = list(re.finditer(pattern, t, re.M))
    if len(found) != 1:
        die(f"anchor '{label}' found {len(found)} times in HandRenderer.hpp (expected 1).")
    m = found[0]
    t = t[:m.start()] + repl(m) + t[m.end():]


sub1(r"^(\s*enum class Kind \{ None, Arm, Block, Sprite, Shield, WoolBlock)( \};)",
     lambda m: m.group(1) + ", Trident" + m.group(2) + f" // {MARK}", "Kind enum")
sub1(r"^([ \t]*)GLuint shieldTexture\{0\};\n",
     lambda m: m.group(0) + f"{m.group(1)}GLuint tridentTexture{{0}}; // {MARK}\n"
     f"{m.group(1)}static inline bool TridentTextureReady{{false}};\n", "shieldTexture member")
sub1(r"^([ \t]*)shieldTexture = createTexture\(shield\);\n([ \t]*)\}\n",
     lambda m: m.group(0) +
     f"        LoadedImage tridentImage; // {MARK}\n"
     f"        if (loadPngRgba(\"assets/textures/entity/trident/trident.png\", tridentImage) &&\n"
     f"            tridentImage.width == 32 && tridentImage.height == 32) {{\n"
     f"            tridentTexture = createTexture(tridentImage);\n"
     f"            TridentTextureReady = tridentTexture != 0;\n"
     f"        }}\n", "shield texture load")
sub1(r"^([ \t]*)if \(shieldTexture != 0\)\n[ \t]*glDeleteTextures\(1, &shieldTexture\);\n",
     lambda m: m.group(0) + f"{m.group(1)}if (tridentTexture != 0) // {MARK}\n"
     f"{m.group(1)}    glDeleteTextures(1, &tridentTexture);\n", "clear(): delete shield texture")
sub1(r"^([ \t]*)shieldTexture = 0;\n",
     lambda m: m.group(0) + f"{m.group(1)}tridentTexture = 0; // {MARK}\n{m.group(1)}TridentTextureReady = false;\n",
     "clear(): reset shield texture")
sub1(r"^([ \t]*)else if \(call\.kind == Kind::Shield\)\n[ \t]*texture = shieldTexture;\n",
     lambda m: m.group(0) + f"{m.group(1)}else if (call.kind == Kind::Trident) // {MARK}\n"
     f"{m.group(1)}    texture = tridentTexture;\n", "draw(): texture choice")
sub1(r"^([ \t]*)if \(held\.isCraftItem\(\) && held\.craftItem == CraftItem::Shield && hasShieldTexture\) \{\n",
     lambda m: (
         f"{m.group(1)}if (held.isCraftItem() && held.craftItem == CraftItem::Trident &&\n"
         f"{m.group(1)}    TridentTextureReady) {{ // {MARK}\n"
         f"{m.group(1)}    // trident_in_hand.json, firstperson_righthand: rotation 0,-90,25, translation -3,17,1\n"
         f"{m.group(1)}    call.kind = Kind::Trident;\n"
         f"{m.group(1)}    call.model = swingShift * translationMatrix({{0.56f, -0.52f, -0.72f}}) * swingTurn *\n"
         f"{m.group(1)}                 translationMatrix({{-3.0f / 16.0f, 17.0f / 16.0f, 1.0f / 16.0f}}) *\n"
         f"{m.group(1)}                 handRotationY(-90.0f) * handRotationZ(25.0f);\n"
         f"{m.group(1)}    appendHeldTrident(call.vertices, call.model);\n"
         f"{m.group(1)}}} else " + m.group(0).lstrip()), "buildCall shield branch")
TRIDENT = f'''    // {MARK}: the vanilla trident model (texture 32 x 32). y-up: the prongs point to +Y and the
    // shaft hangs below the origin, like the model in TridentModel.java seen through the item transform.
    static void appendHeldTrident(std::vector<float>& out, const Mat4& model) {{
        constexpr float px = 1.0f / 16.0f;
        struct TridentPart {{
            float minimum[3];
            float maximum[3];
            float u;
            float v;
        }};
        const TridentPart parts[5] = {{
            {{{{-0.5f, -27.0f, -0.5f}}, {{0.5f, -2.0f, 0.5f}}, 0.0f, 6.0f}},  // shaft
            {{{{-1.5f, -2.0f, -0.5f}}, {{1.5f, 0.0f, 0.5f}}, 4.0f, 0.0f}},    // base
            {{{{-2.5f, -1.0f, -0.5f}}, {{-1.5f, 3.0f, 0.5f}}, 4.0f, 3.0f}},   // left prong
            {{{{-0.5f, 0.0f, -0.5f}}, {{0.5f, 4.0f, 0.5f}}, 0.0f, 0.0f}},     // middle prong
            {{{{1.5f, -1.0f, -0.5f}}, {{2.5f, 3.0f, 0.5f}}, 4.0f, 3.0f}}}};    // right prong
        const float tint[4] = {{1.0f, 1.0f, 1.0f, 0.0f}};
        for (const TridentPart& part : parts) {{
            const float w = part.maximum[0] - part.minimum[0];
            const float h = part.maximum[1] - part.minimum[1];
            const float d = part.maximum[2] - part.minimum[2];
            const float u = part.u;
            const float v = part.v;
            // appendBox divides by 64, so the 32 px layout is written doubled.
            const auto region = [](float x, float y, float width, float height) {{
                return SkinRegion{{x * 2.0f, y * 2.0f, width * 2.0f, height * 2.0f}};
            }};
            // order: -x, +x, +y, -y, -z, +z
            const SkinRegion regions[6] = {{
                region(u, v + d, d, h),         region(u + d + w, v + d, d, h),
                region(u + d, v, w, d),         region(u + d + w, v, w, d),
                region(u + 2.0f * d + w, v + d, w, h), region(u + d, v + d, w, h)}};
            const float lo[3] = {{part.minimum[0] * px, part.minimum[1] * px, part.minimum[2] * px}};
            const float hi[3] = {{part.maximum[0] * px, part.maximum[1] * px, part.maximum[2] * px}};
            appendBox(out, lo, hi, regions, 64.0f, 64.0f, tint, model);
        }}
    }}

'''
sub1(r"^[ \t]*static void appendHeldShield\(std::vector<float>& out\) \{\n",
     lambda m: TRIDENT + m.group(0), "appendHeldShield")

if DRY:
    print(f"{MARK}: dry-run OK.")
    sys.exit(0)
(p.parent / (p.name + ".before_tridenthand")).write_text(p.read_text(encoding="utf-8"), encoding="utf-8")
p.write_text(t, encoding="utf-8")
print(f"{MARK}: done. Next: cbuild")
