#!/usr/bin/env python3
"""Fewer shroomlights: at most one per huge fungus, and some trees have none.

Before, the caps of the warped and crimson trees were studded with shroomlights and
more hung underneath. Now each tree has a 65% chance of a single shroomlight hanging
under the edge of its cap (about two trees in three), otherwise none.

Run from the project root:

    python3 apply_nether_shroomlight.py            # apply
    python3 apply_nether_shroomlight.py --restore  # undo

Only nether/NetherWorld.cpp changes (backup: NetherWorld.cpp.before_nether_shroomlight).
To change the odds edit the number 65 in the new code; 100 = every tree has one.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TARGET = ROOT / "nether" / "NetherWorld.cpp"
BACKUP = TARGET.with_name(TARGET.name + ".before_nether_shroomlight")

PATCHES = [
    (r'''                        const bool light = layer.dy <= 0 && rim && value % 4U == 1U;
                        placeIfAir(chunk, baseX + dx, top + layer.dy, baseZ + dz,
                                   light ? Block::Shroomlight : cap);''',
     r'''                        placeIfAir(chunk, baseX + dx, top + layer.dy, baseZ + dz, cap);'''),
    (r'''            // Shroomlights hanging under the edge of the cap.
            for (int dz = -4; dz <= 4; ++dz) {
                for (int dx = -4; dx <= 4; ++dx) {
                    const int distance2 = dx * dx + dz * dz;
                    if (distance2 < 6 || distance2 > 11) continue;
                    if (blockHash(seed + 0x51ULL, baseX + dx, top, baseZ + dz) % 6U != 0U) {
                        continue;
                    }
                    placeIfAir(chunk, baseX + dx, top - 2, baseZ + dz, Block::Shroomlight);
                }
            }''',
     r'''            // At most one shroomlight per tree, hanging under the edge of the cap:
            // about two trees in three have one, the others have none.
            const std::uint32_t lightRoll =
                blockHash(seed + 0x51ULL + salt, baseX, top, baseZ);
            if (lightRoll % 100U < 65U) {
                constexpr int ringX[8] = {3, 2, 0, -2, -3, -2, 0, 2};
                constexpr int ringZ[8] = {0, 2, 3, 2, 0, -2, -3, -2};
                const std::uint32_t slot = (lightRoll >> 8U) % 8U;
                placeIfAir(chunk, baseX + ringX[slot], top - 2, baseZ + ringZ[slot],
                           Block::Shroomlight);
            }'''),
]


def fail(message):
    print(f"ERROR: {message}")
    sys.exit(1)


def main():
    if "--restore" in sys.argv:
        if BACKUP.is_file():
            TARGET.write_bytes(BACKUP.read_bytes())
            BACKUP.unlink()
            print("restored nether/NetherWorld.cpp")
        else:
            print("nothing to restore")
        return
    if not TARGET.is_file():
        fail("run this script from the project root (the folder with nether/)")
    text = TARGET.read_text()
    if "lightRoll" in text:
        print("Nothing to do: already applied.")
        return
    if BACKUP.exists():
        fail("a backup from an earlier run exists. Use --restore first.")
    for index, (old, new) in enumerate(PATCHES, 1):
        if text.count(old) != 1:
            fail(f"patch {index} matched {text.count(old)} times (expected 1). "
                 "Send me nether/NetherWorld.cpp.\n--- looking for:\n" + old[:300])
        text = text.replace(old, new)
    BACKUP.write_bytes(TARGET.read_bytes())
    TARGET.write_text(text)
    print("updated nether/NetherWorld.cpp")
    print("Rebuild and run. To undo: python3 apply_nether_shroomlight.py --restore")


if __name__ == "__main__":
    main()
