#!/usr/bin/env python3
"""PEAKS_TELEPORT: F1 (Jagged Peaks) and F2 (Frozen Peaks) teleport to the real biome (src/main.cpp).

Your biome-preview keys: only F9 (Snowy Plains) teleported; the others built a small showcase.
After this script F1 and F2 also take you to the nearest real Jagged / Frozen Peaks (search up to
4096 blocks, a sample every 32, same function as F9: teleportToBiome). If none is found, the
small showcase is built as before. Ice Spikes, Grove, Snowy Slopes, Frozen River and the oceans
keep their showcase.

    python3 apply_peaks_teleport.py                  (patch)
    python3 apply_peaks_teleport.py --remove-f6-f7   (also removes the old SNOW_TELEPORT /
                                                      ICE_TELEPORT blocks, see below)

Why --remove-f6-f7: my earlier F6 / F7 teleports collide with your F6 / F7 keys that spawn a
zombie / husk (both ran at the same time). F9 / the preview keys do the same job, so the old
blocks are not needed. Optional; nothing is removed without the flag.

Idempotent. Backup: src/main.cpp.before_peaks_teleport. Run from the project root; rebuild.
"""
import sys
from pathlib import Path

MARK = "PEAKS_TELEPORT"

LAMBDA_OLD = ("    const auto teleportToBiome = [&](BiomeType targetBiome) {\n"
              "        constexpr int SearchStep = 32;\n"
              "        constexpr int SearchRadius = 2048;\n")
LAMBDA_NEW = ("    const auto teleportToBiome = [&](BiomeType targetBiome, int searchRadius = 2048) {\n"
              "        constexpr int SearchStep = 32;\n"
              "        const int SearchRadius = searchRadius;   // PEAKS_TELEPORT\n")

BRANCH_OLD = """                if (index == 0) {
                    clearBiomePreview();
                    if (teleportToBiome(BiomePreviewTypes[index])) {
                        std::cout << "Teleported to " << BiomePreviewNames[index] << '\\n';
                    } else {
                        std::cerr << "Could not find " << BiomePreviewNames[index]
                                  << " within " << 2048 << " blocks\\n";
                    }
                } else if (biomePreviewActive
"""
BRANCH_NEW = """                // PEAKS_TELEPORT: Snowy Plains (F9), Frozen Peaks (F2) and Jagged Peaks (F1)
                // take you to the real biome; the others build the small showcase.
                const bool takesYouThere = index == 0 || index == 4 || index == 5;
                const int teleportRadius = index == 0 ? 2048 : 4096;
                bool teleported = false;
                if (takesYouThere) {
                    clearBiomePreview();
                    teleported = teleportToBiome(BiomePreviewTypes[index], teleportRadius);
                    if (teleported) {
                        std::cout << "Teleported to " << BiomePreviewNames[index] << '\\n';
                    } else {
                        std::cerr << "Could not find " << BiomePreviewNames[index]
                                  << " within " << teleportRadius << " blocks"
                                  << (index == 0 ? "" : " (showing the small showcase)")
                                  << '\\n';
                    }
                }
                if (teleported || (takesYouThere && index == 0)) {
                    // done
                } else if (biomePreviewActive
"""

HINT_OLD = "F11 Grove, F12 Snowy Slopes, F2 Frozen Peaks, F1 Jagged Peaks, "
HINT_NEW = "F11 Grove, F12 Snowy Slopes, F2 Frozen Peaks (teleport), F1 Jagged Peaks (teleport), "

REMOVALS = (
    ("        // SNOW_TELEPORT: F6 teleports to the nearest snowy biome.\n",
     "        snowTeleportKeyWasDown = snowTeleportKeyDown;\n"),
    ("        // ICE_TELEPORT: F7 teleports to the nearest Ice Spikes biome.\n",
     "        iceTeleportKeyWasDown = iceTeleportKeyDown;\n"),
)
REMOVE_LINES = ("    bool iceTeleportKeyWasDown = false;   // ICE_TELEPORT (F7)\n",
                "    bool snowTeleportKeyWasDown = false;   // SNOW_TELEPORT (F6)\n")


def find():
    here = Path(__file__).resolve().parent
    for c in (here, here.parent, Path.cwd()):
        if (c / "src" / "main.cpp").exists():
            return c / "src" / "main.cpp"
    sys.exit("src/main.cpp not found - run from the project root.")


def sub(t, old, new, what):
    if t.count(old) != 1:
        sys.exit(f"{MARK}: nothing changed. {what}: expected 1 match, found {t.count(old)}")
    return t.replace(old, new)


def remove_old(t):
    for start, end in REMOVALS:
        if t.count(start) != 1 or t.count(end) != 1:
            print(f"{MARK}: note: old block '{start.strip()[:30]}' not found, skipped")
            continue
        s = t.index(start)
        e = t.index(end) + len(end)
        if e <= s:
            sys.exit(f"{MARK}: nothing changed. old teleport block is malformed.")
        t = t[:s] + t[e:]
    for line in REMOVE_LINES:
        t = t.replace(line, "", 1)
    return t


def main():
    remove = "--remove-f6-f7" in sys.argv[1:]
    p = find()
    t = p.read_text(encoding="utf-8")
    if MARK in t:
        n = t
        done = "already applied"
    else:
        n = sub(t, LAMBDA_OLD, LAMBDA_NEW, "teleportToBiome signature")
        n = sub(n, BRANCH_OLD, BRANCH_NEW, "preview key branch")
        n = n.replace(HINT_OLD, HINT_NEW, 1)
        done = "patched"
    if remove:
        n = remove_old(n)
    if n == t:
        print(f"{MARK}: {done}, nothing to do.")
        return
    b = p.with_name("main.cpp.before_peaks_teleport")
    if not b.exists():
        b.write_text(t, encoding="utf-8")
    p.write_text(n, encoding="utf-8")
    print(f"{MARK}: src/main.cpp {done}{' + old F6/F7 teleports removed' if remove else ''}. "
          "Now: cmake --build build, then press F1 / F2 in game.")


main()
