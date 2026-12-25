#!/usr/bin/env python3
"""PEAKS_CLIMATE: make Frozen Peaks and Jagged Peaks reachable (src/Biome.cpp).

Why F1 / F2 found nothing: the biome is chosen by the climate fields (temperature, moisture,
continentalness, "relief" = the mountain field, regional variation) closest to a signature.
Frozen Peaks asked for relief 0.91 and Jagged Peaks 0.96, but the mountain field is a
fractal noise that never goes above ~0.69 (and rarely above 0.5). I simulated the real
noise functions for seed 1337 over 12000 x 12000 blocks: Frozen Peaks 0%, Jagged Peaks 0%
(also Snowy Slopes 0.02%, Mountains 0.3%). The two peak biomes simply could not appear.

New signatures (measured with the same simulation, seed 1337, +-6000 blocks):
                  temp    moist   cont    relief  regional  pref
  Frozen Peaks   -0.30    0.00    0.24    0.45   -0.10     -0.02   ~0.6% of the map, nearest ~180 blocks
  Jagged Peaks   -0.18    0.06    0.22    0.50    0.20     -0.05   ~0.4% of the map, nearest ~370 blocks
Other biomes are not changed (Snowy Plains 8.0%, Ice Spikes 2.1% as before). The two biomes
are only considered by worlds whose generator version includes them (36 / 37), so older worlds
are unaffected. Chunks are generated again from the seed (only your block edits are saved), so
an existing world shows the new biome map without deleting it; builds you made are kept.

Idempotent. Backup: src/Biome.cpp.before_peaks_climate. Run from the project root; rebuild.
Knobs: the numbers below (lower relief / closer temperature = more common).
"""
import sys
from pathlib import Path

MARK = "PEAKS_CLIMATE"

FROZEN_OLD = "    {BiomeType::FrozenPeaks,   -0.38f,  0.00f,  0.24f, 0.91f, -0.10f, -0.02f},\n"
FROZEN_NEW = ("    // PEAKS_CLIMATE: relief 0.91 was out of reach of the mountain field (max ~0.69)\n"
              "    {BiomeType::FrozenPeaks,   -0.30f,  0.00f,  0.24f, 0.45f, -0.10f, -0.02f},\n")
JAGGED_OLD = "    {BiomeType::JaggedPeaks,   -0.24f,  0.06f,  0.22f, 0.96f,  0.32f, -0.03f},\n"
JAGGED_NEW = "    {BiomeType::JaggedPeaks,   -0.18f,  0.06f,  0.22f, 0.50f,  0.20f, -0.05f},\n"


def find():
    here = Path(__file__).resolve().parent
    for root in (Path.cwd(), here, here.parent):
        for rel in ("src/biomes/Biome.cpp", "src/Biome.cpp"):
            if (root / rel).exists():
                return root / rel
        hits = [h for h in root.rglob("Biome.cpp") if "build" not in h.parts]
        if hits:
            return hits[0]
    sys.exit("Biome.cpp not found - run from the project root.")


def main():
    p = find()
    t = p.read_text(encoding="utf-8")
    if MARK in t:
        print(f"{MARK}: already applied.")
        return
    for old, what in ((FROZEN_OLD, "Frozen Peaks"), (JAGGED_OLD, "Jagged Peaks")):
        if t.count(old) != 1:
            sys.exit(f"{MARK}: nothing changed. {what} signature line not found "
                     "(Biome.cpp was edited?) - send me the current file.")
    n = t.replace(FROZEN_OLD, FROZEN_NEW, 1).replace(JAGGED_OLD, JAGGED_NEW, 1)
    b = p.with_name("Biome.cpp.before_peaks_climate")
    if not b.exists():
        b.write_text(t, encoding="utf-8")
    p.write_text(n, encoding="utf-8")
    print(f"{MARK}: patched src/Biome.cpp. Now: cmake --build build, then press F1 / F2.")


main()
