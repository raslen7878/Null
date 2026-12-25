#!/usr/bin/env python3
"""ICE_FLAT: flat ground in Ice Spikes (and calmer Snowy Plains) (src/World.cpp).

Your screenshot shows Ice Spikes on a rough hill: the cold-lowland height adds hills and a
1.5-block "detail" noise, so the snow forms a staircase and the dirt layer shows between the
steps (the brown squares). In vanilla Ice Spikes is almost flat.

The hill/detail part of the cold-lowland height is removed for the biome:
  * IceSpikes   : 85% of it  (needs a world with IceSpikesGeneratorVersion)
  * SnowyPlains : 50% of it  (needs a world with FrozenWaterGeneratorVersion)
Rivers / lakes are kept (only the hill and detail terms are subtracted, not the height).

New chunks only. Idempotent. Backup: src/World.cpp.before_ice_flat. Rebuild after.
Knobs: the two numbers 0.85f / 0.5f in the inserted block.
"""
import sys
from pathlib import Path

MARK = "ICE_FLAT"

ANCHOR = ("    column.height = std::clamp(static_cast<int>(std::lround(height)), 4, TerrainTop - 2)\n"
          "        + Depth;\n")

NEW = """    // ICE_FLAT: vanilla Ice Spikes is nearly flat; take the hills and the 1-block detail noise
    // of the cold lowlands out of the height (rivers and lakes stay).
    if (expanded && coldWeight > 0.0f) {
        float flatten = 0.0f;
        if (generatorVersion >= WorldSave::IceSpikesGeneratorVersion
            && column.biome == BiomeType::IceSpikes) {
            flatten = 0.85f;
        } else if (generatorVersion >= WorldSave::FrozenWaterGeneratorVersion
                   && column.biome == BiomeType::SnowyPlains) {
            flatten = 0.5f;
        }
        if (flatten > 0.0f) {
            const float coldHillsHere = 4.0f + 5.0f * smoothStep(0.0f, 0.2f, moisture);
            height -= flatten * coldWeight * (hills * coldHillsHere + detail * 1.5f);
        }
    }
"""


def find():
    here = Path(__file__).resolve().parent
    for c in (here, here.parent, Path.cwd()):
        if (c / "src" / "World.cpp").exists():
            return c / "src" / "World.cpp"
    sys.exit("src/World.cpp not found - run from the project root.")


def main():
    p = find()
    t = p.read_text(encoding="utf-8")
    if MARK in t:
        print(f"{MARK}: already applied.")
        return
    if t.count(ANCHOR) != 1:
        sys.exit(f"{MARK}: nothing changed. height anchor: expected 1 match, found {t.count(ANCHOR)}")
    b = p.with_name("World.cpp.before_ice_flat")
    if not b.exists():
        b.write_text(t, encoding="utf-8")
    p.write_text(t.replace(ANCHOR, NEW + ANCHOR, 1), encoding="utf-8")
    print(f"{MARK}: patched src/World.cpp. Now: cmake --build build, then a NEW world.")


main()
