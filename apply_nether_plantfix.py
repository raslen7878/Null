#!/usr/bin/env python3
"""Fix: plants (roots, fungi, sprouts, vines) were drawn with black boxes around them.

Run from the project root, after apply_nether_warped.py:

    python3 apply_nether_plantfix.py            # apply
    python3 apply_nether_plantfix.py --restore  # undo

The plant shader discarded only texels whose alpha is below 0.1. In your screenshot the
transparent parts of the plant textures came out opaque black, so the alpha channel is
lost somewhere between the texture files and the screen. This patch makes the cut-out
independent of that: plant vertices are marked (tint above 1.0), and for marked
vertices pure black texels are cut out as well as transparent ones.
Only nether/NetherGame.cpp changes; it is first copied to NetherGame.cpp.before_nether_plantfix.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TARGET = ROOT / "nether" / "NetherGame.cpp"
BACKUP = TARGET.with_name(TARGET.name + ".before_nether_plantfix")

COMMON = [
    (r'''                                0.95f, 0.95f, 0.95f});''',
     r'''                                2.0f, 2.0f, 2.0f});  // tint above 1: plant marker'''),
    (r'''    if (texel.a < 0.1) discard;
''',
     r'''    // Plants carry a tint above 1.0 as a marker. Their transparent texels are cut
    // out; if the atlas lost its alpha channel, pure black texels are cut out too.
    bool cutout = vertexTint.r > 1.5;
    vec3 tintColor = cutout ? vec3(0.95) : vertexTint;
    if (texel.a < 0.1
        || (cutout && max(max(texel.r, texel.g), texel.b) < 0.04)) discard;
'''),
]

VARIANTS = [
    [
        (r'''    color = vec4(mix(texel.rgb * vertexTint, fogColor, fogAmount), texel.a);''',
         r'''    color = vec4(mix(texel.rgb * tintColor, fogColor, fogAmount), texel.a);'''),
    ],
    [
        (r'''    color = vec4(texel.rgb * vertexTint, texel.a);''',
         r'''    color = vec4(texel.rgb * tintColor, texel.a);'''),
    ],
]


def fail(message):
    print(f"ERROR: {message}")
    sys.exit(1)


def main():
    if "--restore" in sys.argv:
        if BACKUP.is_file():
            TARGET.write_bytes(BACKUP.read_bytes())
            BACKUP.unlink()
            print("restored nether/NetherGame.cpp")
        else:
            print("nothing to restore")
        return
    if not TARGET.is_file():
        fail("run this script from the project root (the folder with nether/)")
    if BACKUP.exists():
        fail("already applied (backup exists). Use --restore first to redo it.")
    text = TARGET.read_text()
    if "appendPlantVertices" not in text:
        fail("apply_nether_warped.py must be applied first")
    for index, (old, new) in enumerate(COMMON, 1):
        if text.count(old) != 1:
            fail(f"patch {index} matched {text.count(old)} times (expected 1); send me NetherGame.cpp")
        text = text.replace(old, new)
    for variant in VARIANTS:
        if all(text.count(old) == 1 for old, _ in variant):
            for old, new in variant:
                text = text.replace(old, new)
            break
    else:
        fail("could not find the fragment shader colour line; send me NetherGame.cpp")
    BACKUP.write_bytes(TARGET.read_bytes())
    TARGET.write_text(text)
    print("updated nether/NetherGame.cpp")
    print("Rebuild and run. To undo: python3 apply_nether_plantfix.py --restore")


if __name__ == "__main__":
    main()
