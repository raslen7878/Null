#!/usr/bin/env python3
"""Finish the plant fixes in your current nether/NetherGame.cpp.

Your NetherGame.cpp (which also has your Piglin / entity code) already draws plants
with your own faceUv / appendPlantVertices, but three things from the warped-forest
work are missing, and two of them explain the black boxes around plants:

  1. the fragment shader never cuts out the transparent texels of plants
     (there is no `discard` at all). This adds it, and also cuts out pure black texels
     of plants in case the atlas lost its alpha channel;
  2. plants should break instantly (like in Minecraft);
  3. plants standing on a block you break should break with it (they were left floating);
  4. cosmetic: removes two unused variables that make the compiler warn.

Run from the project root:

    python3 apply_nether_plantfix2.py            # apply (each step only if still missing)
    python3 apply_nether_plantfix2.py --restore  # undo

Only nether/NetherGame.cpp changes; it is first copied to NetherGame.cpp.before_nether_plantfix2.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TARGET = ROOT / "nether" / "NetherGame.cpp"
BACKUP = TARGET.with_name(TARGET.name + ".before_nether_plantfix2")

STEPS = [
    ('plants are cut out of their square (shader + marker tint)', 'tintColor', [
        (r'''            vertices.push_back({x + px[i], y + py[i], z + pz[i],
                                u, v, 0.95f, 0.95f, 0.95f});''',
         r'''            vertices.push_back({x + px[i], y + py[i], z + pz[i],
                                u, v, 2.0f, 2.0f, 2.0f});  // tint above 1: plant marker'''),
        (r'''    vec4 texel = useTexture == 1 ? texture(atlas, textureUv) : vec4(1.0);
''',
         r'''    vec4 texel = useTexture == 1 ? texture(atlas, textureUv) : vec4(1.0);
    // Plants carry a tint above 1.0 as a marker. Their transparent texels are cut
    // out; if the atlas lost its alpha channel, pure black texels are cut out too.
    bool cutout = vertexTint.r > 1.5;
    vec3 tintColor = cutout ? vec3(0.95) : vertexTint;
    if (texel.a < 0.1
        || (cutout && max(max(texel.r, texel.g), texel.b) < 0.04)) discard;
'''),
        (r'''    color = vec4(mix(texel.rgb * vertexTint, fogColor, fogAmount), texel.a);''',
         r'''    color = vec4(mix(texel.rgb * tintColor, fogColor, fogAmount), texel.a);'''),
    ]),
    ('plants break instantly', 'isPlant(blockAt(\n                chunks, aimedBlock.x', [
        (r'''            application.breakProgress += deltaTime;
            constexpr float BreakDuration = 0.9f;
            if (application.breakProgress >= BreakDuration) {''',
         r'''            application.breakProgress += deltaTime;
            const float BreakDuration = nether::isPlant(blockAt(
                chunks, aimedBlock.x, aimedBlock.y, aimedBlock.z)) ? 0.0f : 0.9f;
            if (application.breakProgress >= BreakDuration) {'''),
    ]),
    ('plants break with the block under them', 'Plants standing on the broken block', [
        (r'''                        blockSounds.playBreak(brokenBlock);
''',
         r'''                        blockSounds.playBreak(brokenBlock);
                        // Plants standing on the broken block break with it.
                        for (int plantY = aimedBlock.y + 1;
                             plantY < nether::Chunk::Height
                             && nether::isPlant(chunkIt->second.data->get(
                                    localX, plantY, localZ));
                             ++plantY) {
                            chunkIt->second.data->set(localX, plantY, localZ,
                                                      nether::Block::Air);
                        }
'''),
    ]),
    ('remove two unused variables (compiler warnings)', 'texture coordinates of this corner: see faceUv', [
        (r'''                        constexpr float uOffsets[4] = {0.0f, 15.0f, 15.0f, 0.0f};
                        constexpr float vOffsets[4] = {17.0f, 17.0f, 2.0f, 2.0f};
''',
         r'''                        // texture coordinates of this corner: see faceUv
'''),
    ]),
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
    text = TARGET.read_text()
    done = []
    for name, marker, patches in STEPS:
        if marker in text:
            continue
        for index, (old, new) in enumerate(patches, 1):
            if text.count(old) != 1:
                fail(f"step '{name}', patch {index}: matched {text.count(old)} times "
                     "(expected 1). Send me nether/NetherGame.cpp.\n--- looking for:\n"
                     + old[:300])
            text = text.replace(old, new)
        done.append(name)
    if not done:
        print("Nothing to do: all the fixes are already in place.")
        return
    if BACKUP.exists():
        fail("a backup from an earlier run exists. Use --restore first.")
    BACKUP.write_bytes(TARGET.read_bytes())
    TARGET.write_text(text)
    for name in done:
        print("applied:", name)
    print("Rebuild and run. To undo: python3 apply_nether_plantfix2.py --restore")


if __name__ == "__main__":
    main()
